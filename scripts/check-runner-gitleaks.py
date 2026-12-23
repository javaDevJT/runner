#!/usr/bin/env python3
"""Exercise the pinned Commons Gitleaks composite on synthetic pull requests."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import textwrap

from runner_fixture import (
    COMMONS,
    FIXTURE_TOKEN,
    ResultsFixture,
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


SCANNER_VERSION = "v8.30.1"
SCANNER_FILENAME = "gitleaks_8.30.1_linux_x64.tar.gz"
RULE_ID = "synthetic-policy-marker"
MARKER = "FIXTURE_POLICY_MARKER_NOT_A_SECRET_42"
SOURCE_DIRECTORY = "fixture-source"
PROFILES = (("event-range", "report"), ("event-range", "step"), ("gitleaks-default", "step"))
REPORT_PATH = expression("format('{0}/gitleaks-raw.json', runner.temp)")
SUMMARY_PATH = expression("format('{0}/gitleaks-summary.json', runner.temp)")
SARIF_PATH = expression("format('{0}/gitleaks-report.sarif', runner.temp)")


def release_details(commons_archive: bytes) -> str:
    """Read and pin the exact x64 release selected by the Commons composite."""
    with tarfile.open(fileobj=io.BytesIO(commons_archive), mode="r:gz") as archive:
        matches = [name for name in archive.getnames() if name.endswith("actions/gitleaks/release.lock")]
        if len(matches) != 1:
            raise RuntimeError(f"expected one pinned Gitleaks release lock, found {len(matches)}")
        lock = archive.extractfile(matches[0])
        if lock is None:
            raise RuntimeError("could not read the pinned Gitleaks release lock")
        fields = lock.read().decode("utf-8").split()
    if len(fields) != 3 or fields[0] != "gitleaks/gitleaks" or fields[1] != SCANNER_VERSION:
        raise RuntimeError(f"unexpected Gitleaks release lock: {fields!r}")
    checksums = fields[2].split(":")
    if len(checksums) != 2 or any(len(value) != 64 for value in checksums):
        raise RuntimeError("Gitleaks release lock has malformed platform checksums")
    if any(set(value) - set("0123456789abcdef") for value in checksums):
        raise RuntimeError("Gitleaks release lock has a non-hexadecimal checksum")
    x64_checksum = checksums[0]
    if x64_checksum != "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb":
        raise RuntimeError("the Commons Gitleaks x64 release pin changed; review this fixture")
    return x64_checksum


def scanner_archive_path(args, temporary, checksum):
    if args.gitleaks_archive is not None:
        archive = args.gitleaks_archive.resolve()
        if not archive.is_file():
            raise RuntimeError(f"Gitleaks archive not found: {archive}")
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        if digest != checksum:
            raise RuntimeError(f"Gitleaks archive checksum mismatch: {archive}")
        return archive
    archive = Path(temporary) / SCANNER_FILENAME
    url = (
        "https://github.com/gitleaks/gitleaks/releases/download/"
        f"{SCANNER_VERSION}/{SCANNER_FILENAME}"
    )
    download_verified(archive, url, checksum)
    return archive


def make_release_feeder(directory):
    """Create a strict local curl shim that only serves the verified release."""
    directory.mkdir(parents=True, exist_ok=True)
    feeder = directory / "curl"
    feeder.write_text(
        textwrap.dedent(
            """\
            #!/usr/bin/env python3
            import hashlib
            import os
            from pathlib import Path
            import shutil
            import sys

            expected_flags = [
                "--fail", "--silent", "--show-error", "--location", "--retry", "4",
                "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "15",
                "--max-time", "90", "--max-filesize", "25165824", "--output",
            ]
            args = sys.argv[1:]
            if args[:len(expected_flags)] != expected_flags or len(args) != len(expected_flags) + 2:
                raise SystemExit("fixture release feeder rejected curl arguments")
            destination, url = args[-2:]
            if url != os.environ.get("GITLEAKS_FEEDER_URL"):
                raise SystemExit("fixture release feeder rejected URL")
            source = Path(os.environ["GITLEAKS_FEEDER_ARCHIVE"])
            checksum = os.environ["GITLEAKS_FEEDER_SHA256"]
            if hashlib.sha256(source.read_bytes()).hexdigest() != checksum:
                raise SystemExit("fixture release feeder source checksum mismatch")
            runner_temp = Path(os.environ["RUNNER_TEMP"]).resolve()
            target = Path(destination)
            if not target.is_absolute() or runner_temp not in target.resolve().parents:
                raise SystemExit("fixture release feeder refused destination outside RUNNER_TEMP")
            shutil.copyfile(source, target)
            """
        ),
        encoding="utf-8",
    )
    feeder.chmod(0o755)
    return feeder


def git(repo: Path, *args: str, capture=False) -> str:
    env = dict(PATH=os.environ["PATH"], GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        env=env,
        text=True,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.PIPE if capture else subprocess.DEVNULL,
    )
    return result.stdout.strip() if capture else ""


def seed_pull_request(workspace: Path, *, rejected: bool) -> tuple[str, str]:
    """Create a two-commit local PR history with a harmless custom rule."""
    repo = workspace / SOURCE_DIRECTORY
    repo.mkdir(parents=True)
    git(repo, "init", "--quiet", "--template=", "--object-format=sha1")
    git(repo, "config", "user.name", "Synthetic Gitleaks Fixture")
    git(repo, "config", "user.email", "gitleaks-fixture@example.invalid")
    (repo / ".gitleaks.toml").write_text(
        "[extend]\n"
        "useDefault = false\n\n"
        "[[rules]]\n"
        f'id = "{RULE_ID}"\n'
        'description = "Harmless marker used by the local workflow fixture"\n'
        "regex = '''FIXTURE_POLICY_MARKER_[A-Z0-9_]+'''\n"
        "path = '''^synthetic\\.txt$'''\n",
        encoding="utf-8",
    )
    (repo / "base.txt").write_text("synthetic base commit\n", encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "-m", "synthetic pull request base")
    base_sha = git(repo, "rev-parse", "HEAD", capture=True)
    content = (
        f"Synthetic harmless policy marker: {MARKER}\n"
        if rejected
        else "Synthetic clean pull request content.\n"
    )
    (repo / "synthetic.txt").write_text(content, encoding="utf-8")
    git(repo, "add", "synthetic.txt")
    git(repo, "commit", "--quiet", "-m", "synthetic pull request head")
    head_sha = git(repo, "rev-parse", "HEAD", capture=True)
    if len(base_sha) != 40 or len(head_sha) != 40 or base_sha == head_sha:
        raise AssertionError("synthetic PR history did not produce distinct full commit SHAs")
    return base_sha, head_sha


def pull_request_context(base_sha, head_sha):
    # contextData uses typed values; keep nested event fields available to expressions.
    event = {
        "t": 2,
        "d": [
            {
                "k": "pull_request",
                "v": {
                    "t": 2,
                    "d": [
                        {"k": "base", "v": {"t": 2, "d": [{"k": "sha", "v": base_sha}]}},
                        {"k": "head", "v": {"t": 2, "d": [{"k": "sha", "v": head_sha}]}},
                    ],
                },
            }
        ],
    }
    return {
        "github": {
            "t": 2,
            "d": [
                {"k": "repository", "v": "acme/gitleaks-fixture"},
                {"k": "sha", "v": head_sha},
                {"k": "ref", "v": "refs/pull/42/merge"},
                {"k": "event_name", "v": "pull_request"},
                {"k": "event", "v": event},
            ],
        },
        **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
    }


def collect_reports(direct, rejected):
    # The runner cleans RUNNER_TEMP at job completion. Verify the action
    # outputs first and keep only these synthetic reports in the workspace.
    paths = {"raw.json": ("steps.gitleaks.outputs.report_path", "gitleaks-raw.json")}
    if not direct:
        paths.update({
            "summary.json": ("steps.sanitize.outputs.summary_path", "gitleaks-summary.json"),
            "report.sarif": ("steps.sanitize.outputs.sarif_path", "gitleaks-report.sarif"),
        })
    gate = "gitleaks" if direct else "gate"
    env = {"GATE_OUTCOME": expression(f"steps.{gate}.outcome")}
    expected = "failure" if rejected else "success"
    script = ["set -eu", f'test "$GATE_OUTCOME" = {expected}']
    for index, (name, (output, filename)) in enumerate(paths.items()):
        key = f"REPORT_{index}"
        env[key] = expression(output)
        script.append(f'test "${key}" = "$RUNNER_TEMP/{filename}"')
        script.append(f'cp -- "${key}" "$GITHUB_WORKSPACE/{name}"')
    verify = action_step(3 if direct else 5, "verify", {"type": 3}, shell="bash", script="\n".join(script))
    verify["environment"] = mapping(**env)
    verify["condition"] = "always()"
    return verify


def verify_reports(workspace, head_sha, *, rejected, direct):
    def read(name):
        text = (workspace / name).read_text(encoding="utf-8")
        if MARKER in text:
            raise AssertionError(f"{name} exposed the synthetic marker")
        return json.loads(text)

    raw = read("raw.json")
    expected = int(rejected)
    if not isinstance(raw, list) or len(raw) != expected:
        raise AssertionError("unexpected raw finding count")
    if rejected:
        if (raw[0].get("RuleID"), raw[0].get("File"), raw[0].get("StartLine")) != (RULE_ID, "synthetic.txt", 1):
            raise AssertionError("unexpected rule or location in Gitleaks JSON")
    if direct:
        return
    summary = read("summary.json")
    results = read("report.sarif")["runs"][0]["results"]
    findings = summary["findings"]
    if (summary["scan_status"] != ("findings" if rejected else "clean")
            or summary["source_sha"] != head_sha or summary["finding_count"] != expected
            or len(findings) != expected or len(results) != expected):
        raise AssertionError("inconsistent sanitized report")
    if rejected:
        if (findings[0]["rule_id"], findings[0]["file"], findings[0]["start_line"]) != (RULE_ID, "synthetic.txt", 1):
            raise AssertionError("unexpected sanitized finding")
        path = results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        if results[0]["ruleId"] != RULE_ID or path != "synthetic.txt":
            raise AssertionError("unexpected SARIF finding")


def job_steps(base_sha, head_sha, feeder, archive, archive_url, checksum, *, profile, gate_mode, rejected):
    preflight = action_step(
        1,
        "preflight",
        {"type": 3},
        shell="bash",
        script=(
            "set -eu\n"
            "test \"$EVENT_NAME\" = pull_request\n"
            "test \"$BASE_SHA\" = \"$EXPECTED_BASE_SHA\"\n"
            "test \"$HEAD_SHA\" = \"$EXPECTED_HEAD_SHA\"\n"
            "test \"$GITHUB_SHA_VALUE\" = \"$EXPECTED_HEAD_SHA\"\n"
            "git -C \"$SOURCE_DIR\" cat-file -e \"$BASE_SHA^{commit}\"\n"
        ),
    )
    preflight["environment"] = mapping(
        BASE_SHA=expression("github.event.pull_request.base.sha"),
        HEAD_SHA=expression("github.event.pull_request.head.sha"),
        GITHUB_SHA_VALUE=expression("github.sha"),
        EVENT_NAME=expression("github.event_name"),
        EXPECTED_BASE_SHA=base_sha,
        EXPECTED_HEAD_SHA=head_sha,
        SOURCE_DIR=expression(f"format('{{0}}/{SOURCE_DIRECTORY}', github.workspace)"),
    )
    gitleaks = action_step(
        2,
        "gitleaks",
        COMMONS.reference("actions/gitleaks"),
        source_path=SOURCE_DIRECTORY,
        report_path=REPORT_PATH,
        policy_profile=profile,
        findings_gate=gate_mode,
    )
    inherited_path = os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")
    gitleaks["environment"] = mapping(
        PATH=f"{feeder.parent}:{inherited_path}",
        GITLEAKS_FEEDER_ARCHIVE=str(archive),
        GITLEAKS_FEEDER_URL=archive_url,
        GITLEAKS_FEEDER_SHA256=checksum,
    )
    if gate_mode == "step":
        return [preflight, gitleaks, collect_reports(True, rejected)]
    sanitize = action_step(
        3,
        "sanitize",
        COMMONS.reference("actions/prepare-report"),
        raw_report_path=expression("steps.gitleaks.outputs.report_path"),
        summary_path=SUMMARY_PATH,
        sarif_path=SARIF_PATH,
        source_sha=head_sha,
        scanner_outcome=expression("steps.gitleaks.outcome"),
    )
    gate = action_step(
        4,
        "gate",
        {"type": 3},
        shell="bash",
        script=r"""set -eu
if [ "$EXPECTED_FINDINGS" = true ]; then
  test "$SCAN_STATUS" = findings
  test "$FINDING_COUNT" = 1
  echo '::error::Synthetic pull request rejected: findings=1 rule=synthetic-policy-marker file=synthetic.txt line=1'
  exit 1
fi
test "$SCAN_STATUS" = clean
test "$FINDING_COUNT" = 0
""",
    )
    gate["environment"] = mapping(
        SCAN_STATUS=expression("steps.sanitize.outputs.scan_status"),
        FINDING_COUNT=expression("steps.sanitize.outputs.finding_count"),
        EXPECTED_FINDINGS="true" if rejected else "false",
    )
    return [preflight, gitleaks, sanitize, gate, collect_reports(False, rejected)]


def run_case(listener, archives, timeout, archive, archive_url, checksum, *, profile, gate_mode, rejected):
    scenario = "rejected" if rejected else "clean"
    name = f"commons-gitleaks-{profile}-{gate_mode}-{scenario}"
    direct = gate_mode == "step"
    with tempfile.TemporaryDirectory(prefix="runner-gitleaks-") as temporary, Server(ResultsFixture) as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        workspace = root / "_work/gitleaks-fixture/gitleaks-fixture"
        workspace.mkdir(parents=True, exist_ok=True)
        base_sha, head_sha = seed_pull_request(workspace, rejected=rejected)
        feeder = make_release_feeder(Path(temporary) / "local-bin")
        steps = job_steps(base_sha, head_sha, feeder, archive, archive_url, checksum,
                          profile=profile, gate_mode=gate_mode, rejected=rejected)
        server.reset(
            steps, archives=archives, contextData=pull_request_context(base_sha, head_sha),
            variables={"system.github.results_endpoint": {"value": f"{server.origin}/"}},
            resources={"endpoints": [{
                "name": "SystemVssConnection", "url": f"{server.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
            }]},
        )
        run_fixture_job(root, server, timeout, name, github_url="https://github.com/acme/gitleaks-fixture")
        result = server.complete
        expected = "failed" if rejected else "succeeded"
        if not result or result.get("conclusion") != expected:
            raise AssertionError(f"{name} expected {expected}")
        gate = "gitleaks" if direct else "gate"
        step_results = {item["name"]: item for item in result["stepResults"]}
        for step in steps:
            target = expected if step["name"] == gate else "succeeded"
            if step_results.get(step["name"], {}).get("conclusion") != target:
                raise AssertionError(f"{name} expected {step['name']} to be {target}")
        logs = b"\n".join(server.result_logs).decode("utf-8", "replace")
        messages = [annotation.get("message", "") for annotation in step_results[gate].get("annotations", [])]
        if not logs:
            raise AssertionError(f"{name} missing uploaded logs")
        if MARKER in logs or any(MARKER in message for message in messages):
            raise AssertionError(f"{name} exposed a synthetic marker")
        prefix = "Gitleaks finding" if direct else "Synthetic pull request rejected: findings=1"
        rejection = f"{prefix} rule={RULE_ID} file=synthetic.txt line=1"
        if rejected and rejection not in logs and not any(rejection in message for message in messages):
            raise AssertionError(f"{name} missing the specific rejection diagnostic")
        verify_reports(workspace, head_sha, rejected=rejected, direct=direct)
        return {
            "case": name,
            "conclusion": expected,
            "passed": True,
            "policy_profile": profile,
            "findings_gate": gate_mode,
            "finding_count": int(rejected),
            "report_redacted": True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--timeout", type=int, default=120, help="seconds allowed for each fixture job (default: 120)")
    parser.add_argument("--gitleaks-archive", type=Path, help="local checksum-pinned Linux x64 release archive")
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    with tempfile.TemporaryDirectory(prefix="runner-gitleaks-source-") as temporary:
        archives = download_actions(temporary, COMMONS)
        checksum = release_details(archives[COMMONS])
        archive = scanner_archive_path(args, temporary, checksum)
        archive_url = (
            "https://github.com/gitleaks/gitleaks/releases/download/"
            f"{SCANNER_VERSION}/{SCANNER_FILENAME}"
        )
        cases = [
            run_case(listener, archives, args.timeout, archive, archive_url, checksum,
                     profile=profile, gate_mode=gate_mode, rejected=rejected)
            for profile, gate_mode in PROFILES
            for rejected in (False, True)
        ]
    for case in cases:
        print(json.dumps({"commons_commit": COMMONS.commit, "scanner_version": SCANNER_VERSION, **case}, sort_keys=True))


if __name__ == "__main__":
    main()
