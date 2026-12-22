#!/usr/bin/env python3
"""Run pinned upload/download artifact actions against the same offline job."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit

from runner_fixture import (
    PinnedAction, ResultsFixture, Server, checked_listeners, download_actions, expression,
    fixture_token, link_or_copy, mapping, run_fixture_job,
)

UPLOAD = PinnedAction(
    "actions/upload-artifact", "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "082ff3f390265f902386d7fc59c52d91fdd8e9d36d4bb5fdc94f44a70ec04b75", "7.0.2",
)
DOWNLOAD = PinnedAction(
    "actions/download-artifact", "9000827ccba6bdab643e8b6fd33ac0654aef8333",
    "0469682bf9b16a2ec8fe730420bef575b829dd5c6ab89e37748a361bcad45358", "8.0.2",
)
ARTIFACT_ID = 731
ARTIFACT_NAME = "runner-fixture"
RUN_BACKEND_ID = "offline-run"
JOB_BACKEND_ID = "offline-job"
PAYLOAD = b"runner artifact fixture\nbytes uploaded and downloaded locally\n"


ARTIFACT_TOKEN = fixture_token(f"Actions.Results:{RUN_BACKEND_ID}:{JOB_BACKEND_ID}")


def block_ids(body):
    # Accept only the Azure SDK's ordered base64 block list. No general XML,
    # entity expansion or references to external documents are needed here.
    document = re.fullmatch(rb"(?:<\?xml [^<>?]*\?>\s*)?<BlockList>(.*?)</BlockList>", body.strip(), re.S)
    if not document:
        raise AssertionError("unexpected Azure block list format")
    entries = document.group(1).strip()
    element = re.compile(rb"<(Latest|Committed|Uncommitted)>([A-Za-z0-9+/]+=*)</\1>\s*")
    ids = []
    offset = 0
    while offset < len(entries):
        entry = element.match(entries, offset)
        if not entry:
            raise AssertionError("invalid Azure block list entry")
        ids.append(entry.group(2).decode("ascii"))
        offset = entry.end()
    return ids


def reply_bytes(handler, status, body=b"", content_type="application/json"):
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    if body and handler.command != "HEAD":
        handler.wfile.write(body)


def read_body(handler):
    length = handler.headers.get("Content-Length")
    if length is not None:
        return handler.rfile.read(int(length))
    if handler.headers.get("Transfer-Encoding", "").lower() != "chunked":
        return b""
    chunks = []
    while True:
        line = handler.rfile.readline().split(b";", 1)[0].strip()
        size = int(line, 16)
        if size == 0:
            while handler.rfile.readline() not in (b"\r\n", b"\n", b""):
                pass
            return b"".join(chunks)
        chunks.append(handler.rfile.read(size))
        handler.rfile.read(2)


class ArtifactFixture(ResultsFixture):
    def route(self):
        request = urlsplit(self.path)
        rpc_prefix = "/twirp/github.actions.results.api.v1.ArtifactService/"
        if not request.path.startswith(rpc_prefix) and request.path not in {"/blob/upload", "/blob/download"}:
            return super().route()
        self.server.calls.append((self.command, request.path))
        incoming = read_body(self)
        if request.path.startswith(rpc_prefix):
            if self.headers.get("Authorization") != f"Bearer {ARTIFACT_TOKEN}":
                raise AssertionError("expected the synthetic runtime token for artifact RPCs")
            self.server.artifact_rpc(self, request.path, incoming)
        elif request.path == "/blob/upload" and self.command == "PUT":
            self.server.upload_blob(self, request.query, incoming)
        elif request.path == "/blob/download" and self.command in {"GET", "HEAD"}:
            self.server.download_blob(self)
        else:
            raise AssertionError(f"unexpected artifact request {self.command} {request.path}")

    def do_HEAD(self):
        self.safe_route()


class ArtifactServer(Server):
    def __init__(self):
        super().__init__(ArtifactFixture)

    def reset(self, steps, **job_options):
        super().reset(steps, **job_options)
        self.blocks = {}
        self.uploaded = None
        self.artifact = None
        self.artifact_calls = []
        self.lock = threading.Lock()

    def artifact_rpc(self, handler, path, incoming):
        method = path.rsplit("/", 1)[-1]
        request = json.loads(incoming)
        self.artifact_calls.append(method)
        if handler.command != "POST":
            raise AssertionError(f"artifact RPC {method} used {handler.command}")
        if method == "CreateArtifact":
            name = request.get("name")
            if (request.get("workflow_run_backend_id"), request.get("workflow_job_run_backend_id"), name) != (
                    RUN_BACKEND_ID, JOB_BACKEND_ID, ARTIFACT_NAME):
                raise AssertionError(f"unexpected CreateArtifact request fields {request}")
            self.artifact = {"name": name, "run": RUN_BACKEND_ID, "job": JOB_BACKEND_ID, "digest": "", "size": 0}
            response = {"ok": True, "signed_upload_url": f"{self.origin}/blob/upload?artifact={ARTIFACT_ID}"}
        elif method == "FinalizeArtifact":
            if self.artifact is None or request.get("name") != self.artifact["name"]:
                raise AssertionError(f"unexpected FinalizeArtifact request fields {request}")
            self.artifact["size"] = int(request.get("size", "0"))
            self.artifact["digest"] = unwrap_json_value(request.get("hash", ""))
            if not self.uploaded or self.artifact["size"] != len(self.uploaded):
                raise AssertionError("artifact finalize size does not match uploaded bytes")
            if self.artifact["digest"] != f"sha256:{hashlib.sha256(self.uploaded).hexdigest()}":
                raise AssertionError("artifact finalize digest does not match uploaded bytes")
            response = {"ok": True, "artifact_id": str(ARTIFACT_ID)}
        elif method == "ListArtifacts":
            if (self.artifact is None or request.get("workflow_run_backend_id") != RUN_BACKEND_ID
                    or request.get("workflow_job_run_backend_id") != JOB_BACKEND_ID):
                raise AssertionError(f"unexpected ListArtifacts request {request}")
            response = {"artifacts": [{
                "workflow_run_backend_id": self.artifact["run"],
                "workflow_job_run_backend_id": self.artifact["job"],
                "database_id": str(ARTIFACT_ID),
                "name": self.artifact["name"],
                "size": str(self.artifact["size"]),
                "digest": self.artifact["digest"],
            }]}
        elif method == "GetSignedArtifactURL":
            if self.artifact is None or request.get("name") != self.artifact["name"]:
                raise AssertionError(f"unexpected GetSignedArtifactURL request fields {request}")
            response = {"signed_url": f"{self.origin}/blob/download?artifact={ARTIFACT_ID}"}
        else:
            raise AssertionError(f"unexpected artifact RPC {method}")
        reply_bytes(handler, 200, json.dumps(response, separators=(",", ":")).encode(), "application/json")

    def upload_blob(self, handler, query, incoming):
        params = parse_qs(query)
        operation = params.get("comp", [""])[0]
        with self.lock:
            if operation == "block":
                block_id = params.get("blockid", [""])[0]
                if not block_id:
                    raise AssertionError("Azure block upload has no block ID")
                self.blocks[block_id] = incoming
            elif operation == "blocklist":
                ids = block_ids(incoming)
                if not ids or any(block_id not in self.blocks for block_id in ids):
                    raise AssertionError("Azure block list references an unknown block")
                self.uploaded = b"".join(self.blocks[block_id] for block_id in ids)
            else:
                self.uploaded = incoming
        handler.send_response(201)
        handler.send_header("Content-Length", "0")
        handler.send_header("ETag", '"offline-artifact"')
        handler.send_header("Last-Modified", "Wed, 21 Oct 2015 07:28:00 GMT")
        handler.send_header("x-ms-request-id", "offline-upload")
        handler.send_header("x-ms-version", "2023-11-03")
        handler.end_headers()

    def download_blob(self, handler):
        if self.uploaded is None:
            raise AssertionError("blob download arrived before upload")
        body = self.uploaded
        start, end = 0, len(body)
        status = 200
        range_header = handler.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            first, _, last = range_header[6:].partition("-")
            start = int(first or "0")
            end = min(len(body), int(last) + 1) if last else len(body)
            body = body[start:end]
            status = 206
        handler.send_response(status)
        handler.send_header("Content-Type", "application/zip")
        handler.send_header("Content-Length", str(len(body)))
        handler.send_header("Content-Range", f"bytes {start}-{start + len(body) - 1}/{len(self.uploaded)}")
        handler.send_header("Accept-Ranges", "bytes")
        handler.send_header("ETag", '"offline-artifact"')
        handler.send_header("Last-Modified", "Wed, 21 Oct 2015 07:28:00 GMT")
        handler.send_header("x-ms-request-id", "offline-download")
        handler.send_header("x-ms-version", "2023-11-03")
        handler.end_headers()
        if body and handler.command != "HEAD":
            handler.wfile.write(body)


def output_value(server, name):
    return server.complete.get("outputs", {}).get(name, {}).get("value")


def unwrap_json_value(value):
    return value.get("value", "") if isinstance(value, dict) else value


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
        run_fixture_job(root, server, timeout, f"{listener}/artifact", github_url="https://github.com/acme/demo")
        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: job concluded {server.complete.get('conclusion')}; "
                               f"steps {server.complete.get('stepResults')}")
        if server.uploaded is None or server.artifact is None:
            raise RuntimeError(f"{listener}: actions did not transfer an artifact; calls {server.artifact_calls}")
        report_path = workspace / "artifact-report.txt"
        if not report_path.is_file():
            raise RuntimeError(f"{listener}: follow-up step did not write its report")
        trace = report_path.read_text()
        downloaded_files = list((workspace / "artifact-out").rglob("artifact-fixture.txt"))
        if len(downloaded_files) != 1 or downloaded_files[0].read_bytes() != PAYLOAD:
            workspace_files = sorted(str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file())
            file_info = [(str(path.relative_to(workspace)), path.stat().st_size, path.read_bytes()[:12].hex())
                         for path in workspace.rglob("*") if path.is_file() and path.parent.name == "artifact-out"]
            raise AssertionError(f"{listener}: expected one downloaded payload matching the input, found {downloaded_files}; "
                                 f"workspace files {workspace_files}; artifact-out {file_info}")
        digest = hashlib.sha256(server.uploaded).hexdigest()
        expected_trace = "verified\n"
        outputs = {key: output_value(server, key) for key in ("artifact-id", "artifact-digest", "download-path")}
        if trace != expected_trace or outputs["artifact-id"] != str(ARTIFACT_ID) or outputs["artifact-digest"] != digest:
            raise AssertionError(f"{listener}: expected outputs {expected_trace!r} and {outputs!r}; observed {trace!r}")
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
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listeners = checked_listeners(parser, args)
    if not Path(os.environ.get("NODE", "")).is_file():
        parser.error("set NODE to the supplied Node executable")
    with tempfile.TemporaryDirectory(prefix="runner-artifact-actions-") as temporary, ArtifactServer() as server:
        archives = download_actions(temporary, UPLOAD, DOWNLOAD)
        results = [run_listener(listener, archives, server, args.timeout) for listener in listeners]
    if results[0]["artifact_bytes"] != results[1]["artifact_bytes"]:
        raise AssertionError("official and Rattle uploaded different artifact bytes")
    summaries = [{key: value for key, value in result.items() if key != "artifact_bytes"} for result in results]
    if summaries[0] != summaries[1]:
        raise AssertionError(f"official and Rattle results differ: {summaries[0]} vs {summaries[1]}")
    print(json.dumps({"case": f"actions-upload-download-artifact-v{UPLOAD.version}-v{DOWNLOAD.version}",
                      "upload_commit": UPLOAD.commit, "download_commit": DOWNLOAD.commit, "matched": True,
                      **summaries[0]}, sort_keys=True))


if __name__ == "__main__":
    main()
