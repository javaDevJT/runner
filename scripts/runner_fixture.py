"""Loopback GitHub Actions transport shared by benchmarks and parity checks."""

import base64
from contextlib import contextmanager, nullcontext
import errno
import hashlib
import hmac
import http.server
import itertools
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import tarfile
import tempfile
import threading
import time
from typing import NamedTuple
from urllib.parse import parse_qs, urlsplit


PLAN_ID = "22222222-2222-2222-2222-222222222222"
JOB_ID = "11111111-1111-1111-1111-111111111111"
SESSION_ID = "44444444-4444-4444-4444-444444444444"


def base64url(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def fixture_token(scope=None):
    header = base64url(b'{"alg":"HS256","typ":"JWT"}')
    data = {"orch_id": "offline-fixture"}
    if scope:
        data["scp"] = scope
    claims = base64url(json.dumps(data, separators=(",", ":")).encode())
    payload = f"{header}.{claims}"
    signature = hmac.digest(os.urandom(32), payload.encode(), "sha256")
    return f"{payload}.{base64url(signature)}"


FIXTURE_TOKEN = fixture_token()


def mapping(**values):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in values.items()]}


def expression(text):
    return {"type": 3, "expr": text}


def require_fresh_package(parser, package):
    state = (".runner", ".runner_migrated", ".credentials", ".credentials_migrated",
             ".credentials_rsaparams", ".service", ".runner-rattle", ".runner-current",
             ".runner-releases", "_diag", "_work")
    if any(os.path.lexists(package / item) for item in state):
        parser.error(f"use a fresh runner package without configuration, work or diagnostics: {package}")


def checked_candidate(parser, args):
    listener = args.rattle.resolve()
    if not listener.is_file() or listener.parts[-2:] != ("bin", "Runner.Listener"):
        parser.error("pass the candidate package's bin/Runner.Listener")
    package = listener.parent.parent
    marker = package / ".runner-package"
    if not marker.is_file() or marker.read_text(encoding="utf-8").strip() != "rattle-linux-x64":
        parser.error("pass a packaged Rattle listener")
    require_fresh_package(parser, package)
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    return listener


def checked_listeners(parser, args):
    listeners = [args.baseline.resolve(), args.rattle.resolve()]
    for listener in listeners:
        if not listener.is_file() or listener.parts[-2:] != ("bin", "Runner.Listener"):
            parser.error("pass the bin/Runner.Listener of each extracted package")
        require_fresh_package(parser, listener.parent.parent)
    if listeners[0].samefile(listeners[1]):
        parser.error("the baseline and Rattle must be different executables")
    if args.timeout <= 0:
        parser.error("timeout must be positive")
    return listeners


def download_verified(archive_file, url, checksum):
    subprocess.run([
        "curl", "--disable", "--fail", "--proto", "=https", "--location", "--silent", "--show-error",
        "--retry", "3", "--connect-timeout", "15", "--max-time", "120", "--output", str(archive_file), url,
    ], check=True)
    if hashlib.sha256(archive_file.read_bytes()).hexdigest() != checksum:
        raise RuntimeError(f"action archive checksum mismatch for {url}")


class PinnedAction(NamedTuple):
    repository: str
    commit: str
    checksum: str
    version: str = ""

    def reference(self, path=""):
        return {"type": 1, "repositoryType": "github", "name": self.repository, "ref": self.commit, "path": path}

    def download(self, directory):
        archive_file = Path(directory) / f"{self.commit}.tar.gz"
        url = f"https://codeload.github.com/{self.repository}/tar.gz/{self.commit}"
        download_verified(archive_file, url, self.checksum)
        if self.version:
            with tarfile.open(archive_file, mode="r:gz") as archive:
                root = archive.getmembers()[0].name.split("/", 1)[0]
                with archive.extractfile(f"{root}/package.json") as package:
                    version = json.load(package)["version"]
                if version != self.version:
                    raise RuntimeError(f"unexpected {self.repository} version {version!r}")
        return archive_file.read_bytes()


COMMONS = PinnedAction(
    "javaDevJT/actions-commons", "fa71b1ea17b5da6344f7ef6d33a32a3f0c83d591",
    "9856a00f6f79870084c203eda0e571b10bd8e392c84990761918e2f6be69b7b2",
)


def action_step(index, name, reference, **inputs):
    return {
        "type": 4, "id": f"00000000-0000-0000-0000-{index:012d}", "name": name,
        "contextName": name, "displayName": name, "condition": "success()",
        "reference": reference, "inputs": mapping(**inputs),
    }


def download_actions(directory, *actions):
    return {action: action.download(directory) for action in actions}


@contextmanager
def time_listener(measurements, cpu=None, *, split_cpu=False):
    """Time one listener and its children, excluding setup and validation."""
    # Pin only the launching thread. The server has already started and
    # continues using its inherited affinity.
    affinity = os.sched_getaffinity(0) if cpu is not None else None
    if affinity is not None:
        os.sched_setaffinity(0, {cpu})
    try:
        measurements["cpu_affinity"] = sorted(os.sched_getaffinity(0))
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        started = time.perf_counter()
        yield
        elapsed = time.perf_counter() - started
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        user = after.ru_utime - before.ru_utime
        system = after.ru_stime - before.ru_stime
        measurements.update(elapsed_seconds=round(elapsed, 6), cpu_seconds=round(user + system, 6))
        if split_cpu:
            measurements.update(user_seconds=round(user, 6), system_seconds=round(system, 6))
    finally:
        if affinity is not None:
            os.sched_setaffinity(0, affinity)


def run_fixture_job(root, server, timeout, label, *, github_url=None, environment=None, mounted=False,
                    measure=None, string_settings=False, resolution_plan=None, work_folder="_work", ephemeral=False):
    """Run one listener without inheriting credentials or other production workflow configuration."""
    if resolution_plan is not None:
        server.action_paths = {ref for group in resolution_plan for ref in group}
    env = {key: os.environ[key] for key in ("PATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "USER") if key in os.environ}
    env.update(HOME=str(root.parent), RUNNER_ALLOW_RUNASROOT="1", NO_PROXY="localhost,127.0.0.1",
               no_proxy="localhost,127.0.0.1", GIT_CONFIG_NOSYSTEM="1")
    env.update(environment or {})
    config = None if mounted else jit_config(server.origin, github_url=github_url, string_settings=string_settings,
                                             work_folder=work_folder, ephemeral=ephemeral)
    args = ["--once", "--jitconfig", config] if config else []
    with (measure or nullcontext()), subprocess.Popen(
            [root / "bin/Runner.Listener", "run", *args],
            cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, start_new_session=True) as child:
        try:
            output, _ = child.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            raise RuntimeError(f"{label} timed out, service calls {server.calls[-16:]}") from None
    if server.errors:
        raise RuntimeError(f"{label} fixture failed: {server.errors[0]}") from server.errors[0]
    if config:
        output = output.replace(config, "[fixture config]")
    tokens = {FIXTURE_TOKEN, ARCHIVE_TOKEN}
    for endpoint in server.job_options.get("resources", {}).get("endpoints", []):
        token = endpoint.get("authorization", {}).get("parameters", {}).get("AccessToken")
        if token:
            tokens.add(token)
    for token in tokens:
        basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
        output = output.replace(token, "[fixture token]").replace(basic, "[fixture auth]")
    output = output[-1800:]
    if child.returncode or not server.complete:
        raise RuntimeError(f"{label} exit {child.returncode}, completion received={bool(server.complete)}. "
                           f"Calls {server.calls[-16:]}, output {output}")
    for required in [("POST", "/broker/session"), ("POST", "/broker/acknowledge"),
                     ("POST", "/run/acquirejob"), ("POST", "/run/completejob"), ("DELETE", "/broker/session")]:
        if server.calls.count(required) != 1:
            raise RuntimeError(f"{label} expected one {required}, calls {server.calls[-16:]}")
    if resolution_plan is not None and server.resolution_groups != resolution_plan:
        raise AssertionError(f"{label} unexpected action resolution groups {server.resolution_groups}")
    if server.archives and server.complete.get("conclusion") == "succeeded":
        expected = {(name, commit) for name, commit, _ in server.action_paths}
        if resolution_plan is None and sorted(server.resolutions) != sorted(expected):
            raise AssertionError(f"{label} expected one resolution per repository and ref, got {server.resolutions}")
        for path in server.archives:
            if server.calls.count(("GET", path)) != 1:
                raise AssertionError(f"{label} expected a single download of {path}")
    return output


def jit_config(origin, *, github_url=None, string_settings=False, work_folder="_work", ephemeral=False):
    export_jwk = "const c=require('node:crypto'),f=require('node:fs');console.log(JSON.stringify(c.createPrivateKey(f.readFileSync(process.argv[1])).export({format:'jwk'})))"
    with tempfile.TemporaryDirectory(prefix="runner-bench-jit-") as root:
        key_path = Path(root) / "private.pem"
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                        "-out", str(key_path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        jwk = json.loads(subprocess.check_output([os.environ.get("NODE", "node"), "-e", export_jwk, str(key_path)], text=True))
    rsa_fields = {"d": "d", "dp": "dp", "dq": "dq", "exponent": "e", "inverseQ": "qi",
                  "modulus": "n", "p": "p", "q": "q"}
    rsa = {field: base64.b64encode(base64.urlsafe_b64decode(jwk[name] + "=" * (-len(jwk[name]) % 4))).decode()
           for field, name in rsa_fields.items()}
    files = {
        ".runner": {
            "AgentId": 45, "AgentName": "offline-benchmark", "GitHubUrl": github_url or f"{origin}/acme/demo",
            "ServerUrl": f"{origin}/broker/", "ServerUrlV2": f"{origin}/broker/", "WorkFolder": work_folder,
            "UseRunnerAdminFlow": True, "UseV2Flow": True, "DisableUpdate": True, "Ephemeral": ephemeral,
        },
        ".credentials": {"Scheme": "OAuth", "Data": {
            "clientId": "55555555-5555-5555-5555-555555555555",
            "authorizationUrl": f"{origin}/oauth", "authorizationUrlV2": f"{origin}/oauth-v2",
        }},
        ".credentials_rsaparams": rsa,
    }
    if string_settings:
        # A dictionary of strings can carry every scalar in a JIT .runner
        # file. Use both broker and legacy settings, with no admin-flow flag.
        settings = files[".runner"]
        del settings["UseRunnerAdminFlow"]
        settings.update(PoolId=1, Ephemeral=True)
        files[".runner"] = {key: str(value) for key, value in settings.items()}
    encoded_files = {name: base64.b64encode(json.dumps(content, separators=(",", ":")).encode()).decode()
                     for name, content in files.items()}
    return base64.b64encode(json.dumps(encoded_files, separators=(",", ":")).encode()).decode()


def mounted_jit_files(origin, *, string_settings=False, native_flags=True):
    """Decode the JIT envelope the way a one-job controller prepares its file mounts."""
    config = jit_config(origin, string_settings=string_settings)
    files = {name: base64.b64decode(value) for name, value in json.loads(base64.b64decode(config)).items()}
    if native_flags:
        # Preserve the incoming AgentId token. The controller owns the lifetime
        # and update policy, even if GitHub supplied all settings as strings.
        settings = json.loads(files[".runner"])
        settings.update(Ephemeral=True, DisableUpdate=True)
        files[".runner"] = json.dumps(settings).encode()
    return files


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value=None):
        if value is None:
            body = b""
        else:
            body = json.dumps(value, separators=(",", ":")).encode()
        self.send_response(status)
        if value is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def route(self):
        server = self.server
        request = urlsplit(self.path)
        incoming = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        method = self.command
        path = request.path
        server.calls.append((method, path))
        # The registration credential may acquire a job. Only the connection
        # supplied in that job may renew its lease or submit its result.
        if path.startswith("/broker/") or path == "/run/acquirejob":
            assert self.headers.get("Authorization") == "Bearer fixture-broker-token"
        if path in {"/run/renewjob", "/run/completejob"}:
            assert self.headers.get("Authorization") == f"Bearer {server.access_token()}"
        if method == "POST" and path in {"/oauth", "/oauth-v2"}:
            self.reply(200, {"access_token": "fixture-broker-token", "expires_in": 3600})
        elif method == "GET" and path == "/oidc/token":
            assert self.headers.get("Authorization") == f"Bearer {FIXTURE_TOKEN}"
            query = parse_qs(request.query)
            assert query.get("audience") in (["fixture-shell"], ["fixture-action"])
            self.reply(200, {"value": f"issued-for-{query['audience'][0]}"})
        elif method == "POST" and path == "/broker/session":
            self.reply(200, {"sessionId": SESSION_ID})
        elif method == "GET" and path == "/broker/message":
            query = parse_qs(request.query)
            assert query.get("sessionId") == [SESSION_ID], query
            if query.get("status") == ["Busy"] or server.job_issued:
                # A broker poll waits for a message. An immediate empty reply
                # would make the original listener poll in a tight loop.
                server.job_completed.wait(timeout=2)
                try:
                    self.reply(200)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                server.job_issued = True
                reference = {
                    "runner_request_id": "offline-job-request",
                    "run_service_url": f"{server.origin}/run/",
                    "should_acknowledge": True,
                    "billing_owner_id": "offline-fixture",
                }
                self.reply(200, {"messageType": "RunnerJobRequest", "body": json.dumps(reference)})
        elif method == "POST" and path == "/broker/acknowledge":
            self.reply(204)
        elif method == "POST" and path == "/run/acquirejob":
            job = {
                "jobId": JOB_ID, "requestId": 1, "plan": {"planId": PLAN_ID},
                "timeline": {"id": "33333333-3333-3333-3333-333333333333"},
                "jobDisplayName": "offline benchmark", "steps": server.steps,
                "messageType": "RunnerJobRequest",
                "resources": {"endpoints": [{
                    "name": "SystemVssConnection", "url": f"{server.origin}/run/",
                    "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                }]},
                # The production service supplies these contexts even when empty.
                # The official manifest evaluator checks them before resolving composite outputs.
                "contextData": {
                    "github": {"t": 2, "d": [{"k": "repository", "v": "acme/demo"}]},
                    **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
                },
            }
            job.update(server.job_options)
            self.reply(200, job)
        elif method == "POST" and path == "/run/renewjob":
            self.reply(200, {"lockedUntil": "2099-01-01T00:00:00Z"})
        elif method == "POST" and path == "/run/completejob":
            result = json.loads(incoming)
            assert result["planId"] == PLAN_ID and result["jobId"] == JOB_ID, result
            server.complete = result
            self.reply(204)
            server.job_completed.set()
        elif method == "DELETE" and path == "/broker/session":
            self.reply(204)
        else:
            raise AssertionError(f"unexpected {method} {path}")

    def do_GET(self):
        self.safe_route()

    def do_POST(self):
        self.safe_route()

    def do_DELETE(self):
        self.safe_route()

    def safe_route(self):
        try:
            self.route()
        except Exception as error:
            self.server.errors.append(error)
            try:
                self.reply(500, {"error": type(error).__name__})
            except OSError:
                pass


RESOLVE_PATH = f"/actions/build/{PLAN_ID}/jobs/{JOB_ID}/runnerresolve/actions"
ARCHIVE_TOKEN = fixture_token()


class LaunchFixture(Fixture):
    """Serve the original, checksum-pinned action archives through local GitHub Launch routes."""

    def route(self):
        server = self.server
        path = urlsplit(self.path).path
        if self.command == "POST" and path == RESOLVE_PATH:
            server.calls.append((self.command, path))
            if self.headers.get("Authorization") != f"Bearer {server.access_token()}":
                raise AssertionError("wrong token for Launch action resolution")
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            resolved = {}
            group = []
            server.resolution_groups.append(group)
            for entry in body["actions"]:
                name, commit = entry["action"], entry["version"]
                ref = (name, commit, entry.get("path") or "")
                if ref not in server.action_paths:
                    raise AssertionError(f"unexpected Launch action reference {ref}")
                group.append(ref)
                server.resolutions.append((name, commit))
                resolved[f"{name}@{commit}"] = {
                    "name": name, "resolved_name": name, "version": commit, "resolved_sha": commit,
                    "tar_url": f"{server.origin}/archives/{commit}.tar.gz",
                    "authentication": {"token": ARCHIVE_TOKEN},
                }
            self.reply(200, {"actions": resolved})
        elif self.command == "GET" and path.startswith("/archives/"):
            server.calls.append((self.command, path))
            credential = base64.b64encode(f"x-access-token:{ARCHIVE_TOKEN}".encode()).decode()
            if self.headers.get("Authorization") != f"Basic {credential}":
                raise AssertionError("expected a scoped archive credential")
            archive = server.archives[path]
            self.send_response(200)
            self.send_header("Content-Type", "application/gzip")
            self.send_header("Content-Length", str(len(archive)))
            self.end_headers()
            self.wfile.write(archive)
        else:
            super().route()


MAX_UPLOAD_BYTES = 5 * 1024 * 1024
BLOCK_BYTES = 2 * 1024 * 1024
UTC_STAMP = re.compile(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}Z ")


def rotates(body):
    """Each signed PUT contains one full PagingLogger file."""
    if not body.startswith(b"\xef\xbb\xbf"):
        raise AssertionError("missing UTF-8 preamble")
    measured = 0
    for row in body[3:].splitlines(keepends=True):
        if not UTC_STAMP.match(row) or not row.endswith(b"\n") or row.endswith(b"\r\n"):
            raise AssertionError("missing UTC prefix or split log message")
        if measured >= BLOCK_BYTES:
            raise AssertionError("log writer failed to rotate after the triggering row")
        measured += len(row) - 1
    return measured >= BLOCK_BYTES


class ResultsFixture(LaunchFixture):
    """Common GitHub Results step progress and signed log/summary upload endpoints."""

    # A burst of .NET uploads can reuse a closing HTTP/1.0 connection.
    # Serve both job variants on the same persistent, low-latency origin.
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_PUT(self):
        self.safe_route()

    def append_log(self, request, blob_type):
        """Check Azure page grants, rotation and both forms of final sealing."""
        params = parse_qs(request.query, strict_parsing=True)
        signature, = params.pop("sig")
        sig = "sig=" + signature
        server = self.server
        if "Authorization" in self.headers or sig not in server.signed_uploads:
            raise AssertionError("unknown signed URL or credentials leaked into blob upload")
        path, scope = server.signed_uploads[sig]
        if path != request.path or scope in server.sealed or scope in server.log_metadata:
            raise AssertionError("wrong blob or a write after finalization")
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 <= length <= MAX_UPLOAD_BYTES:
            raise AssertionError("invalid block size")
        body = self.rfile.read(length)
        if len(body) != length:
            raise AssertionError("incomplete PUT")
        if blob_type == "AppendBlob":
            if body or params or scope in server.log_blobs:
                raise AssertionError("expected a single empty AppendBlob creation")
            if server.sdk and (self.headers.get("x-ms-blob-content-type") != "text/plain"
                               or self.headers.get("If-None-Match") != "*"):
                raise AssertionError("expected conditional creation with text log metadata")
            server.log_blobs[scope] = bytearray()
            server.blocks[scope] = []
            server.creations[scope] = sig
        elif params == {"comp": ["seal"]}:
            if not server.sdk or body or server.blocks[scope][-1] != sig:
                raise AssertionError("expected an empty seal on the final block's signed URL")
            server.sealed.add(scope)
            del server.signed_uploads[sig]
            # Azure returns 200 on a seal and 201 on a create or append.
            self.reply(200)
            return
        else:
            if scope not in server.blocks:
                raise AssertionError("append before AppendBlob creation")
            blocks = server.blocks[scope]
            if not body or params.pop("comp", []) != ["appendblock"] or sig in blocks:
                raise AssertionError("each block must use a fresh signed URL and contain data")
            if not blocks and server.creations[scope] != sig:
                raise AssertionError("first log block changed grant")
            if blocks and not server.rotations[scope]:
                raise AssertionError("another block followed a short final page")
            server.rotations[scope] = rotates(body)
            if blocks:
                del server.signed_uploads[blocks[-1]]
            blocks.append(sig)
            server.log_blobs[scope].extend(body)
            if server.sdk:
                if params or self.headers.get("Content-Type") != "application/octet-stream":
                    raise AssertionError("expected a binary Azure append")
            else:
                final = params == {"seal": ["true"]}
                if (params and not final) or self.headers.get("x-ms-blob-sealed") != str(final):
                    raise AssertionError("inconsistent final append flag")
                if final:
                    server.sealed.add(scope)
                    del server.signed_uploads[sig]
        self.reply(201)

    def route(self):
        request = urlsplit(self.path)
        path = request.path
        progress = "/twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate"
        receiver = "/twirp/results.services.receiver.Receiver/"
        if path != progress and not path.startswith(receiver) and path not in {"/log-blob", "/summary-blob"}:
            return super().route()
        server = self.server
        server.calls.append((self.command, path))
        blob_type = self.headers.get("x-ms-blob-type")
        if self.command == "PUT" and path == "/log-blob" and blob_type != "BlockBlob":
            return self.append_log(request, blob_type)
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if path in {"/log-blob", "/summary-blob"}:
            if (self.command != "PUT" or self.headers.get("x-ms-blob-type") != "BlockBlob"
                    or "Authorization" in self.headers or request.query not in server.signed_uploads):
                raise AssertionError(f"invalid signed upload for {path}")
            expected_path, key = server.signed_uploads.pop(request.query)
            if expected_path != path:
                raise AssertionError("signed URL used for a different blob")
            if path == "/log-blob":
                if key in server.blocks:
                    raise AssertionError("block upload replaced an open log")
                server.result_logs.append(body)
                server.log_blobs[key] = body
            else:
                if key in server.summary_blobs:
                    raise AssertionError(f"duplicate summary upload for step {key}")
                server.summary_blobs[key] = body
            self.reply(201)
            return
        if self.command != "POST" or self.headers.get("Authorization") != f"Bearer {server.access_token()}":
            raise AssertionError(f"unexpected Results request method or credentials at {path}")
        data = json.loads(body)
        if data.get("workflow_run_backend_id") != PLAN_ID or data.get("workflow_job_run_backend_id") != JOB_ID:
            raise AssertionError(f"wrong backend IDs for {path}")
        method = path.rsplit("/", 1)[-1]
        step = data.get("step_backend_id")
        response = {"ok": True}
        if path == progress:
            if not isinstance(data.get("steps"), list) or not data["steps"]:
                raise AssertionError("empty workflow step update")
            server.step_updates.extend(data["steps"])
        elif method in {"GetStepLogsSignedBlobURL", "GetJobLogsSignedBlobURL", "GetStepSummarySignedBlobURL",
                        "CreateStepLogsMetadata", "CreateJobLogsMetadata", "CreateStepSummaryMetadata"}:
            if ("Step" in method) != bool(step) or ("Job" in method and "step_backend_id" in data):
                raise AssertionError(f"incorrect step ID in {method}")
            summary = "Summary" in method
            if summary:
                server.summary_requests.append((method, data))
            if method.startswith("Get"):
                path = "/summary-blob" if summary else "/log-blob"
                signature = f"sig=fixture-{next(server.upload_numbers)}"
                server.signed_uploads[signature] = path, step
                key = "summary_url" if summary else "logs_url"
                response = {key: f"{server.origin}{path}?{signature}", "blob_storage_type": "BLOB_STORAGE_TYPE_AZURE"}
                if summary:
                    response["soft_size_limit"] = 4096
            else:
                if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z", str(data.get("uploaded_at", ""))):
                    raise AssertionError(f"invalid timestamp in {method}")
                if summary:
                    if step not in server.summary_blobs or data.get("size") != len(server.summary_blobs[step]):
                        raise AssertionError(f"summary missing or size mismatch for {step}")
                else:
                    if step in server.blocks and step not in server.sealed:
                        raise AssertionError(f"metadata for unsealed log {step}")
                    if step not in server.log_blobs or data.get("line_count") != len(server.log_blobs[step].splitlines()):
                        raise AssertionError(f"log missing or line count mismatch for {step}")
                    server.log_metadata.append(step)
        else:
            raise AssertionError(f"unexpected Results RPC {method}")
        self.reply(200, response)


def link_or_copy(source, destination):
    try:
        os.link(source, destination)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        shutil.copy2(source, destination)



class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, handler=LaunchFixture):
        super().__init__(("127.0.0.1", 0), handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.reset([])

    def reset(self, steps, *, archives=None, **job_options):
        self.archives = {f"/archives/{action.commit}.tar.gz": data for action, data in (archives or {}).items()}
        self.action_paths = set()
        self.resolutions = []
        self.resolution_groups = []
        if self.archives:
            job_options.setdefault("variables", {})["system.github.launch_endpoint"] = {"value": self.origin}
            for step in steps:
                ref = step.get("reference", {})
                if ref.get("repositoryType") == "github":
                    self.action_paths.add((ref["name"], ref["ref"], ref.get("path") or ""))
        self.steps = steps
        self.job_options = job_options
        self.job_issued = False
        self.job_completed = threading.Event()
        self.complete = None
        self.calls = []
        self.errors = []
        self.step_updates = []
        self.result_logs = []
        self.upload_numbers = itertools.count(1)
        self.signed_uploads = {}
        self.sdk = False
        self.creations = {}
        self.blocks = {}
        self.rotations = {}
        self.sealed = set()
        self.log_blobs = {}
        self.log_metadata = []
        self.summary_blobs = {}
        self.summary_requests = []

    def access_token(self):
        for endpoint in self.job_options.get("resources", {}).get("endpoints", []):
            if endpoint["name"] == "SystemVssConnection":
                return endpoint["authorization"]["parameters"]["AccessToken"]
        return FIXTURE_TOKEN

    def __enter__(self):
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.thread.join()
        self.server_close()
