from contextlib import nullcontext, redirect_stdout
import io
import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

from runner_baseline import SUBJECT_CASE_CONCLUSIONS, expected_inventory, inventory, render


class RunnerWorkflowInventoryTests(unittest.TestCase):
    def setUp(self):
        self.expected = expected_inventory()
        self.assertEqual(len(self.expected), 141)
        self.assertEqual(self.expected["pilot-routing"], ("case", "succeeded"))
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
            if name.startswith("commons-container-security-"):
                profile = name.removeprefix("commons-container-security-").removesuffix("-clean").removesuffix("-high-finding")
                rejected = expected == "failed"
                full = profile.endswith("-full-3-day")
                caller = profile.endswith("-caller-retention")
                row.update(profile=profile, scan_step_conclusion=expected, raw_matches=int(rejected),
                           gate="linux/amd64 FAIL exit=1" if rejected else "linux/amd64 PASS",
                           artifact_uploaded=not caller, configured_retention_days=None if caller else 3 if full else 1)
                if not caller:
                    row.update(artifact_kind="full" if full else "minimized", artifact_file_count=7 if full else 1)
                if not full:
                    row.update(minimized_findings=int(rejected), synthetic_noise_removed=True)
                if profile.endswith("-qualification"):
                    row["qualification_marker"] = "FAIL" if rejected else "PASS"
            if name.startswith("commons-trivy-"):
                row.update(scanner_version="0.77.0", environment_removed=True, report_redacted=True,
                           finding_count=int(name.endswith("-rejected")))
            if name.startswith("commons-gitleaks-"):
                profile, gate, case = name.removeprefix("commons-gitleaks-").rsplit("-", 2)
                row.update(policy_profile=profile, findings_gate=gate, report_redacted=True,
                           finding_count=int(case == "rejected"))
            if name.startswith("commons-candidate-"):
                changed = "candidate.tar" if name.endswith("-oci-archive") else "grype.json"
                row.update(verified="fixture", modified=changed, outcome="failure", continued="success")
            if name == "setup-node-npm-cache-v2":
                row.update(node_version="26.13.1", jobs=[
                    {"hit": "false", "events": ["miss", "create", "upload", "finalize"]},
                    {"hit": "true", "events": ["lookup", "download"]},
                ])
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

    def test_large_log_fixture_emits_exactly_the_reviewed_reports(self):
        script = Path(__file__).with_name("check-runner-large-logs.py")
        main = runpy.run_path(str(script))["main"]
        output = io.StringIO()
        # Run the real report writer without a listener or storage service.
        with patch.object(sys, "argv", [str(script), "--rattle", "unused"]), \
                patch.dict(main.__globals__, checked_candidate=lambda *args: None,
                           Server=lambda _: nullcontext(), run_listener=lambda *args, **mode: mode), \
                redirect_stdout(output):
            main()
        expected = {k: v for k, v in self.expected.items() if k.startswith("runner-large-results-log-")}
        rows = inventory(output.getvalue().splitlines(), expected)
        modes = {row["case"]: row["candidate"] for row in rows}
        self.assertEqual(modes["runner-large-results-log-single-block"], {"sdk": False, "single": True})
        self.assertEqual(modes["runner-large-results-log-step-rejected"],
                         {"sdk": True, "single": True, "reject_step": True})

    def test_setup_node_requires_post_save_then_restore_in_another_job(self):
        name = "setup-node-npm-cache-v2"
        good = next(row for row in self.rows if row.get("case") == name)
        fill, restore = good["jobs"]
        for changes in [
            {"node_version": "24.23.0"},
            {"jobs": [restore]},
            {"jobs": [restore, fill]},
            {"jobs": [{**fill, "events": fill["events"][:-1]}, restore]},
            {"jobs": [fill, {**restore, "hit": False}]},
            {"jobs": [fill, {**restore, "events": ["lookup"]}]},
        ]:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "npm cache lifecycle"):
                inventory(self.lines([{**good, **changes}]), {name: self.expected[name]})

    def test_candidate_verification_requires_success_then_specific_rejection(self):
        for transport, wrong_file in (("oci-archive", "grype.json"), ("registry", "candidate.tar")):
            name = f"commons-candidate-{transport}"
            good = next(row for row in self.rows if row.get("case") == name)
            for changes in ({"verified": ""}, {"modified": wrong_file}, {"outcome": "success"},
                            {"continued": "failure"}):
                with self.subTest(name=name, changes=changes), self.assertRaisesRegex(ValueError, "candidate evidence"):
                    inventory(self.lines([{**good, **changes}]), {name: self.expected[name]})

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

    def test_container_scans_require_their_own_gate_payload_and_retention(self):
        scans = [row for row in self.rows if row.get("case", "").startswith("commons-container-security-")]
        self.assertEqual(len(scans), 12)
        for suffix, key, value in (
                ("caller-retention-clean", "artifact_uploaded", True),
                ("caller-retention-high-finding", "scan_step_conclusion", "succeeded"),
                ("qualification-high-finding", "qualification_marker", "PASS"),
                ("qualification-clean", "configured_retention_days", True),
                ("partial-minimized-high-finding", "minimized_findings", 0),
                ("partial-minimized-clean", "synthetic_noise_removed", False),
                ("full-3-day-clean", "artifact_file_count", 1),
                ("full-3-day-high-finding", "configured_retention_days", 1)):
            target = next(row for row in scans if row["case"].endswith(suffix))
            with self.subTest(suffix=suffix, key=key):
                for change in (dict(target, **{key: value}), {k: v for k, v in target.items() if k != key}):
                    rows = [change if row is target else row for row in self.rows]
                    with self.assertRaisesRegex(ValueError, "container security"):
                        inventory(self.lines(rows), self.expected)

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
