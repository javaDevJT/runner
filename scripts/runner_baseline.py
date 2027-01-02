#!/usr/bin/env python3
"""Validate the candidate-only workflow smoke report inventory."""

import argparse
import json
from pathlib import Path
import re
import runpy
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
PARITY_SCRIPT = SCRIPT_DIR / "check-runner-parity.py"
PARITY_EXPECTED_CONCLUSIONS = {
    "files-and-outputs": "succeeded",
    "linux-env-case": "succeeded",
    "typed-dictionary": "succeeded",
    "file-command-context": "succeeded",
    "runner-context": "succeeded",
    "github-context": "succeeded",
    "supplied-github-context": "succeeded",
    "github-credential-output": "succeeded",
    "masked-deployment": "succeeded",
    "failure-and-cleanup": "failed",
    "continue-on-error": "succeeded",
    "pilot-routing": "succeeded",
    "expressions": "succeeded",
    "expression-functions": "succeeded",
    "composite-first-run": "succeeded",
    "node-null-default": "succeeded",
    "flow-node": "succeeded",
    "flow-default": "succeeded",
    "flow-composite": "succeeded",
    "flow-outputs": "succeeded",
    "failed-post": "failed",
    "continued-post": "succeeded",
    "deferred-post": "succeeded",
    "skipped-post": "succeeded",
    "continued-composite-post": "succeeded",
    "post-condition": "failed",
    "multiple-composite-posts": "succeeded",
    "continued-embedded-post": "succeeded",
    "deferred-embedded-post": "succeeded",
    "skipped-local-composite": "succeeded",
    "failed-node-with-post": "failed",
    "expression-failure-cleanup": "failed",
    "local-node-action": "succeeded",
    "nested-node-action": "succeeded",
    "background-node-action": "succeeded",
    "action-service-flags": "succeeded",
    "action-service-boolean-types": "succeeded",
    "hash-files": "succeeded",
    "defaults-and-environment": "succeeded",
    "job-path-priority": "succeeded",
    "empty-job-path": "succeeded",
    "path-prefix-boundaries": "succeeded",
    "shell-environment-precedence": "succeeded",
    "node-environment-precedence": "succeeded",
    "shell-and-directory-overrides": "succeeded",
    "annotations-and-environment-url": "succeeded",
    "composite-outputs": "succeeded",
    "folded-composite": "succeeded",
    "identity-disabled": "succeeded",
    "annotation-ranges": "succeeded",
    "identity-request": "succeeded",
    "mounted-jit-hooks": "succeeded",
    "mounted-jit-mixed-settings": "succeeded",
    "mounted-jit-string-settings": "succeeded",
    "encoded-jit-string-settings": "succeeded",
    "mounted-jit-start-failure": "failed",
    "mounted-jit-complete-failure": "failed",
    "problem-matchers": "succeeded",
    "multiline-matcher": "succeeded",
    "overlapping-masks": "succeeded",
    "legacy-commands": "succeeded",
    "disabled-set-env": "failed",
    "disabled-add-path": "failed",
    "invalid-stop-token": "failed",
    "missing-command-name": "failed",
    "missing-state-name": "failed",
    "invalid-echo": "failed",
    "legacy-property-space": "failed",
    "command-property-boundaries": "succeeded",
    "command-duplicate-properties": "succeeded",
    "blocked-node-options": "succeeded",
    "deprecated-step-commands": "succeeded",
    "steps-context": "succeeded",
    "background-wait": "succeeded",
    "background-case-sensitive-wait": "succeeded",
    "background-safety-flush": "succeeded",
    "background-cancel-failure": "failed",
    "background-repeat-wait": "failed",
    "background-wait-all": "succeeded",
    "background-implicit": "succeeded",
    "background-failure": "failed",
    "background-cancel-handled": "succeeded",
    "background-continue-on-error": "succeeded",
    "background-continue-expression": "succeeded",
    "background-skipped": "succeeded",
    "background-cancel-finished": "succeeded",
    "background-cancel-queued": "succeeded",
    "background-limited": "succeeded",
    "background-partial": "succeeded",
}
# Keep the expected matrix independent of the action metadata and the fixture.
# The two older Grype pins are still in use for the minimized profiles.
SCAN_PROFILES = {
    f"anchore-syft-0.24.4-grype-{grype}-upload-7.0.2-{mode}": days
    for mode, days, versions in (
        ("caller-retention", None, ("7.4.3",)),
        ("qualification", 1, ("7.4.2", "7.4.3")),
        ("partial-minimized", 1, ("7.4.2", "7.4.3")),
        ("full-3-day", 3, ("7.4.3",)),
    )
    for grype in versions
}
SCAN_CASES = {
    f"commons-container-security-{profile}-{scenario}": (profile, days, rejected)
    for profile, days in SCAN_PROFILES.items()
    for scenario, rejected in (("clean", False), ("high-finding", True))
}


def check_scan_report(name, row, number):
    profile, days, rejected = SCAN_CASES[name]
    checks = {
        "profile": profile,
        "scan_step_conclusion": "failed" if rejected else "succeeded",
        "gate": "linux/amd64 FAIL exit=1" if rejected else "linux/amd64 PASS",
        "raw_matches": int(rejected),
        "artifact_uploaded": days is not None,
        "configured_retention_days": days,
    }
    if days is not None:
        checks["artifact_kind"] = "full" if days == 3 else "minimized"
        checks["artifact_file_count"] = 7 if days == 3 else 1
    if days != 3:
        checks["minimized_findings"] = int(rejected)
        checks["synthetic_noise_removed"] = True
    if profile.endswith("-qualification"):
        checks["qualification_marker"] = "FAIL" if rejected else "PASS"
    for key, value in checks.items():
        if key not in row or type(row[key]) is not type(value) or row[key] != value:
            raise ValueError(f"Unexpected container security evidence at line {number}")


SECURITY_CONCLUSIONS = {
    **{name: "failed" if rejected else "succeeded" for name, (_, _, rejected) in SCAN_CASES.items()},
    "commons-security-local-oci": "succeeded",
    "commons-security-ghcr-plan": "succeeded",
    "commons-security-unknown-profile": "failed",
    "commons-security-invalid-tag": "failed",
    "commons-trivy-secret-clean": "succeeded",
    "commons-trivy-secret-rejected": "failed",
    "commons-gitleaks-event-range-report-clean": "succeeded",
    "commons-gitleaks-event-range-report-rejected": "failed",
    "commons-gitleaks-event-range-step-clean": "succeeded",
    "commons-gitleaks-event-range-step-rejected": "failed",
    "commons-gitleaks-gitleaks-default-step-clean": "succeeded",
    "commons-gitleaks-gitleaks-default-step-rejected": "failed",
}
SUITE_CASES = (
    "actions-checkout-v7.0.1",
    "actions-checkout-v7.0.1-sparse-sha",
    "actions-setup-node-v7.2.0",
    "actions-cache-v6.1.0-save-restore-v2",
    "setup-node-npm-cache-v2",
    "actions-upload-download-artifact-v7.0.2-v8.0.2",
    "remote-actions-commons-prepare-report",
    "remote-actions-commons-tool-setup",
    "commons-candidate-oci-archive",
    "commons-candidate-registry",
    "remote-actions-github-script",
    "remote-actions-docker-metadata",
    "remote-actions-docker-compose",
    "remote-astral-sh-setup-uv",
    "github-step-summary-loopback",
    "github-live-console-loopback",
    "github-live-console-rejected-handshake",
    "github-worker-mask-hints-loopback",
    "runner-large-results-log-loopback",
    "runner-large-results-log-inline-seal",
    "runner-large-results-log-single-block",
    "runner-large-results-log-step-rejected",
    "runner-operator-monitor",
    "runner-operator-monitor-unavailable",
)
SUITE_CHECKS = (
    "github-artifact-subject-files",
)
PROCESS_CHILD_OUTCOMES = {
    "process-clean-default": "cleaned-after-job",
    "process-clean-opt-out": "survived-until-requested-stop",
    "process-cleared-marker": "survived-until-requested-stop",
}
SUBJECT_CASE_CONCLUSIONS = {
    "enabled-aggregate": "succeeded",
    "disabled-noop": "succeeded",
    "invalid-command-fails": "failed",
}


def expected_inventory():
    # Derive the workflow cases and expected job conclusions from the fixture
    # definitions so the report gate tracks real coverage, not old observations.
    sys.path.insert(0, str(SCRIPT_DIR))
    try:
        parity = runpy.run_path(str(PARITY_SCRIPT))
    finally:
        if sys.path[0] == str(SCRIPT_DIR):
            sys.path.pop(0)

    cases = list(parity["cases"]())
    observed_conclusions = {case[0]: case[3] for case in cases}
    if observed_conclusions != PARITY_EXPECTED_CONCLUSIONS:
        raise ValueError("parity workflow case inventory or expected outcome categories changed")

    expected = {name: ("case", conclusion) for name, conclusion in PARITY_EXPECTED_CONCLUSIONS.items()}
    expected.update({name: ("case", conclusion) for name, conclusion in SECURITY_CONCLUSIONS.items()})
    for name in SUITE_CASES:
        expected[name] = ("case", None)
    for name in SUITE_CHECKS:
        expected[name] = ("check", None)
    for name, child in PROCESS_CHILD_OUTCOMES.items():
        expected[name] = ("case", child)

    groups = (cases, SECURITY_CONCLUSIONS, SUITE_CASES, SUITE_CHECKS, PROCESS_CHILD_OUTCOMES)
    if len(expected) != sum(map(len, groups)):
        raise ValueError("workflow fixture inventory contains duplicate names")
    if len(expected) != 141 or len(PROCESS_CHILD_OUTCOMES) != 3:
        raise ValueError("review the workflow and process report counts")
    return expected


def inventory(lines, expected=None):
    expected = expected_inventory() if expected is None else expected
    outcomes = {}
    for number, line in enumerate(lines, 1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"Invalid JSON at report line {number}") from None
        if not isinstance(row, dict):
            raise ValueError(f"Expected a report object at line {number}")
        if ("case" in row) == ("check" in row):
            raise ValueError(f"Expected exactly one report name at line {number}")
        key = "case" if "case" in row else "check"
        name = row[key]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]*", name):
            raise ValueError(f"Invalid report name at line {number}")
        if row.get("passed") is not True:
            raise ValueError(f"Unsuccessful report at line {number}")
        if {"matched", "baseline", "original", "rattle"}.intersection(row):
            raise ValueError(f"Comparison-shaped report at line {number}")
        if name not in expected:
            raise ValueError(f"Unexpected report at line {number}")
        if name in outcomes:
            raise ValueError(f"Duplicate report at line {number}")

        kind, expectation = expected[name]
        if kind != key:
            raise ValueError(f"Wrong report kind at line {number}")
        if name in PROCESS_CHILD_OUTCOMES and row.get("child") != expectation:
            raise ValueError(f"Unexpected process outcome at line {number}")
        if name not in PROCESS_CHILD_OUTCOMES and kind == "case" and expectation is not None \
                and row.get("conclusion") != expectation:
            raise ValueError(f"Unexpected workflow conclusion at line {number}")
        if name.startswith("commons-candidate-"):
            changed = "candidate.tar" if name.endswith("-oci-archive") else "grype.json"
            if (row.get("verified") != "fixture" or row.get("modified") != changed
                    or row.get("outcome") != "failure" or row.get("continued") != "success"):
                raise ValueError(f"Unexpected candidate evidence at line {number}")
        if name == "setup-node-npm-cache-v2":
            if row.get("node_version") != "26.13.1" or row.get("jobs") != [
                {"hit": "false", "events": ["miss", "create", "upload", "finalize"]},
                {"hit": "true", "events": ["lookup", "download"]},
            ]:
                raise ValueError(f"Unexpected npm cache lifecycle at line {number}")
        if name in SCAN_CASES:
            check_scan_report(name, row, number)
        if name.startswith("commons-trivy-"):
            count = row.get("finding_count")
            if (row.get("scanner_version") != "0.77.0" or row.get("environment_removed") is not True
                    or row.get("report_redacted") is not True or type(count) is not int
                    or count != int(name.endswith("-rejected"))):
                raise ValueError(f"Unexpected Trivy evidence at line {number}")
        if name.startswith("commons-gitleaks-"):
            profile, gate, case = name.removeprefix("commons-gitleaks-").rsplit("-", 2)
            count = row.get("finding_count")
            if (row.get("policy_profile") != profile or row.get("findings_gate") != gate
                    or row.get("report_redacted") is not True or type(count) is not int
                    or count != int(case == "rejected")):
                raise ValueError(f"Unexpected Gitleaks evidence at line {number}")
        if name == "github-artifact-subject-files":
            cases = row.get("cases")
            if not isinstance(cases, dict) or set(cases) != set(SUBJECT_CASE_CONCLUSIONS):
                raise ValueError(f"Incomplete artifact subject case inventory at line {number}")
            if any(
                not isinstance(cases.get(item), dict) or cases[item].get("conclusion") != conclusion
                for item, conclusion in SUBJECT_CASE_CONCLUSIONS.items()
            ):
                raise ValueError(f"Unexpected artifact subject result at line {number}")
        outcomes[name] = row

    if set(outcomes) != set(expected):
        raise ValueError("Workflow report inventory is incomplete")
    return list(outcomes.values())


def render(rows):
    return "".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        with args.report.open(encoding="utf-8") as report:
            rows = inventory(report)
        sys.stdout.write(render(rows))
    except (OSError, ValueError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
