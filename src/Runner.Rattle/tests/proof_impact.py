"""Plan pull-request proofs on the host and expand the same scope in BuildKit."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from operator import attrgetter
import os
from pathlib import Path
import re
import subprocess
import sys

import proof_inventory as production
from proof_batches import select_shard

sys.path.insert(0, str(production.ROOT / "github_protocol"))
import check as protocol


MODULE = "src/Runner.Rattle/"
MODELS = MODULE + "github_protocol/"
LIBRARY_FILES = {"src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt", "proofs/Invariants.antt"}
COMMIT = re.compile("[0-9a-f]{40}")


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
        seen.update(protocol.PRODUCTION_DEPS.get(current, ()))
        pending.extend(protocol.MODEL_DEPS.get(current, ()))
    return seen - {name}


@dataclass(frozen=True)
class Selection:
    # None means the full suite. An empty set means no cases in this suite.
    production: set[str] | None = None
    protocol: set[str] | None = None

    def targets(self):
        if self.protocol is None:
            return ["//github_protocol/..."]
        return [f"//github_protocol/{name}:all" for name in sorted(self.protocol)]


def selection(scope: str, head: str | None = None) -> Selection:
    if scope == "full":
        return Selection()
    names, _, revision = scope.partition(":")
    if not COMMIT.fullmatch(revision) or revision != (head or os.environ.get("RUNNER_SOURCE_COMMIT")):
        raise ValueError("Proof scope does not match the checked-out commit")
    roots = set() if names == "docs-only" else set(names.split(","))
    policies = {"//" + name for name in production.REQUIRED}
    models = {path.parent.name for path in protocol.ROOT.glob("*/BUILD.bazel")}
    if not roots <= policies | models:
        raise ValueError("Unknown library in proof scope")
    consumers = {name for name in models if name in roots or prerequisites(name) & roots}
    return Selection({name[2:] for name in roots & policies}, consumers)


def changed_libraries(paths, versions):
    """Map regular file edits only. Both versions contribute to the plan."""
    roots = set()
    for path in paths:
        if path == "README.md" or re.fullmatch(r"docs/[\w./-]+\.md", path):
            continue
        if path == MODELS + "contracts.json":
            before, after = map(json.loads, versions(path))
            if not isinstance(before, dict) or not isinstance(after, dict) or before.keys() != after.keys():
                raise ValueError("contract inventory changed")
            for key in before:
                if before[key] != after[key]:
                    if key == "mutations.tsv" and MODELS + key in paths:
                        continue
                    if key in protocol.TABLES:
                        raise ValueError("shared contract table changed")
                    roots.add(key)
        elif path == MODELS + "mutations.tsv":
            before, after = (set(text.splitlines()) for text in versions(path))
            if before == after:
                raise ValueError("control ordering changed")
            for row in before ^ after:
                name, _, _, _ = row.split("\t")
                roots.add(name)
        elif path.startswith(MODELS):
            name, _, file = path[len(MODELS):].partition("/")
            if file not in LIBRARY_FILES | {"sources.tsv", "README.md"}:
                raise ValueError("shared protocol input changed")
            roots.add(name)
        elif path.startswith(MODULE):
            name, _, file = path[len(MODULE):].partition("/")
            if name in production.REQUIRED and file in LIBRARY_FILES | {"mutations.json"}:
                roots.add("//" + name)
            elif name == "src" and re.fullmatch(r"\w+\.rt", file) and file not in {"main.rt", "linux.rt"}:
                # The runner itself always builds. Also check the policies used
                # by this caller, including calls removed by the change.
                for text in versions(path):
                    calls = {call.partition("::")[0] for call in production.runtime_calls(text)}
                    libraries = calls & production.REQUIRED.keys()
                    if not libraries:
                        raise ValueError("no verified policy calls in a runtime module")
                    roots.update("//" + lib for lib in libraries)
            else:
                raise ValueError("shared or unknown runner input changed")
        else:
            raise ValueError("change outside the proof map")
    return roots


def diff_scope(repo: Path, base: str, head: str) -> str:
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, stderr=subprocess.PIPE).decode()

    if not COMMIT.fullmatch(base) or not COMMIT.fullmatch(head) or git("rev-parse", "HEAD").strip() != head:
        raise ValueError("missing revision or mismatched checkout")
    if git("rev-parse", "--is-shallow-repository").strip() != "false":
        raise ValueError("shallow history")
    ancestor = git("merge-base", "--all", base, head).strip()
    if not COMMIT.fullmatch(ancestor):
        raise ValueError("ambiguous merge base")
    diff = git("diff", "--raw", "-z", "--no-ext-diff", "--no-renames", "--ignore-submodules=none",
               ancestor, head, "--")
    fields = diff.split("\0")
    if not diff or fields.pop() or len(fields) % 2:
        raise ValueError("empty or invalid diff")
    for record in fields[::2]:
        if not re.fullmatch(r":(100644|100755) \1 [0-9a-f]+ [0-9a-f]+ M", record):
            raise ValueError("added, removed, renamed or changed file type or mode")

    def versions(path):
        return (git("show", f"{ref}:{path}") for ref in (ancestor, head))

    roots = changed_libraries(set(fields[1::2]), versions)
    return (",".join(sorted(roots)) or "docs-only") + ":" + head


def plan(repo, event, base, head, mode):
    if event != "pull_request" or mode not in {"shadow", "affected"}:
        return "full", "full", "Full suite required by event or mode."
    try:
        candidate = diff_scope(repo, base, head)
        selection(candidate, head)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        reason = str(error) if type(error) is ValueError else "unavailable history or malformed data"
        return "full", "full", f"Full suite selected because of {reason}."
    if mode == "shadow":
        return candidate, "full", "Shadow mode. CI runs the full suite."
    return candidate, candidate, "Affected proofs enabled for this pull request."


def shard_counts(cases, key, allowed, count, deps=None):
    """Check the complete partition before any worker can report success."""
    expected = [case for case in cases if allowed is None or key(case) in allowed]
    shards = [select_shard(cases, key, (i, count), deps, allowed=allowed, announce=False) for i in range(count)]
    if Counter(case for shard in shards for case in shard) != Counter(expected):
        raise ValueError("Mutation plan omitted or repeated a case")
    return [len(shard) for shard in shards]


def publish(args):
    candidate, scope, reason = plan(production.ROOT.parents[1], args.event, args.base, args.head, args.mode)
    # Use the same checked inventories as both workers. Fail on inventory
    # errors even if this change would run no mutations at all.
    policies = production.inventory()
    definitions, _, locks = protocol.inventory(protocol.ROOT, None)
    protocol.reviewed(protocol.ROOT, locks)
    models = protocol.cases(protocol.ROOT, definitions)

    def counts(token):
        selected = selection(token, args.head)
        a = shard_counts(policies, attrgetter("crate"), selected.production, args.shards)
        b = shard_counts(models, attrgetter("library"), selected.protocol, args.shards, prerequisites)
        return a, b

    a, b = counts(candidate)
    proposed = selection(candidate, args.head)
    model_count = len(definitions) if proposed.protocol is None else len(proposed.protocol)
    print("### Linux proof selection\n")
    print(reason, "Source guards, runner proofs, tests and packaging always run.\n")
    print(f"Proposed scope covers {model_count}/{len(definitions)} protocol libraries, "
          f"{sum(a)}/{len(policies)} production and {sum(b)}/{len(models)} protocol controls.")
    if candidate != "full":
        print(f"\nDirect inputs \x60{candidate.partition(':')[0]}\x60")
    if candidate != scope:
        a, b = counts(scope)
    reports = {f"shard_{i}": f"{args.shards}:{x}:{y}" for i, (x, y) in enumerate(zip(a, b))}
    print(f"\nExpected worker reports (workers, production, protocol) \x60{json.dumps(reports)}\x60")
    if args.output:
        with args.output.open("a") as stream:
            print(f"scope={scope}", file=stream)
            print(f"reports={json.dumps(reports)}", file=stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preview = commands.add_parser("plan")
    preview.add_argument("--base", required=True)
    preview.add_argument("--head", required=True)
    preview.add_argument("--event", default="pull_request")
    preview.add_argument("--mode", default="shadow")
    preview.add_argument("--shards", type=int, default=4)
    preview.add_argument("--output", type=Path)
    commands.add_parser("targets").add_argument("scope")
    args = parser.parse_args()
    if args.command == "targets":
        print(" ".join(selection(args.scope).targets()))
    else:
        publish(args)
