#!/usr/bin/env python3
"""Exercise the pinned Commons container-security scan with local synthetic tools."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from typing import NamedTuple
import zipfile

from runner_artifact_fixture import ARTIFACT_TOKEN, UPLOAD, ArtifactServer
from runner_fixture import (
    COMMONS,
    Server,
    action_step,
    checked_candidate,
    download_actions,
    expression,
    link_or_copy,
    mapping,
    run_fixture_job,
)


class ActionRef(NamedTuple):
    repository: str
    commit: str


SYFT_0244 = ActionRef("anchore/sbom-action", "dfcb83b97731532d72be422cbc51ee64adb6fd56")
SYFT_0243 = ActionRef("anchore/sbom-action", "66cbf4bc1f1c0d2edc94016e65bc221b6bb0ad6c")
GRYPE_0743 = ActionRef("anchore/scan-action", "11983a512817154c80a9db660c1a184be7513ed6")
GRYPE_0742 = ActionRef("anchore/scan-action", "27805bf3b4e84b4a5c980df22ed233c00390a439")
UPLOAD_7001 = ActionRef("actions/upload-artifact", "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a")
MOCK_ACTIONS = (
    (SYFT_0244, "download-syft", "syft", "0.24.4", True),
    (SYFT_0243, "download-syft", "syft", "0.24.3", False),
    (GRYPE_0743, "download-grype", "grype", "7.4.3", True),
    (GRYPE_0742, "download-grype", "grype", "7.4.2", False),
    (UPLOAD, "", "upload", "7.0.2", False),
    (UPLOAD_7001, "", "upload", "7.0.1", False),
)
CALLER_PROFILE = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2-caller-retention"
QUALIFICATION_0742 = "anchore-syft-0.24.4-grype-7.4.2-upload-7.0.2-qualification"
QUALIFICATION_0743 = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2-qualification"
PARTIAL_0742 = "anchore-syft-0.24.4-grype-7.4.2-upload-7.0.2-partial-minimized"
PARTIAL_0743 = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2-partial-minimized"
FULL_0743 = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2-full-3-day"
STANDARD_PROFILE = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2"
RETAINED_PROFILES = (QUALIFICATION_0742, QUALIFICATION_0743, PARTIAL_0742, PARTIAL_0743, FULL_0743)
REPORT_DIRECTORY = expression("format('{0}/container-security-report', github.workspace)")
CALLER_MINIMIZED_REPORT_NAME = "security-high-critical.json"
PROFILE_MINIMIZED_REPORT_NAME = "security-high-critical-scan-fixture.min.json"
REVISION = "0123456789abcdef0123456789abcdef01234567"
REPOSITORY = "acme/demo"
HIGH_ID = "SYNTHETIC-HIGH-001"
ACTION_SOURCE_NAMES = ("action.yml", "container-security.sh", "minimize-security-reports.py")


def commons_sources(archive_bytes):
    root = "actions/container-security/"
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
        paths = [name for name in archive.getnames() if name.endswith(root + "action.yml")]
        if len(paths) != 1:
            raise RuntimeError("expected one pinned container-security action.yml")
        prefix = paths[0][: -len("action.yml")]
        sources = {}
        for name in ACTION_SOURCE_NAMES:
            member = archive.extractfile(prefix + name)
            if member is None:
                raise RuntimeError(f"could not read pinned container-security/{name}")
            sources[name] = member.read()
    action_yaml = sources["action.yml"].decode("utf-8")
    for pin, path, _, _, _ in MOCK_ACTIONS:
        reference = f"{pin.repository}/{path}@{pin.commit}" if path else f"{pin.repository}@{pin.commit}"
        if reference not in action_yaml:
            raise RuntimeError(f"pinned Commons action is missing upstream reference {reference}")
    for profile in (CALLER_PROFILE, *RETAINED_PROFILES):
        if profile not in action_yaml:
            raise RuntimeError(f"pinned Commons action is missing observed profile {profile}")
    action_lines = action_yaml.splitlines()
    retention_steps = (
        ("Retain complete SBOM and vulnerability reports for three days", "retention-days: 3"),
        ("Retain minimized qualification findings with upload-artifact v7.0.2", "retention-days: 1"),
        ("Retain minimized findings for the caller's scan purpose", "retention-days: 1"),
    )
    for name, retention_line in retention_steps:
        start = next((index for index, line in enumerate(action_lines) if name in line), None)
        if start is None:
            raise RuntimeError(f"pinned Commons action is missing retention step {name!r}")
        end = next((index for index in range(start + 1, len(action_lines))
                    if action_lines[index].startswith("    - ")), len(action_lines))
        block = "\n".join(action_lines[start:end])
        if retention_line not in block or "actions/upload-artifact@" not in block:
            raise RuntimeError(f"pinned Commons action changed retention contract for {name!r}")
    shell = sources["container-security.sh"].decode("utf-8")
    for required in ('--fail-on high', 'gate.txt', 'minimize_standard', '*-caller-retention'):
        if required not in shell:
            raise RuntimeError(f"pinned Commons shell does not contain expected scan policy {required!r}")
    return sources


def tool_source(kind, version, selected):
    if not selected:
        return (
            "#!/usr/bin/env python3\n"
            "raise SystemExit('SYNTHETIC unselected downloader tool was invoked')\n"
        )
    if kind == "syft":
        return r'''#!/usr/bin/env python3
import json
import os
import sys
args = sys.argv[1:]
if len(args) < 2 or args[0] != "scan" or not args[1].startswith("synthetic://image/"):
    raise SystemExit("SYNTHETIC Syft fixture rejected non-local input")
if os.environ.get("SYFT_CHECK_FOR_APP_UPDATE") != "false":
    raise SystemExit("SYNTHETIC Syft fixture expected updates disabled")
try:
    if args[args.index("--platform") + 1] != "linux/amd64":
        raise SystemExit("SYNTHETIC Syft fixture expected the linux/amd64 platform")
    config = args[args.index("--config") + 1]
    output = args[args.index("--output") + 1]
except (ValueError, IndexError):
    raise SystemExit("SYNTHETIC Syft fixture received incomplete scan arguments")
if open(config, encoding="utf-8").read().strip() != "{}":
    raise SystemExit("SYNTHETIC Syft fixture expected the fixed empty config")
if not output.startswith("syft-json="):
    raise SystemExit("SYNTHETIC Syft fixture expected syft-json output")
image = args[1]
document = {
    "artifacts": [{"name": "synthetic-package", "version": "1.0.0"}],
    "source": {"type": "image", "target": image},
    "descriptor": {"name": "syft", "version": "v1.58.0"},
    "syntheticFixture": {"case": "high" if image.endswith("/high") else "clean"},
}
with open(output.split("=", 1)[1], "w", encoding="utf-8") as handle:
    json.dump(document, handle, sort_keys=True)
'''
    return r'''#!/usr/bin/env python3
import json
import os
import sys
args = sys.argv[1:]
if not args or not args[0].startswith("sbom:"):
    raise SystemExit("SYNTHETIC Grype fixture expected a local SBOM")
if os.environ.get("GRYPE_CHECK_FOR_APP_UPDATE") != "false":
    raise SystemExit("SYNTHETIC Grype fixture expected updates disabled")
if os.environ.get("GRYPE_DB_AUTO_UPDATE") != "true" or os.environ.get("GRYPE_DB_VALIDATE_AGE") != "true":
    raise SystemExit("SYNTHETIC Grype fixture expected the fixed database policy")
try:
    if args[args.index("--fail-on") + 1] != "high":
        raise SystemExit("SYNTHETIC Grype fixture expected the High gate")
    if args[args.index("--output") + 1] != "json":
        raise SystemExit("SYNTHETIC Grype fixture expected JSON output")
    report_path = args[args.index("--file") + 1]
except (ValueError, IndexError):
    raise SystemExit("SYNTHETIC Grype fixture received incomplete scan arguments")
with open(args[0][5:], encoding="utf-8") as handle:
    sbom = json.load(handle)
high = sbom.get("syntheticFixture", {}).get("case") == "high"
matches = []
if high:
    matches.append({
        "vulnerability": {"id": "SYNTHETIC-HIGH-001", "severity": "High", "fix": {"versions": ["2.0.0"]}},
        "artifact": {"name": "synthetic-package", "version": "1.0.0",
                     "locations": [{"path": "synthetic/package.json"}]},
        "syntheticMatchNoise": "ignored synthetic detail " * 80,
    })
document = {
    "matches": matches,
    "source": {"type": "image", "target": sbom.get("source", {}).get("target")},
    "descriptor": {"name": "grype", "version": "0.124.0"},
    "syntheticReportNoise": "ignored synthetic report detail " * 80,
}
with open(report_path, "w", encoding="utf-8") as handle:
    json.dump(document, handle, sort_keys=True)
raise SystemExit(1 if high else 0)
'''


def make_mock_archive(pin, path, kind, version, selected):
    root = f"synthetic-{pin.commit}"
    if kind == "upload":
        lines = [
            f'name: "SYNTHETIC artifact upload stub {version}"',
            'description: "SYNTHETIC local-only boundary stub; it must stay skipped for caller retention"',
            "runs:",
            "  using: composite",
            "  steps:",
            "    - shell: bash",
            "      run: |",
            "        printf 'SYNTHETIC upload stub unexpectedly executed\\n' > \"$RUNNER_TEMP/synthetic-upload-" + pin.commit + ".ran\"",
            "        exit 97",
        ]
        files = {"action.yml": ("\n".join(lines) + "\n").encode("utf-8")}
    else:
        lines = [
            f'name: "SYNTHETIC {kind} downloader stub {version}"',
            'description: "SYNTHETIC local fixture; no network or upstream scanner is used"',
            "outputs:",
            "  cmd:",
            "    description: Synthetic local executable path",
            "    value: ${{ steps.install.outputs.cmd }}",
            "runs:",
            "  using: composite",
            "  steps:",
            "    - id: install",
            "      shell: bash",
            '      run: python3 "$GITHUB_ACTION_PATH/install.py"',
        ]
        action_yaml = "\n".join(lines) + "\n"
        program = tool_source(kind, version, selected)
        tool_name = f"synthetic-{kind}-{version}-{pin.commit[:8]}"
        installer = (
            "from pathlib import Path\n"
            "import os\n"
            f"tool_name = {tool_name!r}\n"
            f"tool_source = {program!r}\n"
            "tool = Path(os.environ['RUNNER_TEMP']) / tool_name\n"
            "tool.write_text(tool_source, encoding='utf-8')\n"
            "tool.chmod(0o755)\n"
            "with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:\n"
            "    output.write(f'cmd={tool}\\n')\n"
            "print('SYNTHETIC downloader fixture installed a local tool')\n"
        )
        files = {"action.yml": action_yaml.encode("utf-8"), "install.py": installer.encode("utf-8")}
    compressed = io.BytesIO()
    archive_prefix = root + (f"/{path}" if path else "")
    with gzip.GzipFile(fileobj=compressed, mode="wb", mtime=0) as gzip_stream:
        with tarfile.open(fileobj=gzip_stream, mode="w") as tar:
            for name, data in sorted(files.items()):
                member = tarfile.TarInfo(f"{archive_prefix}/{name}")
                member.size = len(data)
                member.mode = 0o644
                member.uid = member.gid = member.mtime = 0
                member.uname = member.gname = ""
                tar.addfile(member, io.BytesIO(data))
    return compressed.getvalue()


def mock_archives(profile):
    selected_syft = SYFT_0244 if profile.startswith("anchore-syft-0.24.4-") else SYFT_0243
    selected_grype = GRYPE_0743 if "-grype-7.4.3-" in profile else GRYPE_0742
    result = {}
    digests = set()
    for pin, path, kind, version, _ in MOCK_ACTIONS:
        if pin == UPLOAD:
            continue
        selected = pin in {selected_syft, selected_grype}
        data = make_mock_archive(pin, path, kind, version, selected)
        digest = hashlib.sha256(data).hexdigest()
        if digest in digests:
            raise AssertionError("synthetic action archive fixture is not unique per pin")
        digests.add(digest)
        result[pin] = data
    if len(result) != len(MOCK_ACTIONS) - 1:
        raise AssertionError("synthetic action fixture set does not cover every upstream pin")
    return result


def stage_sources(workspace, sources):
    destination = workspace / "pinned-container-security"
    destination.mkdir(parents=True)
    for name, data in sources.items():
        (destination / name).write_bytes(data)
    return destination


def workflow_steps(*, profile, rejected):
    image = "synthetic://image/high" if rejected else "synthetic://image/clean"
    scan = action_step(
        1,
        "container security scan",
        COMMONS.reference("actions/container-security"),
        **{
            "phase": "scan",
            "profile": profile,
            "image": image,
            "platforms": "linux/amd64",
            "report-directory": REPORT_DIRECTORY,
            "artifact-name": "scan-fixture",
            "revision": REVISION,
        },
    )
    steps = [scan]
    if profile.endswith("-qualification"):
        scan["environment"] = mapping(
            QUAL_LOG_PATH=expression("format('{0}/qualification-marker.log', github.workspace)"),
            QUAL_PHASE="scan",
            QUAL_TRIAL_ID="synthetic-fixture",
            QUAL_SLOT="local",
            GITHUB_RUN_ID="4242",
        )
    if profile == CALLER_PROFILE:
        caller_minimize = action_step(
            2,
            "caller minimizes retained report",
            {"type": 3},
            shell="bash",
            script=(
                'set -eu\n'
                'bash "$SECURITY_ACTION_PATH/container-security.sh" minimize\n'
                'cp "$RUNNER_TEMP/security-high-critical.json" "$GITHUB_WORKSPACE/security-high-critical.json"\n'
                + "".join(
                    f'test ! -e "$RUNNER_TEMP/synthetic-upload-{pin.commit}.ran"\n'
                    for pin in (UPLOAD, UPLOAD_7001)
                )
            ),
        )
        caller_minimize["condition"] = "always()"
        caller_minimize["environment"] = mapping(
            SECURITY_PROFILE=STANDARD_PROFILE,
            SECURITY_REPORT_DIRECTORY=REPORT_DIRECTORY,
            SECURITY_PLATFORMS="linux/amd64",
            SECURITY_IMAGE=image,
            SECURITY_REPORT_REVISION=REVISION,
            SECURITY_ARTIFACT_NAME="scan-fixture",
            SECURITY_ACTION_PATH=expression(
                "format('{0}/pinned-container-security', github.workspace)"
            ),
            GITHUB_REPOSITORY=REPOSITORY,
        )
        steps.append(caller_minimize)
    return steps


def checked_reports(workspace, *, rejected):
    report_dir = workspace / "container-security-report"
    expected_files = {
        "scanned-image.txt",
        "scanned-platforms.txt",
        "gate.txt",
        "syft-config.yaml",
        "grype-config.yaml",
        "linux-amd64.syft.json",
        "linux-amd64.grype.json",
    }
    actual_files = {path.name for path in report_dir.iterdir()} if report_dir.is_dir() else set()
    if actual_files != expected_files:
        raise AssertionError(
            "scan report directory does not contain the expected synthetic outputs; "
            f"missing={sorted(expected_files - actual_files)}, unexpected={sorted(actual_files - expected_files)}"
        )
    gate = (report_dir / "gate.txt").read_text(encoding="utf-8").strip()
    expected_gate = "linux/amd64 FAIL exit=1" if rejected else "linux/amd64 PASS"
    if gate != expected_gate:
        raise AssertionError(f"unexpected synthetic gate result: {gate!r}")
    scanned_image = (report_dir / "scanned-image.txt").read_text(encoding="utf-8").strip()
    expected_image = "synthetic://image/high" if rejected else "synthetic://image/clean"
    if scanned_image != expected_image:
        raise AssertionError("synthetic scan recorded a different image")
    if (report_dir / "scanned-platforms.txt").read_text(encoding="utf-8").strip() != "linux/amd64":
        raise AssertionError("synthetic scan recorded a different platform")
    raw_report = (report_dir / "linux-amd64.grype.json").read_text(encoding="utf-8")
    raw_doc = json.loads(raw_report)
    matches = raw_doc.get("matches", [])
    if len(matches) != int(rejected):
        raise AssertionError("synthetic Grype report has an unexpected match count")
    if rejected and matches[0].get("vulnerability", {}).get("id") != HIGH_ID:
        raise AssertionError("synthetic Grype report is missing the intentional High fixture")
    return {"gate": gate, "raw_matches": len(matches), "raw_report": raw_report}


def checked_minimized_report(minimized_bytes, raw_report, *, rejected):
    minimized_raw = minimized_bytes.decode("utf-8")
    minimized = json.loads(minimized_raw)
    findings = minimized.get("findings")
    expected_count = int(rejected)
    if not isinstance(findings, list) or len(findings) != expected_count:
        raise AssertionError("minimized report has an unexpected High/Critical finding count")
    if minimized.get("schemaVersion") != 1:
        raise AssertionError("minimized report has an unexpected schema version")
    if minimized.get("repository") != REPOSITORY or minimized.get("revision") != REVISION:
        raise AssertionError(
            "minimized report has unexpected caller metadata; "
            f"repository={minimized.get('repository')!r}, revision={minimized.get('revision')!r}"
        )
    expected_report_summary = [{
        "name": "linux-amd64.grype.json",
        "tool": "grype",
        "highCriticalCount": expected_count,
    }]
    if minimized.get("reports") != expected_report_summary:
        raise AssertionError("minimized report has an unexpected source report summary")
    if rejected:
        finding = findings[0]
        required = {
            "tool": "grype",
            "report": "linux-amd64.grype.json",
            "severity": "HIGH",
            "id": HIGH_ID,
            "package": "synthetic-package",
            "installedVersion": "1.0.0",
            "fixedVersions": ["2.0.0"],
            "locations": [{"path": "synthetic/package.json"}],
        }
        if any(finding.get(key) != value for key, value in required.items()):
            raise AssertionError("minimized report lost or changed the synthetic High finding")
    if "syntheticReportNoise" in minimized_raw or "syntheticMatchNoise" in minimized_raw:
        raise AssertionError("minimized report retained synthetic raw-report noise")
    if len(minimized_bytes) >= len(raw_report.encode("utf-8")):
        raise AssertionError("minimization did not reduce the synthetic Grype report")
    return {
        "minimized_findings": len(findings),
        "raw_grype_bytes": len(raw_report.encode("utf-8")),
        "minimized_bytes": len(minimized_bytes),
        "synthetic_noise_removed": all(
            marker not in minimized_raw for marker in ("syntheticReportNoise", "syntheticMatchNoise")
        ),
    }


def profile_contract(profile):
    if profile.endswith(("-qualification", "-partial-minimized")):
        return {
            "kind": "minimized",
            "artifact_name": "security-high-critical-scan-fixture",
            "artifact_file": PROFILE_MINIMIZED_REPORT_NAME,
            "retention_days": 1,
        }
    if profile == FULL_0743:
        return {"kind": "full", "artifact_name": "scan-fixture", "retention_days": 3}
    if profile == CALLER_PROFILE:
        return None
    raise AssertionError("unrecognized Commons profile in fixture")


def check_qualification_marker(workspace, *, rejected):
    marker_path = workspace / "qualification-marker.log"
    if not marker_path.is_file():
        raise AssertionError("qualification profile did not emit its gate marker")
    marker = marker_path.read_text(encoding="utf-8").strip()
    status = "FAIL" if rejected else "PASS"
    required = (
        f"QUAL_SECURITY_GATE_{status}",
        "phase=scan",
        "run=4242",
        "trial=synthetic-fixture",
        "slot=local",
        f"source_sha={REVISION}",
    )
    if any(value not in marker for value in required):
        raise AssertionError("qualification marker did not preserve the expected gate context")
    return status


def checked_artifact(server, profile, raw_report, *, rejected):
    contract = profile_contract(profile)
    if contract is None:
        if hasattr(server, "artifact_calls"):
            raise AssertionError("caller-retention fixture unexpectedly used the artifact service")
        return {"artifact_uploaded": False, "configured_retention_days": None}
    if server.uploaded is None or server.artifact is None:
        raise AssertionError("pinned upload-artifact action did not create a local artifact")
    if server.artifact.get("name") != contract["artifact_name"]:
        raise AssertionError("uploaded artifact name did not match the pinned Commons profile")
    if server.artifact.get("size") != len(server.uploaded):
        raise AssertionError("artifact service finalize size did not match uploaded bytes")
    digest = hashlib.sha256(server.uploaded).hexdigest()
    if server.artifact.get("digest") != f"sha256:{digest}":
        raise AssertionError("artifact service finalize digest did not match uploaded bytes")
    calls = server.artifact_calls
    if calls != ["CreateArtifact", "FinalizeArtifact"]:
        raise AssertionError("pinned upload-artifact action used an unexpected loopback RPC sequence")
    retention_fields = server.artifact.get("retention", {})
    retention_values = []
    for key, value in retention_fields.items():
        try:
            retention_values.append((key, int(value)))
        except (TypeError, ValueError):
            continue
    for key, value in retention_values:
        if value != contract["retention_days"]:
            raise AssertionError(f"upload action submitted an unexpected {key} value")
    try:
        with zipfile.ZipFile(io.BytesIO(server.uploaded)) as archive:
            names = [name for name in archive.namelist() if not name.endswith("/")]
            basenames = [Path(name).name for name in names]
            if contract["kind"] == "minimized":
                if basenames != [contract["artifact_file"]]:
                    raise AssertionError("minimized profile artifact did not contain exactly its reduced report")
                minimized = archive.read(names[0])
                minimized_metrics = checked_minimized_report(minimized, raw_report, rejected=rejected)
            else:
                raw_names = {
                    "scanned-image.txt",
                    "scanned-platforms.txt",
                    "gate.txt",
                    "syft-config.yaml",
                    "grype-config.yaml",
                    "linux-amd64.syft.json",
                    "linux-amd64.grype.json",
                }
                if set(basenames) != raw_names:
                    raise AssertionError("full-retention artifact did not contain the complete raw report directory")
                raw_member = names[basenames.index("linux-amd64.grype.json")]
                retained_raw = archive.read(raw_member).decode("utf-8")
                if retained_raw != raw_report:
                    raise AssertionError("full-retention artifact changed the raw synthetic Grype report")
                if "syntheticReportNoise" not in retained_raw:
                    raise AssertionError("full-retention artifact unexpectedly minimized the raw Grype report")
                minimized_metrics = {}
    except zipfile.BadZipFile:
        raise AssertionError("pinned upload-artifact action produced an invalid local archive") from None
    return {
        "artifact_uploaded": True,
        "artifact_name": contract["artifact_name"],
        "configured_retention_days": contract["retention_days"],
        "artifact_size": len(server.uploaded),
        "artifact_sha256": digest,
        "artifact_file_count": len(names),
        "artifact_kind": contract["kind"],
        **minimized_metrics,
    }


def run_case(listener, commons_bytes, upload_bytes, sources, timeout, *, profile, rejected):
    scenario = "high-finding" if rejected else "clean"
    label = f"commons-container-security-{profile}-{scenario}"
    with tempfile.TemporaryDirectory(prefix="runner-security-scan-") as temporary:
        artifact_contract = profile_contract(profile)
        if artifact_contract is None:
            server = Server()
        else:
            server = ArtifactServer()
        with server:
            root = Path(temporary) / "runner"
            shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
            workspace = root / "_work/demo/demo"
            workspace.mkdir(parents=True)
            stage_sources(workspace, sources)
            steps = workflow_steps(profile=profile, rejected=rejected)
            archives = {COMMONS: commons_bytes}
            archives.update(mock_archives(profile))
            archives[UPLOAD] = upload_bytes
            server.reset(steps, archives=archives, **(
                {"expected_artifact_name": artifact_contract["artifact_name"]} if artifact_contract else {}
            ), **(
                {
                    "resources": {"endpoints": [{
                        "name": "SystemVssConnection",
                        "url": f"{server.origin}/run/",
                        "authorization": {
                            "scheme": "OAuth",
                            "parameters": {"AccessToken": ARTIFACT_TOKEN},
                        },
                        "data": {"ResultsServiceUrl": f"{server.origin}/"},
                    }]}
                } if artifact_contract else {}
            ))
            server.action_paths.update(
                (pin.repository, pin.commit, path)
                for pin, path, _, _, _ in MOCK_ACTIONS
            )
            expected_conclusion = "failed" if rejected else "succeeded"
            try:
                run_fixture_job(
                    root,
                    server,
                    timeout,
                    label,
                    github_url="https://github.com/acme/demo",
                )
            except Exception as error:
                steps_seen = [
                    (step.get("name"), step.get("conclusion"))
                    for step in (server.complete or {}).get("stepResults", [])
                ]
                raise RuntimeError(
                    f"{label} fixture runner failed ({type(error).__name__}); completed={bool(server.complete)}; "
                    f"step statuses={steps_seen}"
                ) from None
            if not server.complete or server.complete.get("conclusion") != expected_conclusion:
                detail = [
                    (step.get("name"), step.get("conclusion"))
                    for step in (server.complete or {}).get("stepResults", [])
                ]
                raise AssertionError(
                    f"{label} expected {expected_conclusion}; actual={(server.complete or {}).get('conclusion')!r}; "
                    f"step statuses={detail}"
                )
            results = {step.get("name"): step for step in server.complete.get("stepResults", [])}
            expected_steps = {"container security scan": expected_conclusion}
            if profile == CALLER_PROFILE:
                expected_steps["caller minimizes retained report"] = "succeeded"
            for name, conclusion in expected_steps.items():
                if results.get(name, {}).get("conclusion") != conclusion:
                    raise AssertionError(f"{label} expected {name!r} to conclude {conclusion}")
            expected_references = {(action.repository, action.commit) for action in archives}
            if set(server.resolutions) != expected_references:
                raise AssertionError(f"{label} resolved an unexpected action set")
            for action in archives:
                if server.calls.count(("GET", f"/archives/{action.commit}.tar.gz")) != 1:
                    raise AssertionError(f"{label} did not fetch one local archive for {action.repository}")
            reports = checked_reports(workspace, rejected=rejected)
            if profile.endswith("-qualification"):
                reports["qualification_marker"] = check_qualification_marker(workspace, rejected=rejected)
            if profile == CALLER_PROFILE:
                minimized_path = workspace / CALLER_MINIMIZED_REPORT_NAME
                if not minimized_path.is_file():
                    raise AssertionError("caller-retention profile did not leave minimization to its caller")
                minimized_metrics = checked_minimized_report(
                    minimized_path.read_bytes(), reports["raw_report"], rejected=rejected
                )
                reports.update(minimized_metrics)
            artifact_metrics = checked_artifact(server, profile, reports["raw_report"], rejected=rejected)
            reports.update(artifact_metrics)
            report_length = len(reports.pop("raw_report").encode("utf-8"))
            return {
                "case": label,
                "passed": True,
                "conclusion": expected_conclusion,
                "scan_step_conclusion": expected_conclusion,
                "profile": profile,
                "commons_commit": COMMONS.commit,
                "selected_syft_commit": SYFT_0244.commit,
                "selected_grype_commit": GRYPE_0742.commit if "-grype-7.4.2-" in profile else GRYPE_0743.commit,
                "upload_action_commit": UPLOAD.commit,
                "raw_grype_bytes": report_length,
                **reports,
            }
def checked_commons_archive(args, directory):
    if args.commons_archive is None:
        downloaded = download_actions(directory, COMMONS)
        return downloaded[COMMONS]
    path = args.commons_archive.resolve()
    if not path.is_file():
        raise RuntimeError(f"Commons archive not found: {path}")
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != COMMONS.checksum:
        raise RuntimeError(f"Commons archive checksum mismatch: {path}")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--timeout", type=int, default=120, help="seconds allowed for each fixture job")
    parser.add_argument("--commons-archive", type=Path, help="local checksum-pinned public Commons archive")
    parser.add_argument("--profile", choices=(CALLER_PROFILE, *RETAINED_PROFILES), help="run one profile only")
    parser.add_argument("--scenario", choices=("clean", "high"), help="run one synthetic gate case only")
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-security-scan-assets-") as temporary:
        commons_bytes = checked_commons_archive(args, temporary)
        sources = commons_sources(commons_bytes)
        upload_archive = download_actions(temporary, UPLOAD)[UPLOAD]
        cases = []
        profiles = (args.profile,) if args.profile else (CALLER_PROFILE, *RETAINED_PROFILES)
        scenarios = (args.scenario,) if args.scenario else ("clean", "high")
        for profile in profiles:
            for scenario in scenarios:
                rejected = scenario == "high"
                cases.append(run_case(
                    listener,
                    commons_bytes,
                    upload_archive,
                    sources,
                    args.timeout,
                    profile=profile,
                    rejected=rejected,
                ))
    for case in cases:
        print(json.dumps({"upload_action_sha256": UPLOAD.checksum, **case}, sort_keys=True))


if __name__ == "__main__":
    main()
