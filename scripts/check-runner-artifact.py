#!/usr/bin/env python3
"""Run pinned upload/download artifact actions against an offline Rattle workflow."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile

from runner_artifact_fixture import ARTIFACT_ID, ARTIFACT_NAME, ARTIFACT_TOKEN, UPLOAD, ArtifactServer
from runner_fixture import PinnedAction, checked_candidate, download_actions, expression, link_or_copy, mapping, run_fixture_job

DOWNLOAD = PinnedAction(
    "actions/download-artifact", "9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "0469682bf9b16a2ec8fe730420bef575b829dd5c6ab89e37748a361bcad45358", "8.0.2",
)
PAYLOAD = b"runner artifact fixture\nbytes uploaded and downloaded locally\n"


def output_value(server, name):
    return server.complete.get("outputs", {}).get(name, {}).get("value")


def run_listener(listener, archives, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-artifact-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)
        payload_path = workspace / "artifact-fixture.txt"
        payload_path.write_bytes(PAYLOAD)
        os.utime(payload_path, (1_600_000_000, 1_600_000_000))

        upload = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000001", "contextName": "upload", "displayName": "Upload fixture artifact",
            "condition": "success()", "reference": UPLOAD.reference(),
            "inputs": mapping(name=ARTIFACT_NAME, path="artifact-fixture.txt", **{"compression-level": "0"}),
        }
        download = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000002", "contextName": "download", "displayName": "Download fixture artifact",
            "condition": "success()", "reference": DOWNLOAD.reference(),
            "inputs": mapping(**{"artifact-ids": expression("steps.upload.outputs.artifact-id"), "path": "artifact-out",
                                  "merge-multiple": "true"}),
        }
        verify = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000003", "contextName": "verify", "displayName": "Verify artifact bytes and outputs",
            "condition": "success()", "reference": {"type": 3},
            "inputs": mapping(script='printf "verified\\n" > artifact-report.txt\n', shell="bash"),
        }
        server.reset([upload, download, verify], archives=archives, resources={"endpoints": [{
            "name": "SystemVssConnection", "url": f"{server.origin}/run/",
            "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": ARTIFACT_TOKEN}},
            "data": {"ResultsServiceUrl": f"{server.origin}/"},
        }]}, jobOutputs=mapping(
            **{"artifact-id": expression("steps.upload.outputs.artifact-id"),
               "artifact-digest": expression("steps.upload.outputs.artifact-digest"),
               "download-path": expression("steps.download.outputs.download-path")}
        ))
        try:
            run_fixture_job(root, server, timeout, f"{listener}/artifact", github_url="https://github.com/acme/demo")
        except Exception as error:
            step_statuses = [
                (step.get("name"), step.get("conclusion"))
                for step in (server.complete or {}).get("stepResults", [])
            ]
            raise RuntimeError(
                f"{listener}: artifact runner failed ({type(error).__name__}); "
                f"completed={bool(server.complete)}; step statuses={step_statuses}"
            ) from None
        if server.complete.get("conclusion") != "succeeded":
            step_statuses = [
                (step.get("name"), step.get("conclusion"))
                for step in server.complete.get("stepResults", [])
            ]
            raise RuntimeError(f"{listener}: job concluded {server.complete.get('conclusion')}; steps={step_statuses}")
        if server.uploaded is None or server.artifact is None:
            raise RuntimeError(f"{listener}: actions did not transfer an artifact; calls {server.artifact_calls}")
        report_path = workspace / "artifact-report.txt"
        if not report_path.is_file():
            raise RuntimeError(f"{listener}: follow-up step did not write its report")
        trace = report_path.read_text()
        downloaded_files = list((workspace / "artifact-out").rglob("artifact-fixture.txt"))
        if len(downloaded_files) != 1 or downloaded_files[0].read_bytes() != PAYLOAD:
            workspace_files = sorted(str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file())
            artifact_files = sorted(
                str(path.relative_to(workspace)) for path in (workspace / "artifact-out").rglob("*") if path.is_file()
            )
            raise AssertionError(f"{listener}: expected one matching download; "
                                 f"workspace files={workspace_files}; artifact files={artifact_files}")
        digest = hashlib.sha256(server.uploaded).hexdigest()
        expected_trace = "verified\n"
        outputs = {key: output_value(server, key) for key in ("artifact-id", "artifact-digest", "download-path")}
        if trace != expected_trace or outputs["artifact-id"] != str(ARTIFACT_ID) or outputs["artifact-digest"] != digest:
            raise AssertionError(f"{listener}: artifact workflow outputs did not match the synthetic round-trip contract")
        if outputs["download-path"] is None or not str(outputs["download-path"]).endswith("/artifact-out"):
            raise AssertionError(f"{listener}: unexpected download-path output {outputs['download-path']!r}")
        if (server.artifact_calls[:2] != ["CreateArtifact", "FinalizeArtifact"]
                or server.artifact_calls[-1:] != ["GetSignedArtifactURL"]
                or not server.artifact_calls[2:-1]
                or any(call != "ListArtifacts" for call in server.artifact_calls[2:-1])):
            raise AssertionError(f"{listener}: unexpected artifact RPC order {server.artifact_calls!r}")
        return {"artifact_bytes": server.uploaded, "artifact_sha256": digest, "artifact_size": len(server.uploaded),
                "artifact_calls": server.artifact_calls, "outputs": {"artifact-id": outputs["artifact-id"],
                              "artifact-digest": outputs["artifact-digest"], "download-path": "artifact-out"},
                "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    if not Path(os.environ.get("NODE", "")).is_file():
        parser.error("set NODE to the supplied Node executable")
    with tempfile.TemporaryDirectory(prefix="runner-artifact-actions-") as temporary, ArtifactServer() as server:
        archives = download_actions(temporary, UPLOAD, DOWNLOAD)
        result = run_listener(listener, archives, server, args.timeout)
    summary = {key: value for key, value in result.items() if key != "artifact_bytes"}
    print(json.dumps({"case": f"actions-upload-download-artifact-v{UPLOAD.version}-v{DOWNLOAD.version}",
                      "upload_commit": UPLOAD.commit, "download_commit": DOWNLOAD.commit, "passed": True,
                      **summary}, sort_keys=True))


if __name__ == "__main__":
    main()
