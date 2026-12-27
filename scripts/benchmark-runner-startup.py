#!/usr/bin/env python3
"""Compare startup latency, CPU time, peak RSS, and size of two Linux runner archives."""

import argparse
import json
import math
import os
from pathlib import Path
import resource
import statistics
import subprocess
import tarfile
import tempfile


# Keep the measurement process small. Launching from Python can inflate the
# child's peak RSS because Linux accounts for memory before the exec.
TIMER = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <spawn.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

extern char **environ;

int main(int argc, char **argv) {
    if (argc < 2) {
        return 2;
    }

    posix_spawn_file_actions_t actions;
    int error = posix_spawn_file_actions_init(&actions);
    if (error != 0) {
        return 2;
    }
    error = posix_spawn_file_actions_addopen(&actions, STDOUT_FILENO, "/dev/null", O_WRONLY, 0);
    if (error == 0) {
        error = posix_spawn_file_actions_adddup2(&actions, STDOUT_FILENO, STDERR_FILENO);
    }
    if (error != 0) {
        posix_spawn_file_actions_destroy(&actions);
        return 2;
    }

    struct timespec start, end;
    clock_gettime(CLOCK_MONOTONIC, &start);
    pid_t child;
    error = posix_spawn(&child, argv[1], &actions, NULL, &argv[1], environ);
    posix_spawn_file_actions_destroy(&actions);
    if (error != 0) {
        fprintf(stderr, "launch %s: %s\n", argv[1], strerror(error));
        return 1;
    }

    int status;
    struct rusage usage;
    pid_t waited;
    do {
        waited = wait4(child, &status, 0, &usage);
    } while (waited < 0 && errno == EINTR);
    clock_gettime(CLOCK_MONOTONIC, &end);
    if (waited != child || !WIFEXITED(status) || WEXITSTATUS(status) != 0) {
        fprintf(stderr, "%s did not exit successfully\n", argv[1]);
        return 1;
    }

    double wall_ms = (end.tv_sec - start.tv_sec) * 1000.0 + (end.tv_nsec - start.tv_nsec) / 1e6;
    double cpu_ms = (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000.0
        + (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1000.0;
    printf("%.6f %.6f %ld\n", wall_ms, cpu_ms, usage.ru_maxrss);
    return 0;
}
"""


def unpack(archive, directory):
    directory.mkdir()
    with tarfile.open(archive, "r:gz") as package:
        entries = package.getmembers()
        installed = sum(entry.size for entry in entries if entry.isfile())
        package.extractall(directory, members=entries, filter="data")
    listener = directory / "bin" / "Runner.Listener"
    version = subprocess.check_output([listener, "--version"], cwd=directory, text=True).strip()
    return listener, {
        "version": version,
        "archive_bytes": archive.stat().st_size,
        "expanded_file_bytes": installed,
        "listener_bytes": listener.stat().st_size,
    }


def measure(timer, executable, argument, working_directory):
    output = subprocess.check_output([timer, executable, *argument], cwd=working_directory, text=True)
    wall, cpu, rss = output.split()
    return {"wall_ms": float(wall), "cpu_ms": float(cpu), "peak_rss_kib": int(rss)}


def statistics_for(samples):
    summary = {}
    for metric in samples[0]:
        values = sorted(sample[metric] for sample in samples)
        summary[metric] = {
            "median": statistics.median(values),
            "p95": values[math.ceil(len(values) * 0.95) - 1],
            "min": values[0],
            "max": values[-1],
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("rattle", type=Path)
    parser.add_argument("--cpu", type=int, help="Logical CPU to pin both runners to")
    parser.add_argument("--samples", type=int, default=60, help="Measured runs per runner and command")
    parser.add_argument("--warmup", type=int, default=8, help="Warm-up runs per runner and command")
    args = parser.parse_args()
    if args.samples < 1 or args.warmup < 0:
        parser.error("samples must be positive and warmup must be nonnegative")
    if args.cpu is not None:
        os.sched_setaffinity(0, {args.cpu})
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    with tempfile.TemporaryDirectory(prefix="runner-startup-benchmark-") as scratch:
        root = Path(scratch)
        timer = root / "measure"
        subprocess.run(["cc", "-O2", "-x", "c", "-", "-o", timer], input=TIMER, text=True, check=True)
        runners = {
            name: unpack(archive.resolve(), root / name)
            for name, archive in (("original", args.original), ("rattle", args.rattle))
        }
        result = {
            "kernel": os.uname().release,
            "machine": os.uname().machine,
            "cpu_affinity": sorted(os.sched_getaffinity(0)),
            "warmup": args.warmup,
            "samples_per_runner_and_command": args.samples,
            "packages": {name: details for name, (_, details) in runners.items()},
            "timer_reference": statistics_for([measure(timer, "/bin/true", [], root) for _ in range(8)]),
            "commands": {},
        }
        for command in ("--version", "--help"):
            samples = {name: [] for name in runners}
            for index in range(args.warmup + args.samples):
                order = ("original", "rattle") if index % 2 == 0 else ("rattle", "original")
                for name in order:
                    listener, _ = runners[name]
                    sample = measure(timer, listener, [command], listener.parent.parent)
                    if index >= args.warmup:
                        samples[name].append(sample)
            result["commands"][command] = {
                name: {"summary": statistics_for(values), "samples": values}
                for name, values in samples.items()
            }
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
