"""Require a specific failed proof goal from each deliberately bad implementation."""

from operator import attrgetter
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from proof_batches import arguments, batches, select_shard
from proof_impact import selection
from proof_inventory import ROOT, inventory, read, require


def check_diagnostic(case, target, block):
    """A parse, type, invariant or unrelated proof error cannot satisfy a case."""
    label = f"{case.crate}::{case.function} / {case.clause}"
    require(f"Checking the theorem of {target} failed:" in block,
            f"{label}: missing failed theorem for {target}")
    failures = re.findall(r"^error: (.+)$", block, re.M)
    expected = f"`{case.function}` has goals that its tactic doesn't prove"
    require(failures == [expected], f"{label}: wrong failure {failures}")
    goals = re.findall(r"^[ \t]*goal ([^,\n]+), line \d+ : (.+)$", block, re.M)
    require(all(name.startswith("returns") for name, _ in goals),
            f"{label}: also failed a non-return goal")
    # Different branches may have the same result. Only use the quoted
    # proposition if the compiler omitted the clause name on that goal.
    require(any(name.endswith("-clause-" + case.clause) or
                ("-clause-" not in name and case.expected and case.expected in proposition)
                for name, proposition in goals), f"{label}: failed a different goal")


def mutation_root(root, temporary):
    # Leave production inventory exhaustive while another verifier is running.
    # Bazel treats a colon as a package path separator and searches the
    # workspace first. Reject any path that could shadow a generated target.
    scratch = Path(temporary).resolve()
    require(":" not in str(scratch), "choose a TMPDIR without ':'")
    require(not scratch.is_relative_to(root), "mutation packages must be outside the source tree")
    namespace = "runner_proof_mutations"
    require(not (root / namespace).exists(), f"reserved Bazel package path {namespace} is occupied")
    return scratch / namespace


def run(bazel, options, shard=None, scope="full", report=None):
    cases = inventory()
    require(cases, "No production proof mutations")
    library = attrgetter("crate")
    cases = select_shard(cases, library, shard, allowed=selection(scope).production)
    verified = 0
    for batch in batches(cases, library):
        exercise(bazel, options, batch)
        verified += len(batch)
        print(f"Checked {verified}/{len(cases)} production proof mutations.", flush=True)
    require(verified == len(cases), "Incomplete production mutation run")
    if report is not None:
        (report / "production").write_text(str(verified))
    print(f"All {verified} proof negative controls passed.")


def exercise(bazel, options, cases):
    with tempfile.TemporaryDirectory(prefix="proof_negative_") as tmp:
        workspace = mutation_root(ROOT, tmp)
        targets = {}
        for number, case in enumerate(cases):
            package = workspace / f"case_{number}"
            shutil.copytree(ROOT / case.crate, package)
            path = package / "src/lib.rt"
            path.write_text(read(path).replace(case.original, case.mutation), encoding="utf-8")
            targets[f"//{package.relative_to(workspace.parent)}:{case.crate}"] = case
        # Apply the same memory and job limits as the positive build.
        command = [bazel, "build", *options, "--keep_going", "--noshow_progress", "--color=no",
                   f"--package_path=%workspace%:{workspace.parent}", *targets]
        result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        require(result.returncode == 1, f"Expected failed theorem checks, got Bazel exit {result.returncode}")
        seen = set()
        problems = []
        for block in re.split(r"(?m)(?=^ERROR: )", result.stdout):
            match = re.search(r"Checking the theorem of (//\S+) failed:", block)
            if not match:
                if block.startswith("ERROR: ") and not block.startswith("ERROR: Build did NOT complete"):
                    problems.append(f"Unexpected build error. {block[:1000]}")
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


if __name__ == "__main__":
    try:
        run(**arguments())
    except (ValueError, KeyError, TypeError, OSError, SyntaxError) as error:
        sys.exit(f"Proof regression check failed. {error}")
