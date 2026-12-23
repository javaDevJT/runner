import json
import unittest

from runner_baseline import SUBJECT_CASE_CONCLUSIONS, expected_inventory, inventory, render


class RunnerWorkflowInventoryTests(unittest.TestCase):
    def setUp(self):
        self.expected = expected_inventory()
        self.assertEqual(len(self.expected), 114)
        self.assertIn("remote-actions-commons-tool-setup", self.expected)
        self.assertIn("remote-actions-github-script", self.expected)
        self.assertIn("remote-actions-docker-metadata", self.expected)
        self.assertIn("remote-actions-docker-compose", self.expected)
        self.assertIn("remote-astral-sh-setup-uv", self.expected)
        self.rows = []
        for name, (kind, expected) in self.expected.items():
            key = "check" if kind == "check" else "case"
            row = {key: name, "passed": True}
            if name in ("process-clean-default", "process-clean-opt-out", "process-cleared-marker"):
                row["child"] = expected
            elif kind == "case" and expected is not None:
                row["conclusion"] = expected
            if name.startswith("commons-trivy-"):
                row.update(scanner_version="0.77.0", environment_removed=True, report_redacted=True,
                           finding_count=int(name.endswith("-rejected")))
            if name.startswith("commons-gitleaks-"):
                profile, gate, case = name.removeprefix("commons-gitleaks-").rsplit("-", 2)
                row.update(policy_profile=profile, findings_gate=gate, report_redacted=True,
                           finding_count=int(case == "rejected"))
            if name == "github-artifact-subject-files":
                row["cases"] = {
                    case: {"conclusion": conclusion}
                    for case, conclusion in SUBJECT_CASE_CONCLUSIONS.items()
                }
            self.rows.append(row)

    def lines(self, rows):
        return [json.dumps(row) for row in rows]

    def test_full_inventory_keeps_expected_negative_workflow_results(self):
        observed = inventory(self.lines(self.rows), self.expected)
        self.assertEqual(len(observed), len(self.expected))
        self.assertIn('"passed":true', render(observed))
        self.assertTrue(any(row.get("conclusion") == "failed" for row in observed))
        self.assertEqual(sum(row["case"].startswith("process-") for row in observed if "case" in row), 3)

    def test_missing_duplicate_and_unknown_reports_fail_closed(self):
        for rows in (self.rows[:-1], [*self.rows, self.rows[0]], [*self.rows, {"case": "extra", "passed": True}]):
            with self.subTest(count=len(rows)), self.assertRaises(ValueError):
                inventory(self.lines(rows), self.expected)

    def test_failed_or_malformed_report_is_rejected_without_echoing_data(self):
        for row in (
            {**self.rows[0], "passed": False},
            {**self.rows[0], "matched": True},
            {"case": "unexpected\n::error::injected", "passed": True},
            {"case": "success", "check": "ambiguous", "passed": True},
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                inventory(self.lines([row]), self.expected)
        with self.assertRaises(ValueError) as error:
            inventory(["not-json ::error::injected"], self.expected)
        self.assertNotIn("injected", str(error.exception))

    def test_trivy_requires_the_pinned_scanner_policy_redaction_and_cleanup(self):
        for case, expected in (("clean", "succeeded"), ("rejected", "failed")):
            name = f"commons-trivy-secret-{case}"
            self.assertEqual(self.expected[name], ("case", expected))
            for change in ({"scanner_version": "other"}, {"report_redacted": False},
                           {"finding_count": int(case == "clean")}, {"finding_count": True},
                           {"environment_removed": False}):
                with self.subTest(name=name, change=change), self.assertRaisesRegex(ValueError, "Trivy"):
                    rows = [dict(r, **change) if r.get("case") == name else r for r in self.rows]
                    inventory(self.lines(rows), self.expected)

    def test_gitleaks_proves_the_requested_gate_and_redaction(self):
        for variant in ("event-range-report", "event-range-step", "gitleaks-default-step"):
            for case, expected in (("clean", "succeeded"), ("rejected", "failed")):
                name = f"commons-gitleaks-{variant}-{case}"
                self.assertEqual(self.expected[name], ("case", expected))
                for change in ({"policy_profile": "other"}, {"findings_gate": ""},
                               {"finding_count": int(case == "clean")}, {"finding_count": False},
                               {"report_redacted": False}):
                    with self.subTest(name=name, change=change), self.assertRaisesRegex(ValueError, "Gitleaks"):
                        rows = [dict(r, **change) if r.get("case") == name else r for r in self.rows]
                        inventory(self.lines(rows), self.expected)

    def test_prepare_rejections_cannot_report_success(self):
        for name in ("commons-security-invalid-tag", "commons-security-unknown-profile"):
            self.assertEqual(self.expected[name], ("case", "failed"))
            rows = [dict(row, conclusion="succeeded") if row.get("case") == name else row for row in self.rows]
            with self.assertRaisesRegex(ValueError, "Unexpected workflow conclusion"):
                inventory(self.lines(rows), self.expected)

    def test_negative_and_process_outcomes_are_checked_directly(self):
        rows = [dict(row) for row in self.rows]
        negative = next(row for row in rows if row.get("conclusion") == "failed")
        negative["conclusion"] = "succeeded"
        with self.assertRaisesRegex(ValueError, "conclusion"):
            inventory(self.lines(rows), self.expected)

        rows = [dict(row) for row in self.rows]
        process = next(row for row in rows if row.get("case") == "process-clean-default")
        process["child"] = "survived-until-requested-stop"
        with self.assertRaisesRegex(ValueError, "process outcome"):
            inventory(self.lines(rows), self.expected)


if __name__ == "__main__":
    unittest.main()
