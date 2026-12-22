"""Regression tests for the evidence checks themselves."""

from pathlib import Path
import shutil
import tempfile
import unittest

from proof_inventory import ROOT, REQUIRED, Mutation, inventory
from proof_negative import check_diagnostic


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for path in ["BUILD.bazel", "foreign-contracts.txt", "tests/linux_test.c"]:
            destination = self.root / path
            destination.parent.mkdir(exist_ok=True)
            shutil.copyfile(ROOT / path, destination)
        for directory in ["src", "proofs", *REQUIRED]:
            shutil.copytree(ROOT / directory, self.root / directory)

    def replace(self, path, old, new):
        target = self.root / path
        text = target.read_text()
        self.assertIn(old, text)
        target.write_text(text.replace(old, new, 1))

    def test_intact(self):
        self.assertGreaterEqual(len(inventory(self.root)), sum(len(v.split()) for v in REQUIRED.values()))

    def test_orphan_module(self):
        (self.root / "src/detached.rt").touch()
        with self.assertRaisesRegex(ValueError, "Unaccounted Rattle sources"):
            inventory(self.root)

    def test_unproved(self):
        self.replace("policy/BUILD.bazel", "proved = True", "proved = False")
        with self.assertRaisesRegex(ValueError, "must be proved"):
            inventory(self.root)

    def test_changed_foreign_allowlist(self):
        self.replace("BUILD.bazel", "runner::linux::runner_get_env", "runner::linux::runner_new")
        with self.assertRaisesRegex(ValueError, "allowlist"):
            inventory(self.root)

    def test_contract_mutation(self):
        self.replace("policy/mutations.json", '"original": "    active < limit"',
                     '"original": "ensures capacity"')
        with self.assertRaisesRegex(ValueError, "one edit in the function body"):
            inventory(self.root)

    def test_removed_production_call(self):
        self.replace("src/http.rt", "policy::http_status(", "parse_elsewhere(")
        with self.assertRaisesRegex(ValueError, "no production call"):
            inventory(self.root)

    def test_new_assumption(self):
        with (self.root / "proofs/Lib.antt").open("a") as proof:
            proof.write("\npub axiom extra : Bool\n")
        with self.assertRaisesRegex(ValueError, "logical assumption"):
            inventory(self.root)


class NegativeTests(unittest.TestCase):
    def test_expected_goal_only(self):
        target = "//tmp/case_0:policy"
        case = Mutation("policy", "successful", "sound", "before", "after")
        diagnostic = (f"Checking the theorem of {target} failed:\n"
                      "error: `successful` has goals that its tactic doesn't prove\n"
                      "    goal returns-clause-sound, line 26 : contract\n")
        check_diagnostic(case, target, diagnostic)
        for wrong in (diagnostic.replace("sound", "complete"), diagnostic.replace("successful", "other"),
                      diagnostic.replace(target, "//tmp/case_1:policy"), "error: type mismatch\n",
                      diagnostic + "error: unrelated error\n"):
            with self.subTest(diagnostic=wrong), self.assertRaises(ValueError):
                check_diagnostic(case, target, wrong)


if __name__ == "__main__":
    unittest.main()
