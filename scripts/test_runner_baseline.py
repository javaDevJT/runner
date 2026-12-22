import json
from pathlib import Path
import tempfile
import unittest

from runner_baseline import verify


class RunnerBaselineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.expected = Path(folder.name) / "baseline.txt"
        self.expected.write_text("action matched\nfailure failed\nrattle/process cleaned-after-job\n")
        self.rows = [
            {"case": "failure", "conclusion": "failed", "matched": True},
            {"check": "action", "matched": True},
            {"listener": "rattle", "case": "process", "passed": True, "child": "cleaned-after-job"},
        ]

    def check(self, rows):
        return verify(map(json.dumps, rows), self.expected)

    def test_expected_failures_and_order(self):
        self.assertEqual(self.check(reversed(self.rows)), "Runner comparisons matched 2/2. Process checks passed 1/1.")

    def test_truncated_duplicate_or_unexpected_report(self):
        for rows in ([], self.rows[:-1], self.rows * 2, [*self.rows, {"case": "extra", "matched": True}]):
            with self.subTest(count=len(rows)), self.assertRaises(ValueError):
                self.check(rows)

    def test_result_drift(self):
        for index, patch in (
            (0, {"conclusion": "succeeded"}), (0, {"matched": False}), (1, {"matched": "true"}),
            (2, {"passed": False}), (2, {"listener": "baseline"}), (2, {"child": "survived-until-requested-stop"}),
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                rows = self.rows.copy()
                rows[index] = {**rows[index], **patch}
                self.check(rows)

    def test_malformed_result_does_not_echo_raw_output(self):
        for line in ("do-not-echo", '["do-not-echo"]', '{"case": "line\\ndo-not-echo"}'):
            with self.subTest(line=line), self.assertRaises(ValueError) as error:
                verify([line], self.expected)
            self.assertNotIn("do-not-echo", str(error.exception))
