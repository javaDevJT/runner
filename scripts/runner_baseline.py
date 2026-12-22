#!/usr/bin/env python3
"""Verify the complete parity report against the reviewed case inventory."""

import argparse
import difflib
import json
from pathlib import Path
import re
import sys


BASELINE = Path(__file__).with_name("runner-baseline.txt")


def inventory(lines):
    outcomes = {}
    comparisons = processes = 0
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"Invalid JSON at report line {number}") from None
        if not isinstance(row, dict):
            raise ValueError(f"Expected a report object at line {number}")
        name = row.get("case", row.get("check"))
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name):
            raise ValueError(f"Invalid case name at report line {number}")
        if "listener" in row:
            listener = row["listener"]
            if listener not in ("baseline", "rattle") or row.get("passed") is not True:
                raise ValueError(f"Unsuccessful process check at report line {number}")
            name = f"{listener}/{name}"
            result = row.get("child")
            if result not in ("cleaned-after-job", "survived-until-requested-stop"):
                raise ValueError(f"Missing process outcome at report line {number}")
            processes += 1
        else:
            result = row.get("conclusion", "matched")
            if row.get("matched") is not True or result not in ("matched", "succeeded", "failed", "canceled"):
                raise ValueError(f"Unsuccessful comparison at report line {number}")
            comparisons += 1
        if name in outcomes:
            raise ValueError(f"Duplicate report for {name}")
        outcomes[name] = result
    if not outcomes:
        raise ValueError("Empty parity report")
    return [f"{key} {outcomes[key]}" for key in sorted(outcomes)], comparisons, processes


def verify(report, baseline):
    actual, comparisons, processes = inventory(report)
    expected = baseline.read_text(encoding="utf-8").splitlines()
    if expected != actual:
        diff = difflib.unified_diff(expected, actual, fromfile=baseline.name, tofile="observed", lineterm="")
        raise ValueError("Parity inventory changed\n" + "\n".join(diff))
    return f"Runner comparisons matched {comparisons}/{comparisons}. Process checks passed {processes}/{processes}."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--inventory", action="store_true", help="print observed outcomes for review without comparing")
    args = parser.parse_args()
    try:
        with args.report.open(encoding="utf-8") as report:
            if args.inventory:
                print(*inventory(report)[0], sep="\n")
            else:
                print(verify(report, BASELINE))
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
