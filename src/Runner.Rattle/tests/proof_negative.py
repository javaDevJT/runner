"""Require a specific failed proof goal from each deliberately bad implementation."""

from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from proof_inventory import ROOT, inventory, read, require


def check_diagnostic(case, target, block):
    """A parse, type, invariant or unrelated proof error cannot satisfy a case."""
    label = f"{case.crate}::{case.function} / {case.clause}"
    require(f"Checking the theorem of {target} failed:" in block,
            f"{label}: missing failed theorem for {target}")
    failures = re.findall(r"^error: (.+)$", block, re.M)
    expected = f"`{case.function}` has goals that its tactic doesn't prove"
    require(failures == [expected], f"{label}: wrong failure {failures}")
    goals = re.findall(r"^\s*goal (returns[^,]*), line \d+ : (.+)$", block, re.M)
    require(any(name.endswith("-clause-" + case.clause) or
                (case.expected and case.expected in proposition)
                for name, proposition in goals), f"{label}: failed a different goal")


def run(bazel, options):
    # Inventory each real crate before generating disposable packages under
    # this Bazel workspace. Only the implementation of one function changes.
    cases = inventory()
    with tempfile.TemporaryDirectory(prefix="proof_negative_", dir=ROOT) as tmp:
        workspace = Path(tmp)
        targets = {}
        for number, case in enumerate(cases):
            package = workspace / f"case_{number}"
            shutil.copytree(ROOT / case.crate, package)
            path = package / "src/lib.rt"
            path.write_text(read(path).replace(case.original, case.mutation), encoding="utf-8")
            targets[f"//{package.relative_to(ROOT)}:{case.crate}"] = case
        # One invocation shares dependencies and bounds concurrency using
        # the same memory and job limits as the positive production build.
        command = [bazel, "build", *options, "--keep_going", "--noshow_progress", "--color=no", *targets]
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        require(result.returncode == 1, f"Expected failed theorem checks, got Bazel exit {result.returncode}")
        seen = set()
        problems = []
        for block in re.split(r"(?m)(?=^ERROR: )", result.stdout):
            match = re.search(r"Checking the theorem of (//\S+) failed:", block)
            if not match:
                if block.startswith("ERROR: ") and not block.startswith("ERROR: Build did NOT complete"):
                    raise ValueError(f"Unexpected build error. {block[:1000]}")
                continue
            target = match[1]
            require(target in targets and target not in seen, f"Unexpected failed target {target}")
            case = targets[target]
            try:
                check_diagnostic(case, target, block)
            except ValueError as error:
                problems.append(str(error))
            seen.add(target)
        missing = [f"{c.crate}::{c.function} / {c.clause}" for t, c in targets.items() if t not in seen]
        if missing:
            problems.append(f"Missing expected proof failures for {missing}")
        require(not problems, "\n".join(problems))
        for case in cases:
            print(f"Rejected {case.crate}::{case.function} regression on {case.clause}")
        print(f"All {len(seen)} proof negative controls passed.")


if __name__ == "__main__":
    try:
        run(sys.argv[1], sys.argv[2:])
    except (ValueError, KeyError, TypeError, OSError, SyntaxError) as error:
        sys.exit(f"Proof regression check failed. {error}")
