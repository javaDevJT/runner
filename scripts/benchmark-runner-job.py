#!/usr/bin/env python3
"""Compare packaged listeners with the same offline jobs and real Bash children."""

import argparse
import itertools
import json
import os
from pathlib import Path
import random
import re
import resource
import shutil
from statistics import median
import tempfile
import time

from runner_console import LiveConsoleFixture, field, reset_console
from runner_fixture import Server, checked_listeners, expression, link_or_copy, mapping, run_fixture_job, time_listener


def wire_step(index, body=""):
    step_id = f"00000000-0000-0000-0000-{index:012d}"
    # The live feed bounds its backlog. Send the marker before any burst
    # and verify all rows separately in the step and job archives.
    prelude = f"printf 'bench-output-%06d\\n' {index}\n"
    check = f'''printf '%s\\n' '{index}' > "benchmark-step-{index}.out"
test "$(cat "benchmark-step-{index}.out")" = '{index}'
'''
    script = "set -eu\n" + (prelude + body + check if body else check + prelude)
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


MASK_WORKLOADS = ("masking", "mask-setup")
WORKLOADS = ("steps", "busy", "context", "event", "ephemeral", *MASK_WORKLOADS, "output", "background")
WORKFLOW_STEPS_UPDATE = "/twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate"


def context_data(event_items):
    event = [{"k": f"item{i}", "v": {"t": 2, "d": [{"k": "value", "v": f"{i:080d}"}]}}
             for i in range(event_items)]
    return {
        "github": {"t": 2, "d": [{"k": "repository", "v": "acme/demo"},
                                   {"k": "event", "v": {"t": 2, "d": event}}]},
        **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
    }


# The first script samples each parent process separately. VmHWM covers only
# the time through this checkpoint, not the whole job or a combined peak.
EVENT_MEMORY = r"""p=$PPID
for role in Runner.Worker Runner.Listener; do
    name= peak= parent=
    while read -r key value units; do
        case "$key" in
            Name:) name=$value ;;
            PPid:) parent=$value ;;
            VmHWM:) peak=$value; break ;;
        esac
    done < "/proc/$p/status"
    [[ $name = "$role" && $peak =~ ^[0-9]+$ && $units = kB ]] || exit 31
    printf '%s %s\n' "$role" "$peak" >> bench-hwm
    p=$parent
done
"""


def event_memory(workspace):
    counters = workspace / "bench-hwm"
    if not counters.is_file():
        raise AssertionError("Missing first-step process peaks")
    match = re.fullmatch(r"Runner\.Worker ([1-9][0-9]*)\nRunner\.Listener ([1-9][0-9]*)\n", counters.read_text())
    if not match:
        raise AssertionError("Invalid first-step process peaks")
    return {"worker_peak_kib": int(match[1]), "listener_peak_kib": int(match[2])}


def prepare(server, workload, count, reporting):
    """Build the same wire message for either listener, outside the timed region."""
    options = {}
    if workload in ("steps", "ephemeral"):
        steps = [wire_step(i) for i in range(1, count + 1)]
    elif workload == "busy":
        # Finish while the server is holding its two-second cancellation poll.
        steps = [wire_step(1, "sleep 1.35\n")]
    elif workload == "context":
        options["contextData"] = context_data(3200)
        step = wire_step(1, '''for i in {0..299}; do
  name=BENCH_$i
  printf -v expected '%080d' "$((i*10))"
  test "${!name}" = "$expected"
done
''')
        step["environment"] = mapping(**{f"BENCH_{i}": expression(f"github.event.item{i*10}.value") for i in range(300)})
        steps = [step]
    elif workload == "event":
        options["contextData"] = context_data(6200)
        body = '''event_file=${GITHUB_EVENT_PATH:?missing GitHub event file}
{
  IFS= read -r first
  IFS= read -r second
} < "$event_file"
[[ ${first//[[:space:]]/} == "{" ]] || exit 1
[[ $second == *'"item0"'* ]] || exit 1
printf '{\\n  "corrupted": true\\n}\\n' > "$event_file"
'''
        steps = [wire_step(index, body + (EVENT_MEMORY if index == 1 else "")) for index in range(1, count + 1)]
    elif workload == "masking":
        # Stock prints the script before the step runs. Assemble the marker
        # at runtime so a literal -SPECIAL always denotes a leaked value.
        steps = [wire_step(1, """awk 'BEGIN {
  suffix = "-" "SPECIAL"
  for (i = 0; i < 80; i++) printf "::add-mask::val-%03d%s\\n", i, suffix
  for (i = 0; i < 12000; i++) printf "row %d: token=val-%03d%s visible\\n", i, i % 80, suffix
}'
""")]
    elif workload == "mask-setup":
        # Isolate registration cost. Probe the first, middle and last
        # original without also timing a high-volume log stream.
        steps = [wire_step(1, """awk 'BEGIN {
  suffix = "-" "SPECIAL"
  for (i = 0; i < 2000; i++) printf "::add-mask::val-%04d%s\\n", i, suffix
  for (i = 0; i < 3; i++) printf "row %d: token=val-%04d%s visible\\n", i, (i == 2 ? 1999 : i * 1000), suffix
}'
""")]
    elif workload == "output":
        steps = [wire_step(1, """awk 'BEGIN {
  for (i = 0; i < 88000; i++) print "row " i ": 0123456789abcdefghijklmnopqrstuvwxyz0123456789"
}'
""")]
    elif workload == "background":
        # Force a real dependency. The foreground shell reads from the FIFO
        # while the coordinator must keep draining the background writer.
        writer = wire_step(1, """mkfifo bench-done
awk 'BEGIN {for (i = 0; i < 96000; i++) printf "row %d: %0100d\\n", i, i}'
timeout 45 bash -ec 'echo finished > bench-done'
""")
        writer["background"] = True
        reader = wire_step(2, """timeout 45 bash -ec '
  until test -p bench-done; do sleep 0.01; done
  read -r result < bench-done
  test "$result" = finished
'
""")
        steps = [writer, reader]
    else:
        raise ValueError("Unknown workload")
    if len(steps) != count:
        raise ValueError("Unexpected workload size")
    if reporting:
        reset_console(server, steps)
        server.job_options.update(options)
    else:
        server.reset(steps, **options)


class DelayedConsole(LiveConsoleFixture):
    """Model request latency and storage that reads without an interim 100."""

    def handle_expect_100(self):
        if (self.server.ignore_continue and self.command == "PUT"
                and self.path.partition("?")[0] in ("/log-blob", "/summary-blob")):
            self.server.ignored_continue_requests += 1
            # Proceed with normal authentication, body checks and final reply.
            return True
        return super().handle_expect_100()

    def parse_request(self):
        if not super().parse_request():
            return False
        if self.server.delay_ms:
            time.sleep(self.server.delay_ms / 1000)
        return True


def trial_order(baseline, rattle, step_count, trials, compare_curl):
    arms = [("rattle", rattle), ("baseline", baseline)]
    shuffle = random.Random(339 + step_count).shuffle
    if compare_curl:
        # In each six-trial block, every launch order occurs exactly once.
        permutations = list(itertools.permutations([*arms, ("rattle-cli", rattle)]))
        for i in range(trials):
            if i % len(permutations) == 0:
                shuffle(permutations)
            yield from permutations[i % len(permutations)]
    else:
        order = arms * trials
        shuffle(order)
        yield from order


def run_one(label, executable, step_count, timeout, server, cpu, work_root=None, *, workload="steps"):
    with tempfile.TemporaryDirectory(prefix=f"runner-bench-{label}-") as workdir:
        root = Path(workdir) / "runner"
        shutil.copytree(executable.parent.parent, root, copy_function=link_or_copy)
        measurements = {}
        environment = {"ACTIONS_RUNNER_RATTLE_CURL_CLI": "1"} if label == "rattle-cli" else None

        def run(work_folder=None):
            timer = time_listener(measurements, cpu, split_cpu=workload == "event")
            options = {"environment": environment, "measure": timer}
            if workload == "ephemeral":
                options["ephemeral"] = True
            if work_folder is not None:
                options["work_folder"] = str(work_folder)
            run_fixture_job(root, server, timeout, label, **options)
            if server.complete.get("conclusion") != "succeeded":
                raise AssertionError(f"{label} job failed")
            if workload == "ephemeral" and os.path.lexists(root / ".runner-rattle"):
                raise AssertionError(f"{label} left an installation after an ephemeral job")
            workspace = (Path(work_folder) if work_folder is not None else root / "_work") / "demo" / "demo"
            for index in range(1, step_count + 1):
                output = workspace / f"benchmark-step-{index}.out"
                if not output.is_file() or output.read_text().strip() != str(index):
                    raise AssertionError(f"{label} missing output from step {index}")
            if workload == "event":
                measurements.update(event_memory(workspace))

        if work_root is None:
            run()
        else:
            # Keep package files in the normal TMPDIR-backed copy above; only
            # the runner's workflow workspace moves to the requested root.
            with tempfile.TemporaryDirectory(prefix=f"runner-bench-work-{label}-", dir=work_root) as work_folder:
                run(work_folder)
        return measurements


def verify_burst(data, workload):
    """Ignore the timestamp, but require the exact payload and order of every row."""
    expected = {"masking": 12000, "mask-setup": 3, "output": 88000, "background": 96000}[workload]
    if workload in MASK_WORKLOADS and b"-SPECIAL" in data:
        raise AssertionError("unmasked archived output")
    seen = 0
    for match in re.finditer(rb"\brow [0-9]+: [^\r\n]*", data):
        if workload in MASK_WORKLOADS:
            payload = "token=*** visible"
        elif workload == "output":
            payload = "0123456789abcdefghijklmnopqrstuvwxyz0123456789"
        else:
            payload = f"{seen:0100d}"
        if match.group() != f"row {seen}: {payload}".encode():
            raise AssertionError(f"unexpected {workload} archive row at position {seen}")
        seen += 1
    if seen != expected:
        raise AssertionError(f"expected {expected} archived rows, found {seen}")


def verify_rattle_step_updates(server):
    """Require one start and completion update for each synthetic top-level step."""
    events = {step["id"]: [] for step in server.steps}
    if len(events) != len(server.steps):
        raise AssertionError("Rattle fixture has duplicate top-level step IDs")
    for record in server.step_updates:
        updates = events.get(record.get("external_id"))
        if updates is not None and record.get("status") in (3, 6):
            updates.append(record["status"])
    for step_id, updates in events.items():
        if updates != [3, 6]:
            raise AssertionError(f"Rattle step {step_id} expected one start and completion update, "
                                 f"found status sequence {updates}")


def reporting_counts(server):
    requests = sum(method == "POST" and path == WORKFLOW_STEPS_UPDATE for method, path in server.calls)
    return {"workflow_step_update_requests": requests, "workflow_step_records": len(server.step_updates)}


def verify_reporting(server, workload="steps", *, rattle=False):
    counts = reporting_counts(server)
    if counts["workflow_step_update_requests"] == 0:
        raise AssertionError("missing workflow step updates")
    if rattle:
        verify_rattle_step_updates(server)
    if not server.feed_connected.is_set():
        raise AssertionError("no authenticated live console connection")
    if not server.feed_messages:
        raise AssertionError("authenticated live console received no messages")
    if server.log_metadata.count(None) != 1 or server.signed_uploads or server.blocks.keys() != server.sealed:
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
    if workload in (*MASK_WORKLOADS, "output", "background"):
        verify_burst(server.log_blobs[server.steps[0]["id"]], workload)
        verify_burst(job, workload)
    if workload in MASK_WORKLOADS:
        lines = [line for msg in server.feed_messages for line in field(msg, "value")]
        if any("-SPECIAL" in line for line in lines):
            raise AssertionError("unmasked live output")
        if workload == "mask-setup":
            verify_burst("\n".join(lines).encode(), workload)
    # Only measure an observed Close on a single connection. A disconnect
    # or retry has no comparable interval and must not appear as zero.
    if (workload == "ephemeral" and server.console_tail_ms is not None
            and server.calls.count(("GET", "/console-feed")) == 1):
        counts["console_tail_ms"] = server.console_tail_ms
    return {"live_steps": delivered, "archived_steps": len(server.steps), **counts}


def run_paired_trials(server, baseline, rattle, step_count, workload, reporting, trials, timeout, cpu,
                      work_root=None, stream=None, azure_sdk=False, request_delay_ms=None):
    arms = (("baseline", baseline), ("rattle", rattle))

    def execute(label, executable):
        prepare(server, workload, step_count, reporting)
        server.ignored_continue_requests = 0
        if azure_sdk:
            # Keep the fixture's expectations and both listeners' upload
            # protocol in sync, including creation, rotation and sealing.
            server.job_options["variables"]["system.github.results_upload_with_sdk"] = {"value": "true"}
            server.sdk = True
        timings = run_one(label, executable, step_count, timeout, server, cpu, work_root=work_root, workload=workload)
        try:
            details = verify_reporting(server, workload, rattle=label in ("rattle", "rattle-cli")) if reporting else {
                "workflow_step_update_requests": None, "workflow_step_records": None,
            }
        except AssertionError as error:
            raise AssertionError(f"{label} {workload}, {step_count} steps, "
                                 f"{timings['elapsed_seconds']:.3f}s: {error}") from error
        return timings, details

    # Warm each package through the same fixture and checks, but omit these
    # runs from both the JSON output and the measured pair numbers.
    for label, executable in arms:
        execute(label, executable)

    for pair in range(1, trials + 1):
        order = arms if pair % 2 else tuple(reversed(arms))
        for label, executable in order:
            timings, details = execute(label, executable)
            scenario = {} if workload == "steps" else {"workload": workload}
            if azure_sdk:
                scenario["azure_sdk"] = True
            if request_delay_ms:
                scenario["delay_ms"] = request_delay_ms
            if getattr(server, "ignore_continue", False):
                scenario["ignored_continue_requests"] = server.ignored_continue_requests
            print(json.dumps({"runner": label, "steps": step_count, "pair": pair, **scenario, **timings,
                              "reporting": reporting, **details, "calls": len(server.calls),
                              "side_effects": step_count}, separators=(",", ":")), file=stream)


def compare_optimizer(server, control, release, trials, timeout, cpu):
    """Compare identical Release sources and native code, changing only the verdict's passes."""
    if cpu is None:
        cpu = min(os.sched_getaffinity(0))
    arms = [("budget", control), ("o3", release)]
    for workload, count, reporting in (("steps", 16, True), ("context", 1, False),
                                       ("masking", 1, True), ("output", 1, True)):
        samples = {name: [] for name, _ in arms}
        # Warm each executable once, then counterbalance the first launch in each pair.
        for pair in range(trials + 1):
            for label, executable in (arms if pair % 2 == 0 else reversed(arms)):
                prepare(server, workload, count, reporting)
                times = run_one(label, executable, count, timeout, server, cpu)
                if reporting:
                    verify_reporting(server, workload)
                if pair:
                    samples[label].append(times)
                    print(json.dumps(dict(workload=workload, optimizer=label, pair=pair, **times)))
        for name, times in samples.items():
            elapsed = median(row["elapsed_seconds"] for row in times)
            used = median(row["cpu_seconds"] for row in times)
            print(f"Optimizer medians {workload} {name} n={len(times)} "
                  f"elapsed={elapsed:.6f}s cpu={used:.6f}s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--baseline", type=Path, required=True, help="baseline bin/Runner.Listener")
    parser.add_argument("--workload", choices=WORKLOADS, default="steps")
    parser.add_argument("--steps", type=int, nargs="+",
                        help="step counts for steps (default 1 16) or ephemeral (default 1)")
    parser.add_argument("--trials", type=int,
                        help="samples per build (default 3, 2 paired, 6 optimizer)")
    parser.add_argument("--compare-optimizer", action="store_true",
                        help="compare the development budget and Release O3 in balanced job pairs")
    parser.add_argument("--compare-curl", type=int, metavar="DELAY_MS",
                        help="also run Rattle with command-line curl and delay every HTTP request in all arms")
    parser.add_argument("--request-delay-ms", type=int, metavar="N",
                        help="delay every accepted HTTP request in a paired reporting run (0-1000 ms)")
    parser.add_argument("--ignore-continue", action="store_true",
                        help="read signed uploads without returning an interim HTTP 100 in a paired reporting run")
    parser.add_argument("--reporting", action="store_true",
                        help="verify authenticated live messages and signed step and job archives")
    parser.add_argument("--paired", action="store_true",
                        help="warm both arms once, then alternate AB/BA order across pairs; requires even --trials")
    parser.add_argument("--azure-sdk", action="store_true",
                        help="use the Azure SDK upload protocol in both arms of a paired reporting run")
    parser.add_argument("--work-root", type=Path,
                        help="place each paired job's fresh runner WorkFolder under this existing directory")
    parser.add_argument("--timeout", type=float, default=60)
    parser.add_argument("--cpu", type=int, help="pin the runner and its descendants to this logical CPU")
    parser.add_argument("--icu-library-path", type=Path, help="extra library directory if the original runner requires ICU")
    args = parser.parse_args()
    if args.azure_sdk and not (args.paired and args.reporting):
        parser.error("--azure-sdk requires --paired and --reporting")
    if args.ignore_continue and not (args.paired and args.reporting):
        parser.error("--ignore-continue requires --paired and --reporting")
    if args.work_root is not None and not args.paired:
        parser.error("--work-root requires --paired")
    if args.paired and (args.compare_optimizer or args.compare_curl is not None):
        parser.error("--paired cannot be combined with --compare-optimizer or --compare-curl")
    if args.work_root is not None:
        try:
            args.work_root = args.work_root.resolve(strict=True)
        except OSError:
            parser.error("--work-root must name an existing directory")
        if not args.work_root.is_dir():
            parser.error("--work-root must name an existing directory")
    if args.trials is None:
        args.trials = 6 if args.compare_optimizer else 2 if args.paired else 3
    if args.compare_optimizer and (args.compare_curl is not None or args.steps or args.reporting
                                   or args.workload != "steps" or args.trials % 2):
        parser.error("--compare-optimizer requires an even --trials count and uses its own workloads")
    if args.compare_curl is not None and (not args.reporting or not 0 <= args.compare_curl <= 1000):
        parser.error("--compare-curl requires --reporting and a request delay from 0 to 1000 ms")
    if args.request_delay_ms is not None and not (args.paired and args.reporting):
        parser.error("--request-delay-ms requires --paired and --reporting")
    if args.request_delay_ms is not None and not 0 <= args.request_delay_ms <= 1000:
        parser.error("--request-delay-ms must be from 0 to 1000 ms")
    if args.steps and args.workload not in ("steps", "ephemeral"):
        parser.error("--steps applies only to the steps and ephemeral workloads")
    if args.workload in ("steps", "ephemeral"):
        args.steps = args.steps or ([1, 16] if args.workload == "steps" else [1])
    else:
        args.steps = [{"event": 48, "background": 2}.get(args.workload, 1)]
    if args.paired:
        if args.trials < 1:
            parser.error("--paired requires a positive --trials count")
        if args.trials % 2:
            parser.error("--paired requires an even --trials count")
    baseline, rattle = checked_listeners(parser, args)
    if args.icu_library_path:
        library = str(args.icu_library_path.resolve(strict=True))
        os.environ["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, [library, os.environ.get("LD_LIBRARY_PATH")]))
    if args.trials < 1 or args.timeout <= 0 or any(count < 1 for count in args.steps):
        parser.error("trials, step counts, and timeout must be positive")
    if args.cpu is not None and args.cpu not in os.sched_getaffinity(0):
        parser.error("--cpu must be available in this process's CPU affinity")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    if args.compare_optimizer:
        with Server(LiveConsoleFixture) as server:
            compare_optimizer(server, baseline, rattle, args.trials, args.timeout, args.cpu)
        return

    compare = args.compare_curl is not None
    delayed = compare or bool(args.request_delay_ms) or args.ignore_continue
    with Server(DelayedConsole if delayed else LiveConsoleFixture) as server:
        server.ignore_continue = args.ignore_continue
        server.delay_ms = args.compare_curl if compare else args.request_delay_ms
        for step_count in args.steps:
            if args.paired:
                run_paired_trials(server, baseline, rattle, step_count, args.workload, args.reporting,
                                  args.trials, args.timeout, args.cpu, args.work_root, azure_sdk=args.azure_sdk,
                                  request_delay_ms=args.request_delay_ms)
                continue
            for label, executable in trial_order(baseline, rattle, step_count, args.trials, compare):
                prepare(server, args.workload, step_count, args.reporting)
                timings = run_one(label, executable, step_count, args.timeout, server, args.cpu, workload=args.workload)
                try:
                    reporting = verify_reporting(server, args.workload, rattle=label in ("rattle", "rattle-cli")) \
                        if args.reporting else {"workflow_step_update_requests": None, "workflow_step_records": None}
                except AssertionError as error:
                    raise AssertionError(f"{label} {args.workload}, {step_count} steps, "
                                         f"{timings['elapsed_seconds']:.3f}s: {error}") from error
                scenario = {} if args.workload == "steps" else {"workload": args.workload}
                if compare:
                    scenario["delay_ms"] = args.compare_curl
                print(json.dumps({"runner": label, "steps": step_count, **scenario, **timings,
                                  "reporting": args.reporting, **reporting,
                                  "calls": len(server.calls), "side_effects": step_count}, separators=(",", ":")))


if __name__ == "__main__":
    main()
