"""In-memory Results service for the pinned upload and download actions."""

import hashlib
import json
import re
import threading
from urllib.parse import parse_qs, urlsplit

from runner_fixture import PinnedAction, ResultsFixture, Server, fixture_token

UPLOAD = PinnedAction(
    "actions/upload-artifact", "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
    "082ff3f390265f902386d7fc59c52d91fdd8e9d36d4bb5fdc94f44a70ec04b75", "7.0.2",
)
ARTIFACT_ID = 731
ARTIFACT_NAME = "runner-fixture"
RUN_BACKEND_ID = "offline-run"
JOB_BACKEND_ID = "offline-job"
ARTIFACT_TOKEN = fixture_token(f"Actions.Results:{RUN_BACKEND_ID}:{JOB_BACKEND_ID}")


def unwrap_json_value(value):
    return value.get("value", "") if isinstance(value, dict) else value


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

    def reset(self, steps, *, expected_artifact_name=ARTIFACT_NAME, **job_options):
        super().reset(steps, **job_options)
        self.expected_artifact_name = expected_artifact_name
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
                    RUN_BACKEND_ID, JOB_BACKEND_ID, self.expected_artifact_name):
                raise AssertionError("unexpected CreateArtifact identity")
            retention = {key: value for key, value in request.items() if "retention" in key.lower()}
            self.artifact = {"name": name, "run": RUN_BACKEND_ID, "job": JOB_BACKEND_ID,
                             "digest": "", "size": 0, "retention": retention}
            response = {"ok": True, "signed_upload_url": f"{self.origin}/blob/upload?artifact={ARTIFACT_ID}"}
        elif method == "FinalizeArtifact":
            if self.artifact is None or request.get("name") != self.artifact["name"]:
                raise AssertionError("unexpected FinalizeArtifact identity")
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
                raise AssertionError("unexpected ListArtifacts identity")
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
                raise AssertionError("unexpected GetSignedArtifactURL identity")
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
