#!/usr/bin/env python3
"""Exercise a controller-mounted listener in the offline guest's private mount namespace."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from runner_fixture import JOB_ID, ResultsFixture, Server, mapping, mounted_jit_files, run_fixture_job


HOME = Path("/home/runner")
TOOLS = HOME / "_work/_tool"
HOOKS = Path("/opt/job-hooks")
IDENTITY = 1001
STEP_ID = "00000000-0000-0000-0000-000000000001"


def mount(*args):
    subprocess.run(["mount", *args], check=True)


def check_mounts(server, *, buildkit=False):
    if ("runner.fixture=1" not in Path("/proc/cmdline").read_text().split()
            or Path("/proc/self/ns/mnt").samefile("/proc/1/ns/mnt")
            or os.geteuid() != 0):
        raise RuntimeError("Run only from the offline guest in a private mount namespace")

    # Leave both the source package and the Docker fixture's namespace untouched.
    mount("-t", "tmpfs", "tmpfs", "/home")
    mount("-t", "tmpfs", "tmpfs", "/run")
    if buildkit:
        tls = Path("/run/buildkit/tls")
        tls.mkdir(parents=True)
        mount("--bind", "/ci/buildkit-client", tls)
        mount("-o", "remount,bind,ro", tls)
    shutil.copytree("/ci/runner", HOME)
    HOME.chmod(0o755)
    for directory in (HOME / "_work", HOME / "_diag", Path("/tmp"), Path("/var/tmp")):
        directory.mkdir(exist_ok=True)
        mount("-t", "tmpfs", "-o", "mode=0700,uid=1001,gid=1001", "tmpfs", directory)
    TOOLS.mkdir()
    os.chown(TOOLS, IDENTITY, IDENTITY)
    files = mounted_jit_files(server.origin, string_settings=True)
    settings = json.loads(files[".runner"])
    if settings["AgentId"] != "45" or settings["Ephemeral"] is not True or settings["DisableUpdate"] is not True:
        raise AssertionError("Expected mixed string and Boolean settings")
    for name, data in files.items():
        source = Path("/run") / name
        source.write_bytes(data)
        os.chown(source, IDENTITY, IDENTITY)
        source.chmod(0o400)
        target = HOME / name
        target.touch(exist_ok=False)
        mount("--bind", source, target)
        mount("-o", "remount,bind,ro", target)

    # Give each listener its own hook files, even when two fixtures share a boot.
    HOOKS.mkdir(parents=True, exist_ok=True)
    mount("-t", "tmpfs", "tmpfs", HOOKS)
    for stage in ("start", "complete"):
        (HOOKS / f"{stage}.js").write_text(f"""
const fs = require('node:fs');
const path = require('node:path');
if (process.getuid() !== 1001 || process.getgid() !== 1001) process.exit(2);
if (Object.keys(process.env).some(name => name.startsWith('CI_RATTLE_PILOT_EXPECTED_'))) process.exit(3);
const trace = path.join(process.env.RUNNER_TOOL_CACHE, 'trace');
fs.appendFileSync(trace, '{stage}\\n');
if ('{stage}' === 'start') fs.appendFileSync(process.env.GITHUB_ENV, 'STARTED_HOOK=ready\\n');
""")
    mount("-o", "remount,bind,ro", HOOKS)
    mount("-o", "remount,bind,ro", "/home")
    mount("-o", "remount,bind,ro", "/")
    for path in [Path("/"), HOME, HOOKS, *(HOME / name for name in files)]:
        if not os.statvfs(path).f_flag & os.ST_RDONLY:
            raise AssertionError(f"Expected read-only mount at {path}")
    os.setgroups([])
    os.setresgid(IDENTITY, IDENTITY, IDENTITY)
    os.setresuid(IDENTITY, IDENTITY, IDENTITY)
    return files


def configure_job(server, checks):
    # Exercise the packaged Node masking helper before setup, under the same
    # read-only mounts and identity as the listener. Use only synthetic values.
    script = checks + r"""
printf 'visible stdout %s\n' 'MOUNTED-731'
printf 'visible stderr %s\n' 'fixture-private-value' >&2
printf 'mounted summary MOUNTED-731 fixture-private-value' >> "$GITHUB_STEP_SUMMARY"
"""
    server.reset([{
        "type": "4", "id": STEP_ID, "contextName": "mounted",
        "condition": "success()", "reference": {"type": "3"}, "inputs": mapping(script=script, shell="bash"),
    }], variables={
        "system.github.results_endpoint": {"value": f"{server.origin}/"},
        "fixture": {"value": "fixture-private-value", "isSecret": 1},
    }, mask=[{}, {"type": 2, "value": None}, {"type": "Regex", "value": r"(?i)\bmounted-[0-9]{3}\b"}])


def check_publication(server, output):
    if not any(path.endswith("/WorkflowStepsUpdate") for _, path in server.calls):
        raise AssertionError("Mounted job did not publish step progress")
    if server.signed_uploads:
        raise AssertionError("Mounted job left unused signed URLs")
    for key in (STEP_ID, None):
        log = server.log_blobs.get(key, b"")
        if (server.log_metadata.count(key) != 1 or b"visible stdout ***" not in log
                or b"visible stderr ***" not in log):
            raise AssertionError("Missing masked step or job log")
    if server.summary_blobs.get(STEP_ID) != b"mounted summary *** ***\n":
        raise AssertionError("Missing masked step summary")
    payloads = [*server.result_logs, *server.summary_blobs.values(), output.encode(), json.dumps(server.complete).encode()]
    if any(value in data for data in payloads for value in (b"MOUNTED-731", b"fixture-private-value")):
        raise AssertionError("A synthetic secret escaped the worker")


def check_pilot(server, environment, script):
    """Exercise a real JIT delivery in the isolated guest before exporting the image."""
    github = {
        "repository": "javaDevJT/runner", "repository_id": "1505061180",
        "event_name": "schedule", "ref": "refs/heads/main",
        "workflow_ref": "javaDevJT/runner/.github/workflows/build.yml@refs/heads/main",
        "run_id": "59284713371", "run_attempt": "1", "sha": "b" * 40,
    }
    expected = {
        "CI_RATTLE_PILOT_EXPECTED_JOB_ID": JOB_ID,
        "CI_RATTLE_PILOT_EXPECTED_RUN_ID": github["run_id"],
        "CI_RATTLE_PILOT_EXPECTED_SHA": github["sha"],
    }
    # Refuse a substituted broker job and a valid GUID on a rerun before
    # creating the pilot workspace or executing any operator or user code.
    before = set((HOME / "_work").iterdir())
    for kind in ("job", "attempt", "approved"):
        configure_job(server, script)
        server.job_options["variables"]["system.github.job"] = {"value": "hash-files"}
        fields = github | ({"run_attempt": "2"} if kind == "attempt" else {})
        server.job_options["contextData"] = {"github": {"t": 2, "d": [{"k": k, "v": v} for k, v in fields.items()]}}
        env = environment | expected
        if kind == "job":
            env["CI_RATTLE_PILOT_EXPECTED_JOB_ID"] = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        output = run_fixture_job(HOME, server, 240, f"pilot {kind}", environment=env, mounted=True)
        if kind == "approved":
            check_publication(server, output)
            if server.complete["conclusion"] != "succeeded" or (TOOLS / "trace").read_text() != "start\nstep\ncomplete\n":
                raise AssertionError("Approved pilot did not complete exactly one hook sequence")
            return
        rejected = [{"level": "failure", "message": "Runner.Listener refused a job outside the approved pilot."}]
        if (server.complete.get("conclusion") != "failed" or server.complete.get("annotations") != rejected
                or (TOOLS / "trace").exists() or server.step_updates or set((HOME / "_work").iterdir()) != before):
            raise AssertionError(f"Pilot {kind} mismatch did not stop before workspace and hook setup")


def main():
    server = Server(ResultsFixture)
    files = check_mounts(server)
    environment = {
        "HOME": str(HOME), "TMPDIR": "/tmp", "USER": "runner", "RUNNER_ALLOW_RUNASROOT": "",
        "RUNNER_TOOL_CACHE": str(TOOLS), "AGENT_TOOLSDIRECTORY": str(TOOLS),
        "ACTIONS_RUNNER_HOOK_JOB_STARTED": str(HOOKS / "start.js"),
        "ACTIONS_RUNNER_HOOK_JOB_COMPLETED": str(HOOKS / "complete.js"),
        "ACTIONS_RUNNER_FORCED_INTERNAL_NODE_VERSION": "node24",
    }
    script = r"""
set -eu
test "$(id -u):$(id -g)" = 1001:1001
test "$HOME" = /home/runner
test "$RUNNER_NAME" = offline-benchmark
test "$RUNNER_TOOL_CACHE" = "$AGENT_TOOLSDIRECTORY"
test "$STARTED_HOOK" = ready
mapfile -d '' -t paths < <(printf '%s\0' 'two words.sh' 'other.sh')
test "${#paths[@]}" -eq 2
test "${paths[0]}" = 'two words.sh'
test "${paths[1]}" = other.sh
test "$(printf 'input' | cat /dev/stdin)" = input
test -z "${ACTIONS_RUNNER_INPUT_JITCONFIG+set}"
test -z "${CI_RATTLE_PILOT_EXPECTED_JOB_ID+set}"
test -z "${CI_RATTLE_PILOT_EXPECTED_RUN_ID+set}"
test -z "${CI_RATTLE_PILOT_EXPECTED_SHA+set}"
test -w "$GITHUB_WORKSPACE"
test -w "$RUNNER_TEMP"
test -w "$HOME/_diag"
test -w /tmp
test ! -w /
test ! -w "$HOME"
test ! -w "$HOME/.runner"
printf 'step\n' >> "$RUNNER_TOOL_CACHE/trace"
"""
    configure_job(server, script)
    with server:
        output = run_fixture_job(HOME, server, 240, "mounted listener", environment=environment, mounted=True)
        if server.complete["conclusion"] != "succeeded" or (TOOLS / "trace").read_text() != "start\nstep\ncomplete\n":
            raise AssertionError("Mounted job or operator hook sequence failed")
        check_publication(server, output)
        (TOOLS / "trace").unlink()
        check_pilot(server, environment, script)
    if any((HOME / name).read_bytes() != data for name, data in files.items()):
        raise AssertionError("Mounted configuration changed")
    print("Pilot accepted the approved delivery and rejected job and attempt substitutions before setup")
    print("Read-only mounted JIT, job hooks, tool cache and one-job exit passed")
    print("Mounted job published masked step and job logs, progress and summary")


if __name__ == "__main__":
    main()
