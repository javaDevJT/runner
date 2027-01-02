#!/usr/bin/env python3
"""Combine benchmark outputs into an ordered CSV after validating the trials."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys
from itertools import groupby


HEADER = ("workload", "cpu_affinity", "order", "runner", "wall_ms", "cpu_ms", "peak_rss_kib", "http_calls")
RUNNERS = ("original", "rattle")
RUNTIME_STEPS = {"busy": 1, "context": 1, "masking": 1, "output": 1, "background": 2}
PAIRED_WORKLOAD_STEPS = {**RUNTIME_STEPS, "event": 48}


def affinity(cpus):
    if (not cpus or any(type(cpu) is not int or cpu < 0 for cpu in cpus)
            or cpus != sorted(set(cpus))):
        raise ValueError("Expected an ordered, nonempty CPU set")
    if len(cpus) > 1 and cpus[-1] - cpus[0] + 1 == len(cpus):
        return f"{cpus[0]}-{cpus[-1]}"
    return ",".join(map(str, cpus))


def positive(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError("Expected a positive, finite measurement")
    return value


def cli_rows(result):
    cpu = affinity(result["cpu_affinity"])
    count = positive(result["samples_per_runner_and_command"])
    if type(count) is not int or type(result["warmup"]) is not int or result["warmup"] < 0:
        raise ValueError("Invalid CLI sample or warmup count")
    for name in ("version", "help"):
        samples = result["commands"]["--" + name]
        if set(samples) != set(RUNNERS) or any(len(arm["samples"]) != count for arm in samples.values()):
            raise ValueError(f"Incomplete {name} measurements")
        # The CLI harness stores each runner separately, alternating even during warmup.
        for i in range(count):
            order = RUNNERS if (i + result["warmup"]) % 2 == 0 else RUNNERS[::-1]
            for j, runner in enumerate(order, 1):
                sample = samples[runner]["samples"][i]
                yield (name, cpu, 2 * i + j, runner, positive(sample["wall_ms"]),
                       positive(sample["cpu_ms"]), positive(sample["peak_rss_kib"]), "")


def job_rows(directory, trials, *, runtime=False):
    counts = Counter()
    order = Counter()
    checkouts = set()
    affinities = set()
    for source in ("jobs", "reporting", "checkout"):
        for line in (directory / f"{source}.jsonl").read_text().splitlines():
            row = json.loads(line)
            if "delay_ms" in row or "ignored_continue_requests" in row:
                raise ValueError("Keep transport experiments separate from regular job timings")
            runner = {"baseline": "original", "rattle": "rattle"}[row["runner"]]
            cpu = affinity(row["cpu_affinity"])
            affinities.add(cpu)
            if source == "checkout":
                if row["conclusion"] != "succeeded" or not row["checkout"] or not row["repository_commit"]:
                    raise ValueError("Checkout failed or missing revision")
                checkouts.add((row["checkout"], row["repository_commit"]))
                workload, calls = "checkout", ""
            else:
                reporting = source == "reporting"
                scenario = row.get("workload", "steps")
                steps = row["steps"]
                if row["reporting"] is not reporting or row["side_effects"] != steps:
                    raise ValueError("Job mode or verified step count differs")
                if reporting and (row["live_steps"] != steps or row["archived_steps"] != steps):
                    raise ValueError("Missing live or archived output")
                if scenario == "steps":
                    workload = ("report-" if reporting else "bash-") + str(steps)
                elif runtime and reporting and scenario in RUNTIME_STEPS and steps == RUNTIME_STEPS[scenario]:
                    workload = scenario
                else:
                    raise ValueError("Unexpected job workload, mode or step count")
                calls = positive(row["calls"])
            counts[workload, runner] += 1
            order[workload] += 1
            yield (workload, cpu, order[workload], runner, round(positive(row["elapsed_seconds"]) * 1000, 6),
                   round(positive(row["cpu_seconds"]) * 1000, 6), "", calls)
    workloads = ("bash-1", "bash-16", "report-1", "report-16", "checkout")
    if runtime:
        workloads += tuple(RUNTIME_STEPS)
    if counts != {(w, r): trials for w in workloads for r in RUNNERS}:
        raise ValueError("Job measurements are missing, duplicated or unexpected")
    if len(checkouts) != 1 or len(affinities) != 1:
        raise ValueError("Jobs used different checkout revisions or CPU sets")


def combine(directory, trials, output, *, runtime=False):
    if type(trials) is not int or trials < 1:
        raise ValueError("Expected a positive job trial count")
    runs = [json.loads((directory / "startup.json").read_text())]
    if not runtime:
        runs.append(json.loads((directory / "startup-four.json").read_text()))
        for field in ("packages", "kernel", "machine"):
            if runs[0][field] != runs[1][field]:
                raise ValueError(f"CLI runs disagree on {field}")
    for run, size in zip(runs, (1, 4)):
        if len(run["cpu_affinity"]) != size:
            raise ValueError(f"Expected a CLI run with {size} logical CPUs")
    # Validate every file before emitting a single row.
    rows = [row for run in runs for row in cli_rows(run)]
    rows.extend(job_rows(directory, trials, runtime=runtime))
    if runtime:
        if len({row[1] for row in rows}) != 1:
            raise ValueError("Runtime comparison needs the same CPU for startup and jobs")
        # The CLI harness calls the first archive 'original' even when
        # comparing two Rattle builds. Give this comparison its own labels.
        labels = {"original": "base", "rattle": "candidate"}
        rows = [(*row[:3], labels[row[3]], *row[4:]) for row in rows]
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)


def paired_samples(directory, trials, output):
    """Validate matched AB/BA measurements before writing either comparison."""
    if type(trials) is not int or trials <= 0 or trials % 2:
        raise ValueError("Expected an even, positive number of pairs")
    cpus = set()
    scenarios = set()
    rows = []

    def scenario(row):
        return row.get("workload", "steps"), row["steps"], row["reporting"], row.get("azure_sdk", False)

    for source in ("stock", "prior"):
        seen = set()
        samples = (json.loads(line) for line in (directory / f"{source}.jsonl").read_text().splitlines())
        for key, group in groupby(samples, scenario):
            workload, steps, reporting, sdk = key
            if (key in seen or type(steps) is not int or steps < 1 or type(reporting) is not bool
                    or type(sdk) is not bool or (sdk and not reporting)
                    or (workload not in ("steps", "ephemeral") and PAIRED_WORKLOAD_STEPS.get(workload) != steps)):
                raise ValueError(f"Invalid or repeated scenario in {source}: {key}")
            seen.add(key)
            group = list(group)
            if len(group) != 2 * trials:
                raise ValueError(f"Expected {trials} pairs for {source} {key}")
            for i, row in enumerate(group):
                pair = i // 2 + 1
                expected = ("baseline", "rattle", "rattle", "baseline")[i % 4]
                if (row["runner"] != expected or type(row["pair"]) is not int or row["pair"] != pair
                        or "delay_ms" in row or "ignored_continue_requests" in row):
                    raise ValueError(f"Unexpected pair order or mode in {source} {key} pair {pair}")
                fields = ("side_effects", "live_steps", "archived_steps") if reporting else ("side_effects",)
                if any(type(row[k]) is not int or row[k] != steps for k in fields):
                    raise ValueError(f"Missing step evidence in {source} {key} pair {pair}")
                cpu = affinity(row["cpu_affinity"])
                cpus.add(cpu)
                rows.append((source, workload, steps, reporting, sdk, cpu, pair, i % 2 + 1,
                             source if expected == "baseline" else "candidate",
                             positive(row["elapsed_seconds"]), positive(row["cpu_seconds"]), positive(row["calls"])))
        if not seen or (scenarios and scenarios != seen):
            raise ValueError("Baseline scenarios disagree or are empty")
        scenarios = seen
    if len(cpus) != 1:
        raise ValueError("Measurements used different CPU sets")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("baseline", "workload", "steps", "reporting", "azure_sdk", "cpu_affinity", "pair", "order",
                     "runner", "wall_seconds", "cpu_seconds", "http_calls"))
    writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="benchmark output directory")
    parser.add_argument("--trials", type=int, default=10, help="jobs per runner and workload")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--runtime", action="store_true",
                      help="compare two Rattle builds on one CPU with the extended reporting workloads")
    mode.add_argument("--paired", action="store_true",
                      help="export matched stock.jsonl and prior.jsonl from the paired job harness")
    args = parser.parse_args()
    try:
        if args.paired:
            paired_samples(args.directory, args.trials, sys.stdout)
        else:
            combine(args.directory, args.trials, sys.stdout, runtime=args.runtime)
    except (ValueError, KeyError, TypeError, OSError) as error:
        parser.error(str(error))
