"""Distribute negative proofs and bound retained Bazel output directories."""

import argparse

ROUNDS = 12


def arguments():
    parser = argparse.ArgumentParser()
    parser.add_argument("--shard", nargs=2, type=int, metavar=("INDEX", "COUNT"),
                        help="zero-based CI job index and total number of jobs")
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


def select_shard(cases, library, shard):
    if shard is None:
        return cases
    index, count = shard
    columns = _columns(cases, library)
    if not 0 <= index < count <= len(columns):
        raise ValueError(f"Invalid shard index {index} or count {count} for {len(columns)} columns")
    # Stripe whole columns in stable inventory order. Splitting individual
    # cases would duplicate almost every library's output slot on each worker.
    selected = [case for column in columns[index::count] for case in column]
    print(f"Shard {index + 1}/{count} selected {len(selected)}/{len(cases)} mutations.", flush=True)
    return selected


def batches(cases, library):
    columns = _columns(cases, library)
    for number in range(ROUNDS):
        batch = [column[number] for column in columns if number < len(column)]
        if not batch:
            break
        yield batch
