#!/usr/bin/env python3
"""Run the same Bash-only workflow through two real runner listeners."""

import argparse
import json
import os
from pathlib import Path
import random
import resource
import shutil
import subprocess
import tempfile
import time

from runner_console import LiveConsoleFixture, field, reset_console
from runner_fixture import Server, jit_config, link_or_copy


def wire_step(index):
    step_id = f"00000000-0000-0000-0000-{index:012d}"
    script = f'''set -eu
printf '%s\\n' '{index}' > "benchmark-step-{index}.out"
test "$(cat "benchmark-step-{index}.out")" = '{index}'
printf 'bench-output-%06d\\n' {index}
'''
    return {
        "type": 4,
        "id": step_id,
        "contextName": f"benchmark-{index}",
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": {"type": 2, "map": [
            {"key": "script", "value": script},
            {"key": "shell", "value": "bash"},
        ]},
    }


def run_one(label, executable, step_count, config, icu_library_path, timeout, server):
    with tempfile.TemporaryDirectory(prefix=f"runner-bench-{label}-") as workdir:
        workroot = Path(workdir)
        cwd = workroot / "runner-root"
        shutil.copytree(executable.parent.parent, cwd, copy_function=link_or_copy)
        executable = cwd / "bin" / "Runner.Listener"
        environment = os.environ.copy()
        if icu_library_path:
            library_paths = (icu_library_path, environment.get("LD_LIBRARY_PATH", ""))
            environment["LD_LIBRARY_PATH"] = ":".join(filter(None, library_paths))
        for name in (
            "ACTIONS_RUNNER_INPUT_TOKEN",
            "ACTIONS_RUNNER_INPUT_PAT",
            "ACTIONS_RUNNER_INPUT_JITCONFIG",
            "ACTIONS_RUNNER_HOOK_JOB_STARTED",
            "ACTIONS_RUNNER_HOOK_JOB_COMPLETED",
            "ACTIONS_RUNNER_CONTAINER_HOOKS",
        ):
            environment.pop(name, None)
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        child = subprocess.run([str(executable), "run", "--once", "--jitconfig", config], cwd=cwd, env=environment,
                               capture_output=True, text=True, timeout=timeout)
        elapsed = time.perf_counter() - started
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu = (after.ru_utime - before.ru_utime) + (after.ru_stime - before.ru_stime)
        if child.returncode != 0:
            logs = sorted((cwd / "_diag").glob("Runner_*.log")) if (cwd / "_diag").is_dir() else []
            tail = "\n".join(logs[-1].read_text(errors="replace").splitlines()[-40:]) if logs else "no runner log"
            raise RuntimeError(f"{label} exited {child.returncode}\nstdout:\n{child.stdout}\nstderr:\n{child.stderr}\nlog tail:\n{tail}")
        workspace = cwd / "_work" / "demo" / "demo"
        missing = []
        for index in range(1, step_count + 1):
            output = workspace / f"benchmark-step-{index}.out"
            if not output.is_file() or output.read_text().strip() != str(index):
                missing.append(index)
        if missing:
            logs = sorted((cwd / "_diag").glob("*.log")) if (cwd / "_diag").is_dir() else []
            tail = "\n".join(f"--- {path.name} ---\n" + "\n".join(path.read_text(errors="replace").splitlines()[-30:])
                              for path in logs[-4:]) if logs else "no runner log"
            entries = sorted(item.name for item in workspace.iterdir()) if workspace.is_dir() else "workspace missing"
            raise AssertionError(f"{label} missing step outputs {missing}; entries={entries}; completion={server.complete}; "
                                 f"calls={server.calls}; fixture errors={server.errors}; "
                                 f"stdout={child.stdout!r}; stderr={child.stderr!r}; log tail:\n{tail}")
        return elapsed, cpu


def verify_reporting(server):
    if not any(path.endswith("/WorkflowStepsUpdate") for _, path in server.calls):
        raise AssertionError("missing workflow step updates")
    if not server.feed_connected.is_set() or not server.feed_messages:
        raise AssertionError("missing authenticated live console feed")
    if server.log_metadata.count(None) != 1 or server.signed_uploads:
        raise AssertionError(f"expected one completed job archive, got {server.log_metadata.count(None)}, "
                             f"{len(server.log_metadata)} metadata calls, {len(server.log_blobs)} blobs, "
                             f"{len(server.signed_uploads)} unused signed URLs")
    job = server.log_blobs[None]
    delivered = 0
    for index, step in enumerate(server.steps, 1):
        key = step["id"]
        marker = f"bench-output-{index:06d}"
        if server.log_metadata.count(key) != 1 or marker.encode() not in server.log_blobs[key] or marker.encode() not in job:
            raise AssertionError(f"step {index} did not publish both archived markers")
        if any(field(message, "stepId") == key and any(marker in line for line in field(message, "value"))
               for message in server.feed_messages):
            delivered += 1
    if not delivered:
        raise AssertionError("the live feed contained no workflow output")
    return {"live_steps": delivered, "archived_steps": len(server.steps)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--baseline", type=Path, required=True, help="original HEAD bin/Runner.Listener")
    parser.add_argument("--steps", type=int, nargs="+", default=[1, 16])
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--reporting", action="store_true",
                        help="verify authenticated live messages and signed step and job archives")
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--cpu", type=int, help="pin the runner and its descendants to this logical CPU")
    parser.add_argument("--icu-library-path", type=Path, help="extra library directory if the original runner requires ICU")
    args = parser.parse_args()
    arms = [("rattle", args.rattle.resolve(strict=True)), ("baseline", args.baseline.resolve(strict=True))]
    icu_library_path = str(args.icu_library_path.resolve(strict=True)) if args.icu_library_path else None
    if args.trials < 1 or args.timeout <= 0 or any(count < 1 for count in args.steps):
        parser.error("trials, step counts, and timeout must be positive")
    if args.cpu is not None and args.cpu not in os.sched_getaffinity(0):
        parser.error("--cpu must be available in this process's CPU affinity")
    for label, executable in arms:
        package = executable.parent.parent
        if not executable.is_file() or executable.name != "Runner.Listener" or executable.parent.name != "bin":
            parser.error(f"{label} must point to an extracted bin/Runner.Listener")
        if any((package / entry).exists() for entry in
               (".runner", ".credentials", ".credentials_rsaparams", "_diag", "_work")):
            parser.error(f"extract the {label} archive into a fresh directory before benchmarking it")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    with Server(LiveConsoleFixture) as server:
        # Keep the fixture server on its inherited affinity. Only this
        # thread and the runner processes it launches are pinned.
        if args.cpu is not None:
            os.sched_setaffinity(0, {args.cpu})
        for step_count in args.steps:
            config = jit_config(server.origin)
            order = [arm for _ in range(args.trials) for arm in arms]
            random.Random(339 + step_count).shuffle(order)
            for label, executable in order:
                steps = [wire_step(i) for i in range(1, step_count + 1)]
                if args.reporting:
                    reset_console(server, steps)
                else:
                    server.reset(steps)
                try:
                    elapsed, cpu = run_one(label, executable, step_count, config, icu_library_path, args.timeout, server)
                except subprocess.TimeoutExpired as error:
                    stdout = error.stdout.decode(errors="replace") if isinstance(error.stdout, bytes) else (error.stdout or "")
                    stderr = error.stderr.decode(errors="replace") if isinstance(error.stderr, bytes) else (error.stderr or "")
                    raise RuntimeError(f"{label} timed out; protocol calls={server.calls}; fixture errors={server.errors}; "
                                       f"stdout={stdout!r}; stderr={stderr!r}") from None
                except RuntimeError as error:
                    raise RuntimeError(f"{error}\nprotocol calls={server.calls}; fixture errors={server.errors}") from None
                if server.errors:
                    raise server.errors[0]
                if server.complete is None:
                    raise AssertionError(f"{label} completed without posting job result; calls={server.calls}")
                if server.complete["conclusion"] != "succeeded":
                    raise AssertionError(f"{label} job failed: {server.complete}")
                reporting = verify_reporting(server) if args.reporting else {}
                print(json.dumps({"runner": label, "steps": step_count, "elapsed_seconds": round(elapsed, 6),
                                  "cpu_seconds": round(cpu, 6), "reporting": args.reporting, **reporting,
                                  "calls": len(server.calls), "side_effects": step_count}, separators=(",", ":")))


if __name__ == "__main__":
    main()
