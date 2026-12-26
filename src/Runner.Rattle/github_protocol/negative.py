#!/usr/bin/env python3
"""Require an actual failed return obligation for deliberate protocol regressions."""

from __future__ import annotations

from operator import attrgetter
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True

from check import MODEL_DEPS, PRODUCTION_DEPS, ROOT, Definition, Mutation, cases, inventory, reviewed
from upstream import require

sys.path.insert(0, str(ROOT.parent / "tests"))
from proof_batches import arguments, batches, select_shard


def diagnostic(case: Mutation, target: str, definition: Definition, output: str) -> None:
    label = f"{case.library}.{case.function}"
    require(f"Checking the theorem of {target} failed:" in output,
            f"{label}: missing failed theorem check")
    errors = re.findall(r"^error: (.*)$", output, re.M)
    require(errors == [f"\x60{case.function}\x60 has goals that its tactic doesn't prove"],
            f"{label}: unexpected failure {errors}")
    goals = re.findall(r"^[ \t]*goal ([^\n,]+), line \d+ :", output, re.M)
    # Multiple branches can fail the same named return clause. A simultaneous
    # loop, overflow, unknown clause or unrelated goal is an invalid control.
    require(goals and all(name.startswith("returns") and
                          any(clause and name.endswith("-clause-" + clause) for clause in definition.clauses)
                          for name in goals),
            f"{label}: the changed function must fail its own return contract")


def verify_output(output: str, targets: dict[str, tuple[Mutation, Definition]]) -> None:
    seen = set()
    for block in re.split(r"(?m)(?=^ERROR: )", output):
        error = re.search(r"Checking the theorem of (//\S+) failed:", block)
        if not error:
            require(not block.startswith("ERROR: ") or block.startswith("ERROR: Build did NOT complete"),
                    f"unexpected build failure: {block[:800]}")
            continue
        target = error[1]
        require(target in targets and target not in seen, f"unexpected failed target {target}")
        case, definition = targets[target]
        diagnostic(case, target, definition, block)
        seen.add(target)
    missing = [f"{case.library}.{case.function}" for name, (case, _) in targets.items() if name not in seen]
    require(not missing, f"missing expected failures: {', '.join(missing)}")


def prerequisites(name: str) -> set[str]:
    """Follow the same dependency lists that check_build verifies against Bazel."""
    seen = set()
    pending = [name]
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        # Production labels include // and have no further project dependencies.
        seen.update(PRODUCTION_DEPS.get(current, ()))
        pending.extend(MODEL_DEPS.get(current, ()))
    return seen - {name}


def run(bazel: str, options: list[str], shard: list[int] | None = None) -> None:
    definitions, _, locks = inventory(ROOT, None)
    reviewed(ROOT, locks)
    tests = cases(ROOT, definitions)
    require(tests, "no protocol mutations")
    library = attrgetter("library")
    tests = select_shard(tests, library, shard, prerequisites)
    verified = 0
    for batch in batches(tests, library):
        exercise(bazel, options, batch, definitions)
        verified += len(batch)
        print(f"Checked {verified}/{len(tests)} protocol mutations.", flush=True)
    require(verified == len(tests), "incomplete protocol mutation run")
    print(f"Rattle rejected all {verified} protocol mutations on the intended return obligations.")


def exercise(bazel: str, options: list[str], tests: list[Mutation],
             definitions: dict[str, dict[str, Definition]]) -> None:
    # The Bazel package search path admits temporary sibling packages while
    # keeping edited Rattle files outside the checkout, even on interruption.
    with tempfile.TemporaryDirectory(prefix="runner_protocol_") as directory:
        scratch = Path(directory).resolve()
        require(":" not in str(scratch), "choose a TMPDIR without a path separator ':'")
        targets = {}
        for number, case in enumerate(tests):
            name = f"protocol_regression_{number}"
            require(not (ROOT.parent / name).exists(), f"occupied Bazel package {name}")
            package = scratch / name
            shutil.copytree(ROOT / case.library, package)
            implementation = package / "src/lib.rt"
            definition = definitions[case.library][case.function]
            implementation.write_text(case.apply(implementation.read_text(), definition))
            targets[f"//{name}:{case.library}"] = case, definition

        command = [bazel, "build", *options, "--keep_going", "--noshow_progress", "--color=no",
                   f"--package_path=%workspace%:{scratch}", *targets]
        result = subprocess.run(command, cwd=ROOT.parent, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
        require(result.returncode == 1, f"expected rejected proofs, Bazel returned {result.returncode}")
        verify_output(result.stdout, targets)


if __name__ == "__main__":
    try:
        run(**arguments())
    except (OSError, ValueError, SyntaxError) as exc:
        sys.exit(f"protocol negative control failed: {exc}")
