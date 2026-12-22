"""Loopback GitHub Actions transport shared by benchmarks and parity checks."""

import base64
import errno
import hmac
import http.server
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit


PLAN_ID = "22222222-2222-2222-2222-222222222222"
JOB_ID = "11111111-1111-1111-1111-111111111111"
SESSION_ID = "44444444-4444-4444-4444-444444444444"


def base64url(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def fixture_token():
    header = base64url(b'{"alg":"HS256","typ":"JWT"}')
    claims = base64url(b'{"orch_id":"offline-fixture"}')
    payload = f"{header}.{claims}"
    signature = hmac.digest(os.urandom(32), payload.encode(), "sha256")
    return f"{payload}.{base64url(signature)}"


FIXTURE_TOKEN = fixture_token()


def jit_config(origin):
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
            "AgentId": 45, "AgentName": "offline-benchmark", "GitHubUrl": f"{origin}/acme/demo",
            "ServerUrl": f"{origin}/broker/", "ServerUrlV2": f"{origin}/broker/", "WorkFolder": "_work",
            "UseRunnerAdminFlow": True, "UseV2Flow": True, "DisableUpdate": True, "Ephemeral": False,
        },
        ".credentials": {"Scheme": "OAuth", "Data": {
            "clientId": "55555555-5555-5555-5555-555555555555",
            "authorizationUrl": f"{origin}/oauth", "authorizationUrlV2": f"{origin}/oauth-v2",
        }},
        ".credentials_rsaparams": rsa,
    }
    encoded_files = {name: base64.b64encode(json.dumps(content, separators=(",", ":")).encode()).decode()
                     for name, content in files.items()}
    return base64.b64encode(json.dumps(encoded_files, separators=(",", ":")).encode()).decode()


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
        if method == "POST" and path in {"/oauth", "/oauth-v2"}:
            self.reply(200, {"access_token": FIXTURE_TOKEN, "expires_in": 3600})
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




def link_or_copy(source, destination):
    try:
        os.link(source, destination)
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        shutil.copy2(source, destination)



class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Fixture)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.reset([])

    def reset(self, steps, **job_options):
        self.steps = steps
        self.job_options = job_options
        self.job_issued = False
        self.job_completed = threading.Event()
        self.complete = None
        self.calls = []
        self.errors = []

    def __enter__(self):
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.thread.join()
        self.server_close()
