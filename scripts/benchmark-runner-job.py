#!/usr/bin/env python3
"""Run the same Bash-only workflow through two real runner listeners."""

import argparse
import json
import os
from pathlib import Path
import random
import resource
import shutil
import tempfile

from runner_console import LiveConsoleFixture, field, reset_console
from runner_fixture import Server, checked_listeners, link_or_copy, run_fixture_job, time_listener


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


def run_one(label, executable, step_count, timeout, server, cpu):
    with tempfile.TemporaryDirectory(prefix=f"runner-bench-{label}-") as workdir:
        root = Path(workdir) / "runner"
        shutil.copytree(executable.parent.parent, root, copy_function=link_or_copy)
        measurements = {}
        run_fixture_job(root, server, timeout, label, measure=time_listener(measurements, cpu))
        if server.complete.get("conclusion") != "succeeded":
            raise AssertionError(f"{label} job failed")
        workspace = root / "_work" / "demo" / "demo"
        for index in range(1, step_count + 1):
            output = workspace / f"benchmark-step-{index}.out"
            if not output.is_file() or output.read_text().strip() != str(index):
                raise AssertionError(f"{label} missing output from step {index}")
        return measurements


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
    if delivered != len(server.steps):
        raise AssertionError(f"the live feed contained output for {delivered} of {len(server.steps)} steps")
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
    baseline, rattle = checked_listeners(parser, args)
    arms = [("rattle", rattle), ("baseline", baseline)]
    if args.icu_library_path:
        library = str(args.icu_library_path.resolve(strict=True))
        os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [library, os.environ.get("LD_LIBRARY_PATH")]))
    if args.trials < 1 or args.timeout <= 0 or any(count < 1 for count in args.steps):
        parser.error("trials, step counts, and timeout must be positive")
    if args.cpu is not None and args.cpu not in os.sched_getaffinity(0):
        parser.error("--cpu must be available in this process's CPU affinity")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    with Server(LiveConsoleFixture) as server:
        for step_count in args.steps:
            order = [arm for _ in range(args.trials) for arm in arms]
            random.Random(339 + step_count).shuffle(order)
            for label, executable in order:
                steps = [wire_step(i) for i in range(1, step_count + 1)]
                if args.reporting:
                    reset_console(server, steps)
                else:
                    server.reset(steps)
                timings = run_one(label, executable, step_count, args.timeout, server, args.cpu)
                reporting = verify_reporting(server) if args.reporting else {}
                print(json.dumps({"runner": label, "steps": step_count, **timings,
                                  "reporting": args.reporting, **reporting,
                                  "calls": len(server.calls), "side_effects": step_count}, separators=(",", ":")))


if __name__ == "__main__":
    main()
