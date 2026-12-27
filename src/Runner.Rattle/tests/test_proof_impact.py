"""Exercise the selection boundary with real Git objects and the checked graph."""

from collections import Counter
import json
from operator import itemgetter
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import proof_impact as impact
from proof_batches import select_shard


HEAD = "a" * 40
PROOF = impact.MODELS + "issue_policy/proofs/Lib.antt"
RUNTIME = impact.MODULE + "src/worker.rt"


class HistoryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.git("init", "-q")
        self.write(PROOF, "first")
        self.write(RUNTIME, "record_rules::retain_issue(3)")
        self.write("docs/design.md", "old")
        self.write("src/dev.sh", "old")
        self.write(impact.MODELS + "issue_policy/BUILD.bazel", "old")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Proof test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.root, text=True, stderr=subprocess.PIPE).strip()

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def plan(self, head, base=None, event="pull_request", mode="affected"):
        return impact.plan(self.root, event, self.base if base is None else base, head, mode)[:2]

    def test_exact_commit_and_unique_merge_base(self):
        self.write("src/dev.sh", "only on main")
        base = self.commit()
        self.git("checkout", "-q", "--detach", self.base)
        self.write(PROOF, "new")
        head = self.commit()
        # Never use an uncommitted or base-only change in a PR-head plan.
        self.write("src/dev.sh", "uncommitted")
        token = "issue_policy:" + head
        self.assertEqual(self.plan(head, base), (token, token))
        self.assertEqual(self.plan(head, base, mode="shadow"), (token, "full"))
        self.assertEqual(self.plan(head, base, mode="unknown"), ("full", "full"))
        for event in ("push", "schedule", "workflow_dispatch", "pull_request_target"):
            self.assertEqual(self.plan(head, base, event), ("full", "full"))

    def test_history_or_checkout_uncertainty_never_means_empty(self):
        self.assertEqual(self.plan(self.base), ("full", "full"))
        self.write(PROOF, "new")
        head = self.commit()
        for base in ("", "--help", "0" * 40, "main"):
            self.assertEqual(self.plan(head, base), ("full", "full"))
        self.assertEqual(self.plan(self.base, head), ("full", "full"))
        (self.root / ".git/shallow").write_text(self.base + "\n")
        self.assertEqual(self.plan(head), ("full", "full"))

    def test_both_versions_of_a_runtime_caller(self):
        self.write(RUNTIME, 'wire_rules :: refresh_body(2) // syntax_rules::depth_exceeded(0)')
        self.write("docs/design.md", "update")
        head = self.commit()
        self.assertEqual(self.plan(head)[1], "//record_rules,//wire_rules:" + head)

    def test_docs_only_is_an_explicit_empty_scope(self):
        self.write("docs/design.md", "update")
        head = self.commit()
        scope = "docs-only:" + head
        self.assertEqual(self.plan(head), (scope,) * 2)
        labels = subprocess.check_output([sys.executable, "-B", impact.__file__, "targets", scope],
                                         cwd=self.root, env=dict(os.environ, RUNNER_SOURCE_COMMIT=head))
        self.assertEqual(labels.strip(), b"")

    def test_shared_unknown_deleted_renamed_and_mode_changes(self):
        for path in ["src/dev.sh", impact.MODELS + "issue_policy/BUILD.bazel", "README\n.md",
                     impact.MODELS + "issue_policy/src/new.rt", "delete", "rename", "mode"]:
            with self.subTest(path=path):
                self.git("checkout", "-q", "--detach", self.base)
                file = self.root / PROOF
                if path == "delete":
                    file.unlink()
                elif path == "rename":
                    file.rename(file.with_name("Other.antt"))
                elif path == "mode":
                    file.chmod(0o755)
                else:
                    self.write(path, "new")
                    self.write(PROOF, "new")
                self.assertEqual(self.plan(self.commit()), ("full", "full"))


class ImpactTests(unittest.TestCase):
    def test_changed_controls_and_contract_locks_use_both_sides(self):
        contents = {
            impact.MODELS + "mutations.tsv": ("jobs\tf\ta\tb\n", "action_identity\tg\tx\ty\n"),
            impact.MODELS + "contracts.json": tuple(json.dumps({"issue_policy": n, "mutations.tsv": n})
                                                    for n in (1, 2)),
        }
        roots = impact.changed_libraries(contents.keys(), contents.get)
        self.assertEqual(roots, {"jobs", "action_identity", "issue_policy"})
        for key in ("production.tsv", "boundaries.tsv", "mutations.tsv"):
            with self.assertRaises(ValueError):
                impact.changed_libraries({impact.MODELS + "contracts.json"},
                                         lambda _: [json.dumps({key: n}) for n in (1, 2)])

    def test_real_consumer_closure_and_positive_labels(self):
        roots = impact.changed_libraries({impact.MODULE + "record_rules/mutations.json", PROOF}, None)
        self.assertEqual(roots, {"//record_rules", "issue_policy"})
        prod = impact.selection("//record_rules:" + HEAD, HEAD)
        self.assertEqual(prod.production, {"record_rules"})
        self.assertTrue({"issue_policy", "issue_capacity"} <= prod.protocol)
        self.assertNotIn("action_identity", prod.protocol)
        direct = impact.selection("issue_policy:" + HEAD, HEAD)
        self.assertFalse(direct.production)
        self.assertTrue({"issue_policy", "issue_capacity"} <= direct.protocol)
        self.assertLessEqual(direct.protocol, prod.protocol)
        self.assertEqual(direct.targets(), [f"//github_protocol/{name}:all" for name in sorted(direct.protocol)])
        self.assertEqual(impact.selection("docs-only:" + HEAD, HEAD).targets(), [])
        self.assertEqual(impact.selection("full").targets(), ["//github_protocol/..."])

    def test_unknown_scope_or_wrong_checkout_fails_closed(self):
        with patch.dict(os.environ, RUNNER_SOURCE_COMMIT=HEAD):
            for token in ("", "not_a_library:" + HEAD, "jobs", "jobs:" + "b" * 40,
                          ":" + HEAD, "jobs,:" + HEAD, "//not_a_policy:" + HEAD):
                with self.subTest(scope=token), self.assertRaises(ValueError):
                    impact.selection(token)

    def test_partition_includes_each_selected_case_exactly_once(self):
        cases = [(name, n) for name, count in [("a", 2), ("b", 17), ("c", 64)] for n in range(count)]
        key = itemgetter(0)
        for deps in (None, lambda name: {name, "core"}):
            for allowed in (set(), {"a"}, {"b"}, {"a", "c"}, None):
                expected = [c for c in cases if allowed is None or c[0] in allowed]
                shards = [select_shard(cases, key, (i, 4), deps, allowed=allowed, announce=False)
                          for i in range(4)]
                self.assertEqual(Counter(c for shard in shards for c in shard), Counter(expected))
                self.assertEqual(impact.shard_counts(cases, key, allowed, 4, deps), list(map(len, shards)))
        for shard, allowed in ((None, set()), ((4, 4), set()), ((1, 4), {"missing"})):
            with self.assertRaises(ValueError):
                select_shard(cases, key, shard, allowed=allowed)
        with patch.object(impact, "select_shard", return_value=[]), self.assertRaises(ValueError):
            impact.shard_counts(cases, key, {"a"}, 4)
