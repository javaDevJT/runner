"""Distribute negative proofs and bound retained Bazel output directories."""

import argparse
from pathlib import Path

ROUNDS = 12


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", nargs=2, type=int, metavar=("INDEX", "COUNT"),
                        help="zero-based CI job index and total number of jobs")
    parser.add_argument("--scope", default="full", help="commit-bound proof selection for a CI shard")
    parser.add_argument("--report", type=Path, help="directory for the verified case count")
    parser.add_argument("bazel")
    parser.add_argument("options", nargs=argparse.REMAINDER)
    return vars(parser.parse_args())


def _columns(cases, library):
    # Bazel keeps successful prerequisites even when the final theorem fails.
    # Keep the same library in each numbered package across invocations so
    # its next case replaces those prerequisites. Each batch still gets a
    # fresh source directory and must prove its own exact set of failures.
    by_library = {}
    for case in cases:
        by_library.setdefault(library(case), []).append(case)

    # Bound Bazel startup and analysis costs to twelve invocations per suite.
    # Shorter columns go last so that dropping exhausted columns never
    # changes the package number of a remaining column.
    columns = [items[start:start + ROUNDS] for items in by_library.values()
               for start in range(0, len(items), ROUNDS)]
    columns.sort(key=len, reverse=True)
    return columns


def _group_by_dependencies(columns, library, prerequisites, count):
    """Keep related columns on the same worker without splitting Bazel slots."""
    plans = [[] for _ in range(count)]
    needed = [set() for _ in range(count)]
    items = [(column, prerequisites(library(column[0]))) for column in columns]
    # Long columns first, then the largest dependency graphs. Stable ties
    # use inventory order, independent of Python's per-process hash seed.
    items.sort(key=lambda item: (len(item[0]), len(item[1])), reverse=True)
    for number, (column, deps) in enumerate(items):
        # Charge each case and each existing prerequisite once. Prefer reuse
        # by charging a new prerequisite one full column for this decision.
        def cost(worker):
            return len(plans[worker]) + len(needed[worker]) + ROUNDS * len(deps - needed[worker])

        # Give each worker one column before considering reuse.
        worker = number if number < count else min(range(count), key=cost)
        plans[worker].extend(column)
        needed[worker].update(deps)
    return plans


def select_shard(cases, library, shard, prerequisites=None, *, allowed=None, announce=True):
    if allowed is not None:
        if shard is None or not allowed <= {library(case) for case in cases}:
            raise ValueError("An affected proof run needs a shard and known libraries")
        cases = [case for case in cases if library(case) in allowed]
    if shard is None:
        return cases
    index, count = shard
    columns = _columns(cases, library)
    # A narrow selection can have fewer columns than workers, even zero.
    # Full runs still reject over-partitioning.
    if not 0 <= index < count or (allowed is None and count > len(columns)):
        raise ValueError(f"Invalid shard index {index} or count {count} for {len(columns)} columns")
    if index >= len(columns):
        return []
    if prerequisites is None:
        # Production libraries share only the standard library.
        selected = [case for column in columns[index::count] for case in column]
    else:
        selected = _group_by_dependencies(columns, library, prerequisites, min(count, len(columns)))[index]
    if announce:
        print(f"Shard {index + 1}/{count} selected {len(selected)}/{len(cases)} mutations.", flush=True)
    return selected


def batches(cases, library):
    columns = _columns(cases, library)
    for number in range(ROUNDS):
        batch = [column[number] for column in columns if number < len(column)]
        if not batch:
            break
        yield batch
