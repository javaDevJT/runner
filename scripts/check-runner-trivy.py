#!/usr/bin/env python3
"""Exercise the pinned Commons Trivy composite against synthetic local files."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from runner_fixture import (
    COMMONS,
    PinnedAction,
    Server,
    action_step,
    checked_candidate,
    download_actions,
    download_verified,
    expression,
    link_or_copy,
    mapping,
    run_fixture_job,
)


TRIVY_ACTION = PinnedAction(
    "aquasecurity/trivy-action",
    "ed142fd0673e97e23eac54620cfb913e5ce36c25",
    "811eacf1f4e35fe33b56a4bd92eed9276b4add6b8e893f5815520892a359805b",
)
SETUP_TRIVY = PinnedAction(
    "aquasecurity/setup-trivy",
    "3fb12ec12f41e471780db15c232d5dd185dcb514",
    "28acd66a4c097467addc7370b0f466e9f514815de1e323015061b649a69a491e",
)
ACTIONS_CACHE = PinnedAction(
    "actions/cache",
    "27d5ce7f107fe9357f9df03efb73ab90386fccae",
    "34ad9b69ecadd24cd950e92092f8b57d95685a4ff0f9afaa5a8e1530ee5397b1",
)
SKIPPED_ACTIONS = (SETUP_TRIVY, ACTIONS_CACHE)
SCANNER_VERSION = "0.77.0"
SCANNER_FILENAME = "trivy_0.77.0_Linux-64bit.tar.gz"
SCANNER_SHA256 = "c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6"
SCANNER_URL = f"https://github.com/aquasecurity/trivy/releases/download/v{SCANNER_VERSION}/{SCANNER_FILENAME}"
RULE_ID = "synthetic-policy-marker"
MARKER = "FIXTURE_TRIVY_POLICY_MARKER_NOT_A_SECRET_42"
SOURCE_DIR = "trivy-fixture"
CONFIG_NAME = "trivy-secret.yaml"
REPORT_PATH = expression("format('{0}/trivy-report.json', github.workspace)")


def scanner_archive(args, directory):
    if args.trivy_archive is not None:
        archive = args.trivy_archive.resolve()
        if not archive.is_file():
            raise RuntimeError(f"Trivy archive not found: {archive}")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != SCANNER_SHA256:
            raise RuntimeError(f"Trivy archive checksum mismatch: {archive}")
        return archive
    archive = Path(directory) / SCANNER_FILENAME
    download_verified(archive, SCANNER_URL, SCANNER_SHA256)
    return archive


def extract_scanner(archive, directory):
    destination = Path(directory) / "trivy-bin"
    destination.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, mode="r:gz") as tar:
        member = tar.getmember("trivy")
        if not member.isfile():
            raise RuntimeError("pinned Trivy archive does not contain a regular trivy executable")
        source = tar.extractfile(member)
        if source is None:
            raise RuntimeError("could not read trivy from the pinned archive")
        binary = destination / "trivy"
        binary.write_bytes(source.read())
    binary.chmod(0o755)
    path = os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")
    parts = path.split(os.pathsep)
    # Preserve the caller's Node 24 path as PATH's first entry while shadowing any host Trivy.
    binary_path = os.pathsep.join([*parts[:1], str(destination), *parts[1:]])
    env = {"PATH": binary_path, "HOME": str(Path(directory).resolve()), "TRIVY_DISABLE_TELEMETRY": "true"}
    output = subprocess.run([binary, "version"], check=True, env=env, capture_output=True, text=True)
    if f"Version: {SCANNER_VERSION}" not in output.stdout:
        raise RuntimeError(f"unexpected Trivy binary version: {output.stdout.strip()}")
    return destination


def seed_workspace(workspace, *, rejected):
    source = workspace / SOURCE_DIR
    source.mkdir(parents=True)
    (workspace / CONFIG_NAME).write_text(
        "rules:\n"
        f"  - id: {RULE_ID}\n"
        "    category: fixture\n"
        "    title: Synthetic policy marker\n"
        "    severity: HIGH\n"
        f"    regex: {MARKER}\n"
        "    keywords:\n"
        "      - FIXTURE_TRIVY_POLICY_MARKER\n",
        encoding="utf-8",
    )
    content = f"{MARKER}\n" if rejected else "ordinary synthetic fixture content\n"
    (source / "input.txt").write_text(content, encoding="utf-8")


def checked_scan(workspace, expected_count):
    report = workspace / "trivy-report.json"
    if report.is_symlink() or not report.is_file():
        raise AssertionError("Trivy report missing or replaced")
    raw = report.read_text(encoding="utf-8")
    if MARKER in raw:
        raise AssertionError("Trivy report exposed the synthetic marker")
    document = json.loads(raw)
    if document.get("Trivy", {}).get("Version") != SCANNER_VERSION:
        raise AssertionError("Unexpected scanner version")
    findings = [
        (Path(result["Target"]).name, secret["RuleID"], secret["StartLine"])
        for result in document.get("Results") or []
        for secret in result.get("Secrets") or []
    ]
    if findings != [("input.txt", RULE_ID, 1)] * expected_count:
        raise AssertionError("Unexpected findings in synthetic report")
    if os.path.lexists(workspace / "trivy_envs.txt"):
        raise AssertionError("Nested Trivy action left its environment file behind")
    return len(findings)


def workflow_steps(scanner_dir, *, rejected):
    scan = action_step(
        1,
        "trivy",
        COMMONS.reference("actions/scan-trivy"),
        version=f"v{SCANNER_VERSION}",
        **{
            "scan-type": "fs",
            "scan-ref": expression(f"format('{{0}}/{SOURCE_DIR}', github.workspace)"),
            "scanners": "secret",
            "format": "json",
            "output": REPORT_PATH,
            "severity": "HIGH",
            "exit-code": "1",
            "timeout": "30s",
            "hide-progress": "true",
            "cache": "false",
            "skip-setup-trivy": "true",
        },
    )
    path_parts = os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin").split(os.pathsep)
    scan["environment"] = mapping(
        PATH=os.pathsep.join([*path_parts[:1], str(scanner_dir), *path_parts[1:]]),
        TRIVY_SECRET_CONFIG=expression(f"format('{{0}}/{CONFIG_NAME}', github.workspace)"),
        TRIVY_SKIP_DB_UPDATE="true",
        TRIVY_SKIP_JAVA_DB_UPDATE="true",
        TRIVY_SKIP_CHECK_UPDATE="true",
        TRIVY_DISABLE_TELEMETRY="true",
        TRIVY_OFFLINE_SCAN="true",
    )
    verify = action_step(
        2, "verify", {"type": 3}, shell="bash",
        script='set -eu\ntest "$SCAN_OUTCOME" = "$EXPECTED_OUTCOME"\n'
               'test -s "$REPORT_PATH"\ntest ! -e trivy_envs.txt\n',
    )
    verify["condition"] = "always()"
    verify["environment"] = mapping(
        REPORT_PATH=REPORT_PATH,
        SCAN_OUTCOME=expression("steps.trivy.outcome"),
        EXPECTED_OUTCOME="failure" if rejected else "success",
    )
    return [scan, verify]


def run_case(listener, archives, scanner_dir, timeout, *, rejected):
    name = "commons-trivy-secret-" + ("rejected" if rejected else "clean")
    with tempfile.TemporaryDirectory(prefix="runner-trivy-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True)
        seed_workspace(workspace, rejected=rejected)
        server.reset(workflow_steps(scanner_dir, rejected=rejected), archives=archives)
        server.action_paths.update(
            (pin.repository, pin.commit, "") for pin in (TRIVY_ACTION, *SKIPPED_ACTIONS)
        )
        output = run_fixture_job(root, server, timeout, name, github_url="https://github.com/acme/trivy-fixture")
        job = server.complete
        expected = "failed" if rejected else "succeeded"
        if not job or job.get("conclusion") != expected:
            raise AssertionError(f"{name} did not complete with {expected}")
        results = job.get("stepResults", [])
        outcomes = {step.get("name"): step.get("conclusion") for step in results}
        if outcomes.get("trivy") != expected or outcomes.get("verify") != "succeeded":
            raise AssertionError(f"{name} did not complete the scanner and verification steps as expected")
        if MARKER in output or MARKER.encode() in b"\n".join(server.result_logs) or MARKER in json.dumps(job):
            raise AssertionError("Synthetic marker exposed in logs or completion")
        if set(server.resolutions) != {(pin.repository, pin.commit) for pin in archives}:
            raise AssertionError("Unexpected action resolution set")
        count = checked_scan(workspace, int(rejected))
        return dict(case=name, passed=True, conclusion=job["conclusion"], scanner_version=SCANNER_VERSION,
                    finding_count=count, report_redacted=True, environment_removed=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--timeout", type=int, default=120, help="seconds allowed for each fixture job")
    parser.add_argument("--trivy-archive", type=Path, help="local checksum-pinned Trivy Linux 64-bit archive")
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-trivy-assets-") as temporary:
        archives = download_actions(temporary, COMMONS, TRIVY_ACTION, *SKIPPED_ACTIONS)
        scanner_dir = extract_scanner(scanner_archive(args, temporary), temporary)
        cases = [
            run_case(listener, archives, scanner_dir, args.timeout, rejected=False),
            run_case(listener, archives, scanner_dir, args.timeout, rejected=True),
        ]
    for case in cases:
        print(json.dumps(case, sort_keys=True))


if __name__ == "__main__":
    main()
