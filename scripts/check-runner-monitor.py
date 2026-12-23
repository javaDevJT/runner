#!/usr/bin/env python3
"""Check loopback operator job monitor notifications."""
import argparse
import base64
import json
from pathlib import Path
import re
import shutil
import socket
import tempfile

from runner_fixture import (
    FIXTURE_TOKEN,
    JOB_ID,
    Server,
    checked_candidate,
    jit_config,
    link_or_copy,
    run_fixture_job,
)

MAX_MONITOR_BYTES = 4096
MONITOR_ACCEPT_TIMEOUT = 5
MONITOR_READ_TIMEOUT = 2


class CheckFailure(Exception):
    """A safe-to-report fixture failure without wire data or credentials."""


def write_jit_files(root, origin, monitor_address):
    files = json.loads(base64.b64decode(jit_config(origin)))
    for name, encoded in files.items():
        content = json.loads(base64.b64decode(encoded))
        if name == ".runner":
            content["Ephemeral"] = True
            content["MonitorSocketAddress"] = monitor_address
        (root / name).write_text(json.dumps(content, separators=(",", ":")))


def run_job(listener, server, timeout, label, monitor_address):
    server.reset([])
    with tempfile.TemporaryDirectory(prefix="runner-monitor-check-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        try:
            write_jit_files(root, server.origin, monitor_address)
            run_fixture_job(root, server, timeout, label, mounted=True)
        except Exception as error:
            raise CheckFailure(f"{label} synthetic job failed ({type(error).__name__})") from None
    if server.complete.get("conclusion") != "succeeded":
        raise CheckFailure(f"{label} synthetic job did not succeed")


def read_monitor(listener, server, timeout, label):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as monitor:
        monitor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        monitor.bind(("127.0.0.1", 0))
        monitor.listen(1)
        monitor_address = f"127.0.0.1:{monitor.getsockname()[1]}"

        run_job(listener, server, timeout, label, monitor_address)

        monitor.settimeout(min(timeout, MONITOR_ACCEPT_TIMEOUT))
        try:
            connection, peer = monitor.accept()
        except (TimeoutError, socket.timeout):
            raise CheckFailure(f"{label} did not connect to the loopback monitor") from None

        with connection:
            if peer[0] != "127.0.0.1":
                raise CheckFailure(f"{label} monitor connection was not loopback")
            connection.settimeout(MONITOR_READ_TIMEOUT)
            payload = bytearray()
            while True:
                try:
                    chunk = connection.recv(1024)
                except socket.timeout:
                    raise CheckFailure(f"{label} monitor stream did not finish") from None
                if not chunk:
                    break
                if len(payload) + len(chunk) > MAX_MONITOR_BYTES:
                    raise CheckFailure(f"{label} monitor stream exceeded the size limit")
                payload.extend(chunk)
                if payload.endswith(b"<EOF>"):
                    break

    expected_url = f"{server.origin}/run/"
    prefix = f"Start {JOB_ID} {FIXTURE_TOKEN} {expected_url} ".encode()
    if not payload.startswith(prefix):
        raise CheckFailure(f"{label} monitor start notification did not match fixture data")
    events = re.fullmatch(rb"([1-9][0-9]{0,9})End ([1-9][0-9]{0,9})(?:<EOF>)?", payload[len(prefix):])
    if events is None or events.group(1) != events.group(2):
        raise CheckFailure(f"{label} monitor end notification did not follow start with the same PID")

    return {
        "notifications": ["Start", "End"],
        "job_id": JOB_ID,
        "server_url": expected_url,
        "same_pid": True,
        "explicit_eof": payload.endswith(b"<EOF>"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    listener = checked_candidate(parser, args)

    try:
        with Server() as server, socket.socket(socket.AF_INET, socket.SOCK_STREAM) as offline:
            # Reserve a port without listening. Refusal must leave the job usable.
            offline.bind(("127.0.0.1", 0))
            unavailable = f"127.0.0.1:{offline.getsockname()[1]}"
            result = read_monitor(listener, server, args.timeout, "rattle")
            run_job(listener, server, args.timeout, "rattle", unavailable)
    except CheckFailure as error:
        print(json.dumps({"check": "runner-operator-monitor", "passed": False, "error": str(error)},
                         sort_keys=True), flush=True)
        return 1
    except Exception as error:
        print(json.dumps({"check": "runner-operator-monitor", "passed": False,
                          "error": f"synthetic fixture execution failed ({type(error).__name__})"},
                         sort_keys=True), flush=True)
        return 1

    expected_url = f"{server.origin}/run/"
    if (result.get("notifications") != ["Start", "End"] or result.get("job_id") != JOB_ID
            or result.get("server_url") != expected_url or result.get("same_pid") is not True
            or not isinstance(result.get("explicit_eof"), bool)):
        raise AssertionError("candidate monitor notification shape did not match expected fields")
    if FIXTURE_TOKEN in json.dumps(result):
        raise AssertionError("monitor report leaked the synthetic fixture token")
    print(json.dumps({"case": "runner-operator-monitor", "passed": True, "summary": result},
                     sort_keys=True), flush=True)
    print(json.dumps({"case": "runner-operator-monitor-unavailable", "passed": True,
                      "job_conclusion": "succeeded"},
                     sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
