#!/usr/bin/env python3
"""Check detached child lifetime and orphan cleanup in local runner jobs."""

import argparse
import http.client
import json
from pathlib import Path
import shutil
import tempfile
import time

from runner_fixture import Server, checked_listeners, link_or_copy, mapping, run_fixture_job


CHILD_LIFETIME_SECONDS = 12
INFO_FILE = "process-child.json"
FINISHED_FILE = "process-child.finished"
STOP_FILE = "process-child.stop"


CHILD_SOURCE = r'''import http.server
import json
import os
from pathlib import Path
import sys
import time

workspace = Path(sys.argv[1])
stop_file = workspace / "process-child.stop"
heartbeat_file = workspace / "process-child.heartbeat"
info_file = workspace / "process-child.json"
finished_file = workspace / "process-child.finished"


def process_identity(pid):
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(") ", 1)[1].split()
    return fields[0], fields[19]  # process state and start time (field 22)


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"runner-process-fixture\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
server.timeout = 0.1
pid = os.getpid()
_, start_ticks = process_identity(pid)
info = {"pid": pid, "start_ticks": start_ticks, "port": server.server_address[1],
        "tracked": bool(os.environ.get("RUNNER_TRACKING_ID"))}
temporary = info_file.with_suffix(".tmp")
temporary.write_text(json.dumps(info))
temporary.replace(info_file)

deadline = time.monotonic() + int(sys.argv[2])
reason = "expired"
while time.monotonic() < deadline:
    if stop_file.exists():
        reason = "stopped"
        break
    heartbeat_file.write_text(str(time.time()))
    server.handle_request()
server.server_close()
finished_file.write_text(reason + "\n")
'''


START_SCRIPT = r'''import os
from pathlib import Path
import subprocess
import sys
import time

workspace = Path(os.environ["GITHUB_WORKSPACE"])
child = workspace / "process-child.py"
process = subprocess.Popen(
    [sys.executable, str(child), str(workspace), os.environ["FIXTURE_CHILD_LIFETIME"]],
    stdin=subprocess.DEVNULL,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    close_fds=True,
    start_new_session=True,
)
info = workspace / "process-child.json"
deadline = time.monotonic() + 4
while not info.exists():
    if process.poll() is not None:
        raise SystemExit("detached loopback child exited during startup")
    if time.monotonic() >= deadline:
        raise SystemExit("detached loopback child did not become ready")
    time.sleep(0.02)
'''


VERIFY_SCRIPT = r'''import http.client
import json
import os
from pathlib import Path
import time

workspace = Path(os.environ["GITHUB_WORKSPACE"])
info = json.loads((workspace / "process-child.json").read_text())
fields = Path(f"/proc/{info['pid']}/stat").read_text().rsplit(") ", 1)[1].split()
if fields[0] in {"Z", "X"} or fields[19] != info["start_ticks"]:
    raise SystemExit("detached child is no longer running")
heartbeat = float((workspace / "process-child.heartbeat").read_text())
if time.time() - heartbeat > 1.5:
    raise SystemExit("detached child heartbeat is stale")
connection = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=1)
try:
    connection.request("GET", "/")
    response = connection.getresponse()
    if response.status != 200 or response.read() != b"runner-process-fixture\n":
        raise SystemExit("detached loopback child returned an unexpected response")
finally:
    connection.close()
(workspace / "process-child-observed").write_text("alive\n")
'''


def step(index, name, script, *, env=None):
    result = {
        "type": 4,
        "id": f"00000000-0000-0000-0000-{index:012d}",
        "contextName": name,
        "displayName": name,
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(script=script, shell="bash"),
    }
    if env:
        result["environment"] = mapping(**env)
    return result


def process_state(info):
    try:
        fields = Path(f"/proc/{info['pid']}/stat").read_text().rsplit(") ", 1)[1].split()
    except (FileNotFoundError, ProcessLookupError):
        return None
    if fields[19] != info["start_ticks"]:
        return None
    return fields[0]


def child_running(info):
    state = process_state(info)
    return state is not None and state not in {"Z", "X"}


def child_responds(info):
    connection = http.client.HTTPConnection("127.0.0.1", info["port"], timeout=0.5)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        return response.status == 200 and response.read() == b"runner-process-fixture\n"
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def read_info(workspace):
    return json.loads((workspace / INFO_FILE).read_text())


def finished_reason(workspace):
    try:
        return (workspace / FINISHED_FILE).read_text().strip()
    except FileNotFoundError:
        return None


def request_child_stop(workspace):
    try:
        (workspace / STOP_FILE).touch(exist_ok=True)
    except OSError:
        pass


def contain_child(workspace):
    """Ask only this fixture's child to stop and wait briefly; it also has a timer."""
    try:
        info = read_info(workspace)
    except (OSError, ValueError):
        return
    if not child_running(info):
        return
    request_child_stop(workspace)
    deadline = time.monotonic() + 2
    while child_running(info) and time.monotonic() < deadline:
        time.sleep(0.05)


def run_case(listener, label, case, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-process-check-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        workspace = root / "_work" / "demo" / "demo"
        workspace.mkdir(parents=True)
        (workspace / "process-child.py").write_text(CHILD_SOURCE)

        launch_env = {"FIXTURE_CHILD_LIFETIME": str(CHILD_LIFETIME_SECONDS)}
        if case == "process-cleared-marker":
            launch_env["RUNNER_TRACKING_ID"] = ""
        steps = [
            step(1, "start-child", "python3 - <<'PY'\n" + START_SCRIPT + "\nPY", env=launch_env),
            step(2, "verify-child", "python3 - <<'PY'\n" + VERIFY_SCRIPT + "\nPY"),
        ]
        options = {}
        if case == "process-clean-opt-out":
            options["variables"] = {"process.clean": {"value": "false"}}
        server.reset(steps, **options)

        try:
            run_fixture_job(root, server, timeout, f"{case}/{label}")
            if server.complete["conclusion"] != "succeeded":
                raise AssertionError(f"job concluded {server.complete['conclusion']!r}")
            if not (workspace / "process-child-observed").is_file():
                raise AssertionError("the follow-up step did not verify the detached child")

            info = read_info(workspace)
            if info["tracked"] != (case == "process-clean-default"):
                raise AssertionError("unexpected RUNNER_TRACKING_ID in child environment")
            reason = finished_reason(workspace)
            running = child_running(info)
            responding = child_responds(info) if running else False

            if case == "process-clean-default":
                if reason is not None:
                    raise AssertionError(f"child finished itself ({reason!r}) before cleanup was verified")
                if running or responding:
                    raise AssertionError("tracked child remained alive after the job")
                return {"child": "cleaned-after-job"}

            if reason is not None or not running or not responding:
                raise AssertionError("opt-out child did not remain alive after the job")
            contain_child(workspace)
            if child_running(info) or finished_reason(workspace) != "stopped":
                raise AssertionError("opt-out child did not exit cleanly on request")
            return {"child": "survived-until-requested-stop"}
        finally:
            contain_child(workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    baseline, rattle = checked_listeners(parser, args)

    failures = []
    for label, listener in (("baseline", baseline), ("rattle", rattle)):
        for case in ("process-clean-default", "process-clean-opt-out", "process-cleared-marker"):
            try:
                result = run_case(listener, label, case, args.timeout)
                print(json.dumps({"listener": label, "case": case, "passed": True, **result}), flush=True)
            except Exception as error:
                failures.append(f"{label}/{case}")
                print(json.dumps({"listener": label, "case": case, "passed": False,
                                  "error": str(error)}), flush=True)
    if failures:
        raise SystemExit(f"Process checks failed: {', '.join(failures)}")


if __name__ == "__main__":
    main()
