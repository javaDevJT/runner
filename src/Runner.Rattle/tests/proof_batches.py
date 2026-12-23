"""Bound the number of retained Bazel output directories for negative proofs."""


def batches(cases, library):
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
    rounds = 12
    columns = [items[start:start + rounds] for items in by_library.values()
               for start in range(0, len(items), rounds)]
    columns.sort(key=len, reverse=True)
    for number in range(rounds):
        batch = [column[number] for column in columns if number < len(column)]
        if not batch:
            break
        yield batch
