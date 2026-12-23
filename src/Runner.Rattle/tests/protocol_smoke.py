#!/usr/bin/env python3
"""Exercise a native listener and worker against loopback protocol fixtures."""

import base64
import fcntl
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlsplit


JOB_ID = "11111111-1111-1111-1111-111111111111"
PLAN_ID = "22222222-2222-2222-2222-222222222222"
TIMELINE_ID = "33333333-3333-3333-3333-333333333333"
SESSION_ID = "44444444-4444-4444-4444-444444444444"
RECOVERED_SESSION_ID = "aaaaaaaa-4444-4444-4444-444444444444"
CLIENT_ID = "55555555-5555-5555-5555-555555555555"
REMOTE_STEP_ID = "66666666-6666-6666-6666-666666666666"
RECEIVER = "/results/twirp/results.services.receiver.Receiver"
STEP_PROGRESS = "/results/twirp/github.actions.results.api.v1.WorkflowStepUpdateService/WorkflowStepsUpdate"

def workspace(root):
    return root / "_work" / "demo" / "demo"


def step(identifier, *entries):
    return {
        "type": 4,
        "id": identifier,
        "contextName": identifier,
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": {"type": 2, "map": [{"key": key, "value": value} for key, value in entries]},
    }


def mapping(*entries):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in entries]}


def expression(text):
    return {"type": 3, "expr": text}


def configuration_files(runner, root, origin):
    node = runner.parent.parent / "externals/node24/bin/node"
    if not node.is_file():
        node = "node"
    script = """
const key = require('node:fs').readFileSync(process.argv[1]);
const jwk = require('node:crypto').createPrivateKey(key).export({format: 'jwk'});
console.log(JSON.stringify(jwk));
"""
    jwk = json.loads(subprocess.check_output([node, "-e", script, root / ".runner-rattle/key.pem"]))
    fields = {"d": "d", "dp": "dp", "dq": "dq", "exponent": "e",
              "inverseQ": "qi", "modulus": "n", "p": "p", "q": "q"}
    rsa = {field: base64.b64encode(base64.urlsafe_b64decode(jwk[name] + "=" * (-len(jwk[name]) % 4))).decode()
           for field, name in fields.items()}
    return {
        ".runner": {"AgentId": 45, "AgentName": "local-fixture", "GitHubUrl": f"{origin}/acme/demo",
                    "ServerUrlV2": f"{origin}/broker/", "WorkFolder": "_work",
                    "UseRunnerAdminFlow": True, "DisableUpdate": True, "Ephemeral": False},
        ".credentials": {"Scheme": "OAuth", "Data": {"clientId": CLIENT_ID, "authorizationUrl": f"{origin}/oauth",
                                                       "authorizationUrlV2": f"{origin}/oauth-v2"}},
        ".credentials_rsaparams": rsa,
    }


def oauth_requests(calls):
    return [path for method, path in calls if method == "POST" and path in {"/oauth", "/oauth-v2"}]


def check_auth_fallback(server, files, run):
    config = encoded_configuration(files)

    def attempt(*, success, reject=(), sessions=()):
        server.rejected_endpoints = set(reject)
        server.session_errors = list(sessions)
        # Require another token refresh during the first successful poll.
        server.refreshed = not success
        start = len(server.calls)
        run("run", "--once", jit_config=config, success=success)
        calls = server.calls[start:]
        assert calls.count(("POST", "/broker/session")) == len(sessions) + int(success)
        assert not server.session_errors
        assert ("POST", "/run/acquirejob") not in calls
        assert not (server.root / ".runner-rattle").exists()
        if success:
            assert calls.count(("DELETE", "/broker/session")) == 1
        else:
            assert ("GET", "/broker/message") not in calls
        return oauth_requests(calls)

    # A later 401 on the poll must stay on the primary endpoint.
    recovered = ["/oauth-v2", "/oauth", "/oauth"]
    assert attempt(success=True, reject=("/oauth-v2",)) == recovered
    for status in (401, 403):
        assert attempt(success=True, sessions=(status,)) == recovered
    # Never retry an existing session or cycle between two failed credentials.
    both = ["/oauth-v2", "/oauth"]
    assert attempt(success=False, reject=both) == both
    assert attempt(success=False, sessions=(403, 403)) == both
    assert attempt(success=False, sessions=(409,)) == ["/oauth-v2"]


def encoded_configuration(files):
    envelope = {name: base64.b64encode(json.dumps(content).encode()).decode() for name, content in files.items()}
    return base64.b64encode(json.dumps(envelope).encode()).decode()


def update_fixture(runner, root):
    current = subprocess.check_output([runner, "--version"], text=True).strip()
    version = f"{int(current.split('.')[0]) + 1}.0.0"
    staging = root / "update-fixture"
    for name in ["bin/hashFiles/index.js", "externals/node24/LICENSE", "externals/node24/bin/node",
                 "LICENSE", "config.sh", "run.sh", "svc.sh", ".runner-package", "bin/Runner.Listener"]:
        path = staging / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n")
    (staging / ".runner-package").write_text("rattle-linux-x64\n")
    listener = staging / "bin/Runner.Listener"
    listener.write_text(f"""#!/bin/sh
if [ "$1" = --version ]; then
  printf '%s\\n' '{version}'
  exit 0
fi
test "$1 $2" = 'run --once' || exit 21
test -f .runner-rattle/settings.json || exit 22
touch update-listener-restarted
""")
    listener.chmod(0o755)
    worker = staging / "bin/Runner.Worker"
    worker.write_bytes(listener.read_bytes())
    worker.chmod(0o755)
    (staging / "externals/node24/bin/node").chmod(0o755)
    (root / ".runner-package").write_text("rattle-linux-x64\n")
    archive = ["tar", "-czf", "-", "-C", staging, "."]
    valid = subprocess.check_output(archive)
    worker.chmod(0o644)
    not_executable = subprocess.check_output(archive)
    worker.chmod(0o755)
    # Same size, mode and version as the listener, but different executable bytes.
    worker.write_bytes(listener.read_bytes().replace(b"exit 21", b"exit 31"))
    return valid, not_executable, subprocess.check_output(archive), version


def container_hook_fixture(root):
    path = root / "container-hook.js"
    path.write_text(r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const trace = path.join(__dirname, 'hook-trace');
process.on('uncaughtException', error => {
  fs.appendFileSync(trace, String(error) + '\n');
  process.exitCode = 1;
});
const requestPath = fs.readlinkSync('/proc/self/fd/0');
const input = JSON.parse(fs.readFileSync(0));
const {command, args, state, responseFile} = input;
const reply = data => fs.writeFileSync(responseFile, JSON.stringify(data));
fs.appendFileSync(trace, command + '\n');
assert.equal(fs.fstatSync(0).mode & 0o777, 0o600);
if (command === 'prepare_job') {
  assert.equal(args.container.image, 'fixture.example/job:v1');
  assert.equal(args.services[0].image, 'fixture.example/cache:v1');
  for (const mount of args.container.systemMountVolumes) {
    assert(!requestPath.startsWith(mount.sourceVolumePath + '/'));
    assert(!responseFile.startsWith(mount.sourceVolumePath + '/'));
  }
  reply({state: {phase: 1}, isAlpine: false, context: {
    container: {id: 'job-fixture'}, services: {cache: {ports: {'8080': '18080'}}}
  }});
} else if (command === 'run_script_step') {
  assert.equal(state.phase, 1);
  assert(args.environmentVariables.GITHUB_OUTPUT.endsWith('.output'));
  assert(args.environmentVariables.GITHUB_ARTIFACTS.endsWith('.artifacts'));
  assert(args.environmentVariables.GITHUB_ARTIFACTS_LIST.endsWith('.artifacts-list'));
  const step = spawnSync(args.entryPoint, args.entryPointArgs, {
    cwd: args.workingDirectory, stdio: 'inherit',
    env: {...process.env, ...args.environmentVariables},
  });
  if (step.status !== 0) process.exit(step.status || 1);
  reply({state: {phase: 2}});
} else if (command === 'run_container_step') {
  assert.equal(state.phase, 2);
  assert.equal(args.image, 'fixture.example/echo:v1');
  assert.equal(args.workingDirectory, '/github/workspace');
  assert.deepEqual(args.entryPointArgs, ['two words']);
  fs.appendFileSync(args.environmentVariables.GITHUB_OUTPUT, 'result=hooked\n');
  reply({state: {phase: 3}});
} else if (command === 'cleanup_job') {
  assert.equal(state.phase, 3);
} else {
  throw Error('unexpected hook command');
}
""")
    return path


def successful_steps():
    prepare = '''
test -z "${ACTIONS_RUNNER_INPUT_JITCONFIG+x}" || exit 5
test -z "${ACTIONS_RUNNER_INPUT_TOKEN+x}${ACTIONS_RUNNER_INPUT_PAT+x}" || exit 5
mkdir -p 'step dir' .fixture-action .fixture-composite .fixture-docker
printf 'VAR=one\n' >> "$GITHUB_ENV"
printf 'value=one\n' >> "$GITHUB_OUTPUT"
cat > .fixture-action/action.yml <<'YAML'
name: Local smoke action
inputs:
  hello:
    default: fixture default
runs:
  using: node24
  main: main.js
  post: post.js
YAML
cat > .fixture-action/main.js <<'JS'
const fs = require('node:fs');
if (process.env.INPUT_HELLO !== 'fixture-one') process.exit(6);
fs.appendFileSync(process.env.GITHUB_STATE, 'retained=node\\n');
fs.appendFileSync(process.env.GITHUB_OUTPUT, 'result=node-output\\n');
JS
cat > .fixture-action/post.js <<'JS'
const fs = require('node:fs');
if (process.env.STATE_retained !== 'node') process.exit(7);
fs.writeFileSync('post-ran', 'yes');
JS
cat > .fixture-composite/action.yml <<'YAML'
name: Composite smoke action
inputs:
  text:
    default: composite-default
outputs:
  result:
    value: ${{ steps.emit.outputs.value }}
runs:
  using: composite
  steps:
    - id: nested
      uses: ./.fixture-action
      with:
        hello: fixture-one
    - id: tolerated
      run: exit 21
      shell: bash
      continue-on-error: true
    - id: emit
      if: steps.tolerated.outcome == 'failure' && steps.tolerated.conclusion == 'success'
      shell: bash
      env:
        VALUE: ${{ inputs.text }}-${{ steps.nested.outputs.result }}
      run: |
        test -d "$GITHUB_ACTION_PATH"
        printf 'value=%s\\n' "$VALUE" >> "$GITHUB_OUTPUT"
YAML
cat > .fixture-docker/action.yml <<'YAML'
name: Dockerfile smoke action
inputs:
  greeting:
    default: default-greeting
runs:
  using: docker
  image: Dockerfile
  entrypoint: /main
  post-entrypoint: /post
  args:
    - ${{ inputs.greeting }}
  env:
    MANIFEST_VALUE: ${{ inputs.greeting }}
YAML
printf 'FROM scratch\\n' > .fixture-docker/Dockerfile
'''
    action = {
        "type": 4, "id": "node", "contextName": "node", "condition": "success()",
        "displayNameToken": expression("format('Run {0} {1}', env.JOB_VALUE, steps.prepare.outputs.value)"),
        "reference": {"type": 1, "repositoryType": "self", "path": "./.fixture-action"},
        "inputs": mapping(("hello", expression("format('{0}-{1}', env.JOB_VALUE, steps.prepare.outputs.value)"))),
    }
    remote = {
        "type": 4, "id": REMOTE_STEP_ID, "contextName": "downloaded", "condition": "success()",
        "reference": {"type": 1, "repositoryType": "github", "name": "acme/echo", "ref": "v1", "path": ""},
    }
    composite = {
        "type": 4, "id": "composite", "contextName": "composite", "condition": "success()",
        "displayNameToken": {"type": 0, "lit": "\t \r\n  Keep this line  \rignore this line"},
        "reference": {"type": 1, "repositoryType": "self", "path": "./.fixture-composite"},
        "inputs": mapping(("text", expression("env.JOB_VALUE"))),
    }
    container = {
        "type": 4, "id": "container", "contextName": "container", "condition": "success()",
        "reference": {"type": 2, "image": "docker://fixture.example/echo:v1"},
        "inputs": mapping(("entryPoint", "/usr/local/bin/fixture"), ("args", '"two words" plain')),
    }
    dockerfile = {
        "type": 4, "id": "dockerfile", "contextName": "dockerfile", "condition": "success()",
        "reference": {"type": 1, "repositoryType": "self", "path": "./.fixture-docker"},
        "inputs": mapping(("greeting", "fixture greeting")),
    }
    python = step("python", ("shell", "python3 -I {0}"),
                  ("script", "import os\nwith open(os.environ['GITHUB_OUTPUT'], 'a') as out:\n    out.write('result=python-output\\n')\n"))
    verify = step("verify", ("script", expression("matrix.checkScript")),
                  ("workingDirectory", expression("format('{0} {1}', 'step', 'dir')")), ("shell", "bash"))
    verify["condition"] = ("success() && steps.node.outputs.result == 'node-output' && "
                           "steps.downloaded.outputs.result == 'archive-output' && steps.composite.outputs.result == 'fixture-node-output' && "
                           "steps.container.outputs.result == 'docker-output' && steps.dockerfile.outputs.result == 'dockerfile-output' && "
                           "steps.python.outputs.result == 'python-output' && "
                           "0xff == '0o377' && "
                           "join(fromJSON('[{\"name\":\"fixture\"},{\"ignored\":true}]')[*].name, ',') == 'fixture' && "
                           "contains((fromJSON('[{\"name\":\"fixture\"}]')[*] || false).name, 'fixture') && "
                           "format('{{{00}}}:{1}', 'yes', 'ok') == '{yes}:ok' && "
                           "hashFiles('.fixture-action/action.yml') != '' && hashFiles('nonexistent.fixture') == ''")
    verify["environment"] = mapping(("WORKER_LOCAL", expression("steps.prepare.outputs.value")))
    first = step("prepare", ("script", prepare))
    first.update(displayName="Prepare workspace", displayNameToken={"type": 0, "lit": "lower priority"})
    return [first, action, remote, composite, container, dockerfile, python, verify]


def action_archive():
    files = {
        "action.yml": '''name: Downloaded fixture action
inputs:
  credential:
    default: ${{ github.token }}
runs:
  using: node24
  pre: pre.js
  main: main.js
  post: post.js
''',
        "pre.js": "console.log('::save-state name=initialized::ready');",
        "main.js": """if (process.env.STATE_initialized !== 'ready' || process.env.INPUT_CREDENTIAL !== 'fixture-repo-token') process.exit(9);
if (process.env.ACTIONS_RUNTIME_TOKEN !== 'fixture-launch-token') process.exit(10);
// A long preamble must not suppress commands later in the same stream.
// Use an ignored command property to keep the expected uploaded log small.
console.log('::set-output name=preamble,ignored=' + 'x'.repeat(8 * 1024 * 1024) + '::ignored');
console.log('::set-output name=result::archive-output');
console.log('::add-mask::new-private-value');
console.log('::group::show redacted new-private-value');
console.log('log mentions fixture-secret and new-private-value');
console.log('::endgroup::');
console.log('::debug::debug disabled');
require('node:fs').appendFileSync(process.env.GITHUB_STEP_SUMMARY, 'Summary mentions fixture-secret and new-private-value\\n');
console.log('::warning file=example.js,line=2::contains new-private-value');""",
        "post.js": "require('node:fs').writeFileSync('remote-post-ran', 'yes');",
    }
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as archive:
        directory = tarfile.TarInfo("action-root")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o755
        archive.addfile(directory)
        for name, source in files.items():
            body = source.encode()
            member = tarfile.TarInfo(f"action-root/{name}")
            member.size = len(body)
            member.mode = 0o644
            archive.addfile(member, io.BytesIO(body))
    return output.getvalue()


class ProtocolServer(http.server.ThreadingHTTPServer):
    """Shared state for broker and legacy sessions on an isolated test host."""

    def __init__(self, root, handler):
        super().__init__(("127.0.0.1", 0), handler)
        self.root = Path(root)
        self.origin = f"http://127.0.0.1:{self.server_port}"
        self.calls = []
        self.errors = []
        self.assertions = set()
        self.rejected_endpoints = set()
        self.session_errors = []
        self.acquire_errors = []
        self.renew_errors = []
        self.endpoint_override = None
        self.complete_errors = []
        self.retried = False
        self.expired = False


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def response(self, status, value=None):
        self.send_response(status)
        if value is None:
            body = b""
        elif isinstance(value, bytes):
            body = value
            self.send_header("Content-Type", "application/octet-stream")
        else:
            body = json.dumps(value).encode()
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        server = self.server
        request = urlsplit(self.path)
        method = self.command
        headers = self.headers
        incoming = self.rfile.read(int(headers.get("Content-Length", "0")))
        registered_routes = {
            "/api/v3/repos/acme/demo/actions/runner-groups",
            "/api/v3/actions/runner-registration",
            "/api/v3/actions/runners/register",
            "/api/v3/repos/acme/demo/actions/runners/45",
        }
        server.calls.append((method, request.path))
        if request.path in registered_routes:
            assert headers["Authorization"] == "RemoteAuth local-fixture-token"
        elif request.path == "/api/v3/rate_limit":
            assert "Authorization" not in headers
        elif method == "GET" and request.path == "/api/v3/repos/acme/demo/actions/runners":
            expected = base64.b64encode(b"github:fixture-check-pat").decode()
            assert headers["Authorization"] == f"Basic {expected}"
        elif request.path in {"/job/renewjob", "/job/completejob"}:
            assert headers["Authorization"] == "Bearer fixture-launch-token"
        elif request.path.endswith("/runnerresolve/actions") or request.path.startswith(RECEIVER) or request.path == STEP_PROGRESS:
            assert headers["Authorization"] == "Bearer fixture-launch-token"
        elif request.path in {"/log-blob", "/summary-blob", "/update.tar.gz"}:
            assert "Authorization" not in headers
        elif request.path == "/archive":
            expected = base64.b64encode(b"x-access-token:fixture-download-token").decode()
            assert headers["Authorization"] == f"Basic {expected}"
        elif request.path not in {"/oauth", "/oauth-v2"}:
            assert headers["Authorization"] == "Bearer fixture-access-token"

        match method, request.path:
            case "GET", "/api/v3/rate_limit" | "/api/v3/repos/acme/demo/actions/runners":
                self.response(200, {})
            case "POST", "/api/v3/actions/runner-registration":
                assert json.loads(incoming) == {"url": f"{server.origin}/acme/demo", "runner_event": "register"}
                self.response(200, {"use_v2_flow": True})
            case "GET", "/api/v3/repos/acme/demo/actions/runner-groups":
                self.response(200, {"runner_groups": [{"id": 13, "name": "Default", "default": True}]})
            case "POST", "/api/v3/actions/runners/register":
                body = json.loads(incoming)
                assert body["url"] == f"{server.origin}/acme/demo"
                assert body["group_id"] == 13 and body["name"] == "local-fixture"
                assert body["updates_disabled"] is (not server.allow_updates) and body["ephemeral"] is False
                assert [(label["name"], label["type"]) for label in body["labels"]] == [
                    ("self-hosted", 0), ("Linux", 0), ("X64", 0), ("fixture", 1)
                ]
                pattern = r"<RSAKeyValue><Modulus>([^<]+)</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>"
                modulus = re.fullmatch(pattern, body["public_key"])
                assert modulus and len(base64.b64decode(modulus[1])) == 256
                server.public_modulus = base64.b64decode(modulus[1])
                self.response(201, {"id": 45, "name": body["name"], "authorization": {
                    "authorization_url": f"{server.origin}/oauth", "client_id": CLIENT_ID,
                    "server_url": f"{server.origin}/broker/",
                }})
            case "POST", "/oauth" | "/oauth-v2":
                assert headers["Accept"] == "application/json"
                assert headers["Content-Type"] == "application/x-www-form-urlencoded"
                form = parse_qs(incoming.decode())
                assert form["grant_type"] == ["client_credentials"]
                assert form["client_assertion_type"] == ["urn:ietf:params:oauth:client-assertion-type:jwt-bearer"]
                header, claims, signature = form["client_assertion"][0].split(".")
                decode = lambda text: base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
                assert json.loads(decode(header)) == {"alg": "RS256", "typ": "JWT"}
                payload = json.loads(decode(claims))
                assert payload["iss"] == CLIENT_ID and payload["sub"] == CLIENT_ID
                assert payload["aud"] == f"{server.origin}{request.path}"
                assert payload["nbf"] <= time.time() < payload["exp"]
                assert payload["jti"] not in server.assertions
                server.assertions.add(payload["jti"])
                private = server.root / ".runner-rattle" / "key.pem"
                public = server.root / "verify.pub"
                signed = server.root / "verify.sig"
                # Ephemeral JIT uses the same registered identity without installing its key here.
                if private.is_file():
                    subprocess.run(["openssl", "pkey", "-in", private, "-pubout", "-out", public], check=True)
                modulus = subprocess.check_output(["openssl", "rsa", "-pubin", "-in", public, "-noout", "-modulus"])
                assert bytes.fromhex(modulus.decode().strip().split("=", 1)[1]) == server.public_modulus
                signed.write_bytes(decode(signature))
                subprocess.run(["openssl", "dgst", "-sha256", "-verify", public, "-signature", signed],
                               input=f"{header}.{claims}".encode(), capture_output=True, check=True)
                if request.path in server.rejected_endpoints:
                    self.response(400, {"error": "invalid_client"})
                    return
                self.response(200, {"access_token": "fixture-access-token", "expires_in": 3600})
            case "POST", "/broker/session":
                body = json.loads(incoming)
                assert isinstance(body["ownerName"], str) and body["ownerName"]
                assert {"id", "name", "version", "osDescription"} <= body["agent"].keys()
                assert body["agent"]["id"] == 45 and body["agent"]["name"] == "local-fixture"
                assert body["agent"]["version"] and isinstance(body["agent"]["osDescription"], str)
                assert body["agent"]["osDescription"]
                assert body["brokerSession"] is True and body["useFipsEncryption"] is False
                assert body["sessionId"] == "00000000-0000-0000-0000-000000000000"
                if server.session_errors:
                    self.response(server.session_errors.pop(0))
                    return
                server.runner_version = body["agent"]["version"]
                server.session = RECOVERED_SESSION_ID if server.expired else SESSION_ID
                self.response(200, {"sessionId": server.session})
            case "GET", "/broker/message":
                query = parse_qs(request.query)
                assert set(query) == {"sessionId", "status", "runnerVersion", "os", "architecture", "disableUpdate"}
                assert query["sessionId"] == [server.session]
                assert query["status"] in (["Online"], ["Busy"])
                assert query["runnerVersion"] == [server.runner_version]
                assert query["os"] == ["Linux"] and query["architecture"] == ["X64"]
                assert query["disableUpdate"] == [str(not server.allow_updates).lower()]
                if query["status"] == ["Busy"]:
                    ready = workspace(server.root) / "cancel-ready"
                    if server.cancel == "broker" and ready.exists() and not server.busy_refresh:
                        server.busy_refresh = True
                        self.response(200, {"messageType": "ForceTokenRefresh", "body": "{}"})
                    elif server.cancel == "broker" and ready.exists():
                        self.response(200, {"messageType": "JobCancellation",
                                            "body": json.dumps({"jobId": JOB_ID, "timeout": "00:05:00"})})
                    else:
                        self.response(200, None)
                elif not server.refreshed:
                    server.refreshed = True
                    self.response(401)
                elif not server.retried:
                    server.retried = True
                    self.response(503)
                elif not server.expired:
                    server.expired = True
                    self.response(400, {"errorKind": "RunnerSessionInvalid"})
                elif not server.sent_unknown:
                    server.sent_unknown = True
                    self.response(200, {"messageType": "FutureServerExtension", "body": "{}"})
                elif server.update_offers:
                    update = server.update_offers.pop(0)
                    self.response(200, {"messageType": "RunnerRefresh", "body": json.dumps(update)})
                else:
                    reference = {
                        "runner_request_id": "message-1", "run_service_url": f"{server.origin}/run/ref?ignore=/old#fragment",
                        "should_acknowledge": True, "billing_owner_id": "fixture-owner",
                    }
                    self.response(200, {"messageType": "RunnerJobRequest", "body": json.dumps(reference)})
            case "POST", "/broker/acknowledge":
                query = parse_qs(request.query)
                assert set(query) == {"sessionId", "status", "runnerVersion", "os", "architecture"}
                assert query == {"sessionId": [server.session], "status": ["Online"],
                                 "runnerVersion": [server.runner_version], "os": ["Linux"],
                                 "architecture": ["X64"]}
                assert json.loads(incoming) == {"runnerRequestId": "message-1"}
                if server.acknowledge_not_found:
                    self.response(404, {"source": "actions-broker-listener",
                                        "errorKind": "AcknowledgeJobNotFound",
                                        "message": "fixture request not found"})
                else:
                    self.response(204)
            case "POST", "/run/acquirejob":
                assert not server.acknowledge_not_found, "acknowledge job-not-found must not acquire"
                if server.acquire_errors:
                    self.response(*server.acquire_errors.pop(0))
                    return
                server.latest_progress = []
                assert json.loads(incoming) == {
                    "jobMessageId": "message-1", "runnerOS": "Linux", "billingOwnerId": "fixture-owner"
                }
                steps = successful_steps()
                if server.fail:
                    cleanup = step("cleanup", ("script", 'test ! -v WORKER_LOCAL; touch failure-handler-ran'))
                    cleanup["condition"] = "failure()"
                    steps = [step("fail", ("script", "false | true; touch should-not-run"), ("shell", "bash")), cleanup]
                if server.cancel == "worker-loss":
                    steps = [step("wait", ("script", "touch cancel-ready; exec sleep 3"))]
                elif server.cancel:
                    cleanup = step("cancel_cleanup", ("script", "touch cancellation-handler-ran"))
                    cleanup["condition"] = "cancelled()"
                    steps = [step("wait", ("script", "touch cancel-ready; sleep 60; touch should-not-run")), cleanup]
                if server.container_job:
                    probe_script = 'test "$JOB_CONTAINER" = job-fixture; test "$SERVICE_PORT" = 18080; touch container-probe'
                    if server.container_job == "hooks":
                        probe_script = 'test "$FIXTURE_JOB_STARTED" = yes; ' + probe_script
                    container_probe = step("probe", ("script", probe_script))
                    container_probe["environment"] = mapping(("JOB_CONTAINER", expression("job.container.id")),
                                                             ("SERVICE_PORT", expression("job.services.cache.ports['8080']")))
                    steps = [container_probe]
                if server.container_job == "hooks":
                    registry = step("hook_image", ("args", '"two words"'))
                    registry["reference"] = {"type": 2, "image": "docker://fixture.example/echo:v1"}
                    steps.append(registry)
                features = {"DistributedTask.AllowRunnerContainerHooks": {"value": "true"}} if server.container_job == "hooks" else {}
                verify_script = '''test "$VAR" = one; test "$JOB_VALUE" = fixture;
                    test "$WORKER_LOCAL" = one; test "${PWD##*/}" = "step dir"; touch ran'''
                server.log_bodies = {}
                server.job_log_finalized = False
                endpoints = server.endpoint_override
                if endpoints is None:
                    endpoints = [{"name": "SystemVssConnection", "url": f"{server.origin}/job/",
                                  "data": {"ResultsServiceUrl": f"{server.origin}/unused-results/"},
                                  "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": "fixture-launch-token"}}}]
                self.response(200, {"jobId": JOB_ID, "requestId": 1, "plan": {"planId": PLAN_ID},
                                    "timeline": {"id": TIMELINE_ID}, "jobDisplayName": "protocol fixture", "steps": steps,
                                    "workspace": {"clean": "outputs"} if server.fail else {},
                                    "jobContainer": mapping(("image", "fixture.example/job:v1")) if server.container_job else None,
                                    "jobServiceContainers": mapping(("cache", mapping(("image", "fixture.example/cache:v1"),
                                                                                       ("ports", ["8080"])))) if server.container_job else None,
                                    "environmentVariables": [mapping(("JOB_VALUE", expression("matrix.label")))],
                                    "variables": {**features, "TEST_SECRET": {"value": "fixture-secret", "isSecret": True},
                                                  "system.github.token": {"value": "fixture-repo-token", "isSecret": True},
                                                  "system.github.results_endpoint": {"value": f"{server.origin}/results/"},
                                                  "system.github.launch_endpoint": {"value": server.origin}},
                                    "resources": {"endpoints": endpoints},
                                    "actionsEnvironment": {"name": "preview",
                                                           "url": expression("format('https://example.test/{0}', steps.node.outputs.result)")},
                                    "jobOutputs": mapping(("summary", expression("steps.node.outputs.result")),
                                                          ("omit", expression("format('hidden {0}', secrets.TEST_SECRET)"))),
                                    "contextData": {"github": {"t": 2, "d": [{"k": "repository", "v": "acme/demo"}]},
                                                    "matrix": {"t": 2, "d": [{"k": "label", "v": "fixture"},
                                                                               {"k": "checkScript", "v": verify_script}]}}})
            case "POST", "/job/renewjob":
                assert json.loads(incoming) == {"planId": PLAN_ID, "jobId": JOB_ID}
                if server.renew_errors:
                    self.response(*server.renew_errors.pop(0))
                    return
                self.response(200, {"lockedUntil": "2099-01-01T00:00:00Z"})
            case "POST", path if path == f"/actions/build/{PLAN_ID}/jobs/{JOB_ID}/runnerresolve/actions":
                assert json.loads(incoming) == {"actions": [{"action": "acme/echo", "version": "v1", "path": ""}]}
                resolved = {"tar_url": f"{server.origin}/archive", "authentication": {"token": "fixture-download-token"},
                            "name": "acme/echo", "version": "v1", "resolved_name": "acme/echo", "resolved_sha": "a" * 40}
                if server.package_actions:
                    resolved["package_details"] = {"version": "v1", "manifest_digest": "sha256:" + "a" * 64}
                self.response(200, {"actions": {"acme/echo@v1": resolved}})
            case "GET", "/archive":
                self.response(200, action_archive())
            case "GET", "/update.tar.gz":
                self.response(200, server.update_bodies.pop(0))
            case "POST", path if path == STEP_PROGRESS:
                body = json.loads(incoming)
                assert body["workflow_run_backend_id"] == PLAN_ID and body["workflow_job_run_backend_id"] == JOB_ID
                assert body["change_order"] == len(server.latest_progress) + 1
                [record] = body["steps"]
                if len(server.latest_progress) < 2:
                    assert record["external_id"] == REMOTE_STEP_ID and record["number"] == 4
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", record["started_at"])
                server.latest_progress.append(record)
                self.response(503 if server.reject_progress else 200, {"ok": not server.reject_progress})
            case "POST", path if path == f"{RECEIVER}/GetStepSummarySignedBlobURL":
                assert json.loads(incoming) == {"workflow_job_run_backend_id": JOB_ID,
                                                "workflow_run_backend_id": PLAN_ID, "step_backend_id": REMOTE_STEP_ID}
                self.response(200, {"summary_url": f"{server.origin}/summary-blob?sig=fixture",
                                    "soft_size_limit": 1024, "blob_storage_type": "BLOB_STORAGE_TYPE_AZURE"})
            case "PUT", "/summary-blob":
                assert headers["x-ms-blob-type"] == "BlockBlob"
                assert parse_qs(request.query) == {"sig": ["fixture"]}
                assert incoming == b"Summary mentions *** and ***\n"
                self.response(201)
            case "POST", path if path == f"{RECEIVER}/CreateStepSummaryMetadata":
                metadata = json.loads(incoming)
                assert metadata["workflow_job_run_backend_id"] == JOB_ID and metadata["workflow_run_backend_id"] == PLAN_ID
                assert metadata["step_backend_id"] == REMOTE_STEP_ID and metadata["size"] == len(b"Summary mentions *** and ***\n")
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", metadata["uploaded_at"])
                self.response(200, {"ok": True})
            case "POST", path if path in {f"{RECEIVER}/GetStepLogsSignedBlobURL", f"{RECEIVER}/GetJobLogsSignedBlobURL"}:
                ids = json.loads(incoming)
                assert ids["workflow_job_run_backend_id"] == JOB_ID and ids["workflow_run_backend_id"] == PLAN_ID
                if path.endswith("/GetStepLogsSignedBlobURL"):
                    assert re.fullmatch(r"[0-9a-fA-F-]{36}", ids["step_backend_id"])
                else:
                    assert "step_backend_id" not in ids
                key = ids.get("step_backend_id", "job")
                self.response(200, {"logs_url": f"{server.origin}/log-blob?sig=fixture&key={key}",
                                    "blob_storage_type": "BLOB_STORAGE_TYPE_AZURE"})
            case "PUT", "/log-blob":
                assert headers["x-ms-blob-type"] == "BlockBlob"
                query = parse_qs(request.query)
                assert query["sig"] == ["fixture"]
                key, = query["key"]
                assert key not in server.log_bodies
                assert b"fixture-secret" not in incoming and b"new-private-value" not in incoming
                server.log_bodies[key] = incoming
                if key == REMOTE_STEP_ID:
                    assert incoming == (b"##[group]show redacted ***\nlog mentions *** and ***\n"
                                        b"##[endgroup]\n##[warning]contains ***\n")
                self.response(201)
            case "POST", path if path in {f"{RECEIVER}/CreateStepLogsMetadata", f"{RECEIVER}/CreateJobLogsMetadata"}:
                metadata = json.loads(incoming)
                assert metadata["workflow_job_run_backend_id"] == JOB_ID and metadata["workflow_run_backend_id"] == PLAN_ID
                assert ("step_backend_id" in metadata) == path.endswith("/CreateStepLogsMetadata")
                key = metadata.get("step_backend_id", "job")
                assert metadata["line_count"] == len(server.log_bodies[key].splitlines())
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", metadata["uploaded_at"])
                if key == "job":
                    server.job_log_finalized = True
                self.response(200, {"ok": True})
            case "POST", "/job/completejob":
                body = json.loads(incoming)
                assert body["planId"] == PLAN_ID and body["jobId"] == JOB_ID
                assert body["billingOwnerId"] == "fixture-owner"
                if server.complete_errors:
                    self.response(*server.complete_errors.pop(0))
                    return
                steps = body.get("stepResults", [])
                if server.cancel == "worker-loss":
                    assert body["conclusion"] == "failed" and not steps, body.get("conclusion")
                    self.response(204)
                    return
                if server.container_job != "unhealthy":
                    assert steps[0]["action_name"] == "setup_job" and steps[0]["number"] == 1
                    assert steps[-1]["action_name"] == "complete_job"
                    assert steps[0]["type"] == steps[-1]["type"] == "runner"
                    assert steps[0]["conclusion"] == steps[-1]["conclusion"] == "succeeded"
                    assert steps[0]["external_id"] != steps[-1]["external_id"]
                    assert len({step["number"] for step in steps}) == len(steps)
                    steps = steps[1:-1]
                if server.cancel:
                    assert body["conclusion"] == "canceled"
                    assert [item["conclusion"] for item in steps] == ["canceled", "succeeded"]
                elif server.container_job == "unhealthy":
                    assert body["conclusion"] == "failed"
                    assert [step["action_name"] for step in steps] == ["setup_job", "complete_job"]
                    assert steps[0]["conclusion"] == "failed"
                    assert steps[0]["annotations"] == [{
                        "level": "failure", "message": "service cache failed its Docker health check", "stepNumber": 1,
                    }]
                elif server.container_job:
                    hook_trace = server.root / "hook-trace"
                    assert body["conclusion"] == "succeeded", (
                        body.get("stepResults"), hook_trace.read_text() if hook_trace.is_file() else "")
                    if server.container_job == "hooks":
                        assert steps[0]["action_name"] == "Pre Job Hook" and steps[-1]["action_name"] == "Post Job Hook"
                        assert [item["number"] for item in steps] == [2, 3, 4, 8]
                        assert [item["conclusion"] for item in steps] == ["succeeded"] * 4
                    else:
                        assert [item["conclusion"] for item in steps] == ["succeeded"]
                else:
                    docker_error = workspace(server.root) / "docker-fixture.trace"
                    assert body["conclusion"] == ("failed" if server.fail else "succeeded"), (
                        body.get("stepResults"), docker_error.read_text() if docker_error.exists() else "")
                    assert body["outputs"] == ({} if server.fail else {"summary": {"value": "node-output"}})
                    expected = ["failed", "succeeded"] if server.fail else ["succeeded"] * 12
                    assert [step["conclusion"] for step in steps] == expected, [
                        (step["name"], step.get("type"), step["conclusion"]) for step in steps]
                    if not server.fail:
                        assert [item["name"] for item in steps[:4]] == [
                            "Prepare workspace", "Run fixture one", "Run acme/echo@v1", "Keep this line  ",
                        ]
                        assert [step["type"] for step in steps[8:]] == ["Dockerfile", "composite", "node24", "node24"]
                        assert steps[2]["action_name"] == "acme/echo" and steps[2]["ref"] == "v1"
                        assert body["environmentUrl"] == "https://example.test/node-output"
                        if server.reject_progress:
                            assert [record["status"] for record in server.latest_progress] == [3]
                        else:
                            tracked = [steps[2], *steps[8:]]
                            assert len({item["external_id"] for item in tracked}) == len(tracked)
                            assert [(r["external_id"], r["number"], r["status"]) for r in server.latest_progress] == [
                                (item["external_id"], item["number"], state) for item in tracked for state in (3, 6)
                            ]
                            for record, item in zip(server.latest_progress[1::2], tracked, strict=True):
                                assert record["conclusion"] == 2 and record["completed_at"] == item["completed_at"]
                                assert record["name"] == item["name"]
                                assert record["started_at"] == item["started_at"]
                        assert ("POST", f"{RECEIVER}/CreateStepSummaryMetadata") in server.calls
                        assert steps[2]["completed_log_lines"] == 4
                        assert server.job_log_finalized
                        assert server.log_bodies["job"].count(server.log_bodies[REMOTE_STEP_ID]) == 1
                        assert steps[2]["annotations"] == [{"level": "warning", "message": "contains ***",
                                                            "stepNumber": 4, "path": "example.js", "startLine": 2, "endLine": 2}]
                self.response(204)
            case "DELETE", "/broker/session":
                assert parse_qs(request.query) == {"sessionId": [server.session]}
                self.response(204)
            case "DELETE", "/api/v3/repos/acme/demo/actions/runners/45":
                self.response(204)
            case _:
                raise AssertionError(f"Unexpected request {method} {request.path}")

    def dispatch(self):
        try:
            self.route()
        except Exception as error:
            self.server.errors.append(error)
            self.response(500)

    do_GET = dispatch
    do_POST = dispatch
    do_PUT = dispatch
    do_DELETE = dispatch


def check_action_roots(runner, root):
    # A nested action may use a sibling in its repository, never a file beyond it.
    repository = root / "action-repo"
    nested = repository / "nested"
    nested.mkdir(parents=True)
    (root / "outside.js").write_text("throw Error('unexpected entrypoint');\n")
    (nested / "linked.js").symlink_to(root / "outside.js")
    message = root / "paths-job.json"
    report = root / "paths-result.json"
    action = step(REMOTE_STEP_ID)
    action["reference"] = {"type": 1, "repositoryType": "self", "path": "./nested"}
    message.write_text(json.dumps({"jobId": JOB_ID, "steps": [action]}))
    for path in ("../../outside.js", "linked.js"):
        (nested / "action.yml").write_text(f"name: Nested\nruns:\n  using: node24\n  main: {path}\n")
        child = subprocess.run([runner, "worker", message, repository, report], cwd=root, capture_output=True,
                               timeout=15, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})
        assert child.returncode == 1, child.stderr
        records = json.loads(report.read_text())["stepResults"]
        assert records[1]["conclusion"] == "failed"
        assert [a["message"] for a in records[1]["annotations"]] == ["Node action entrypoint escapes the repository root"]
        report.unlink()


def check_artifact_files(runner, root):
    work = root / "declarations"
    work.mkdir()
    message = work / "job.json"
    report = work / "result.json"

    def invoke(*scripts):
        steps = [step(f"00000000-0000-0000-0000-{i:012d}", ("script", script), ("shell", "bash"))
                 for i, script in enumerate(scripts, 1)]
        message.write_text(json.dumps({"jobId": JOB_ID, "steps": steps,
                                       "variables": {"actions_runner_allow_artifacts_file": {"value": "true"}}}))
        child = subprocess.run([runner, "worker", message, work, report], cwd=work, capture_output=True, timeout=15,
                               text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})
        records = json.loads(report.read_text())["stepResults"]
        report.unlink()
        return child.returncode, records[1:-1]

    # A step can overwrite the snapshot it sees. It cannot inject subjects
    # through that file, or turn the command path into an arbitrary reader.
    code, records = invoke(
        "printf abc > 'file one'\nprintf 'file one\\nfile one\\n' >> \"$GITHUB_ARTIFACTS\"",
        'echo bogus > "$GITHUB_ARTIFACTS_LIST"\nrm "$GITHUB_ARTIFACTS"\nln -s /etc/hosts "$GITHUB_ARTIFACTS"',
        'cp "$GITHUB_ARTIFACTS_LIST" snapshot.json')
    assert code == 0, records
    expected = {"kind": "file", "name": "file one", "digest": "sha256:" + hashlib.sha256(b"abc").hexdigest()}
    assert json.loads((work / "snapshot.json").read_text()) == {"version": 1, "subjects": [expected]}

    for script, error in [
        ('mkfifo pipe\necho pipe > "$GITHUB_ARTIFACTS"', "regular file"),
        ('printf "%1048577s" x > "$GITHUB_ARTIFACTS"', "maximum size"),
        ('printf "oci://image-%04d@sha256:%064d\\n" $(seq 1 1002) > "$GITHUB_ARTIFACTS"', "maximum of 500"),
    ]:
        code, records = invoke(script)
        assert code == 1 and error in records[0]["annotations"][0]["message"], records


def check_masking_failure(runner, root):
    work = root / "masking"
    work.mkdir()
    message = work / "job.json"
    report = work / "result.json"

    def invoke(pattern, script):
        entry = step(REMOTE_STEP_ID, ("script", script), ("shell", "bash"))
        entry["contextName"] = "test"
        job = {"jobId": JOB_ID, "steps": [entry], "mask": [{"type": 2, "value": pattern}],
               "jobOutputs": mapping(("value", expression("steps.test.outputs.value")))}
        message.write_text(json.dumps(job))
        return subprocess.run([runner, "worker", message, work, report], cwd=work, capture_output=True,
                              timeout=15, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})

    # Invalid configuration must stop the job before the first user command.
    invalid = "synthetic-private-pattern["
    child = invoke(invalid, "touch unexpected")
    assert child.returncode and "unsupported job masking pattern" in child.stderr
    assert invalid not in child.stderr + child.stdout
    assert not report.exists() and not (work / "unexpected").exists()

    # Regex and literal matches can overlap each other and cross a UTF-8 prefix.
    child = invoke("[a]ba", "echo '::add-mask::aXY'\necho '::warning::🚀ababaXY end'")
    assert child.returncode == 0, child.stderr
    records = json.loads(report.read_text())["stepResults"]
    assert [a["message"] for a in records[1]["annotations"]] == ["🚀*** end"]
    report.unlink()

    # Exceed the helper's range limit. A failed matcher must withhold even
    # subsequent fields and remove job outputs.
    script = """printf '%070000d\\n' 0
echo '::warning::synthetic-undisclosed-value'
echo 'value=synthetic-undisclosed-value' >> "$GITHUB_OUTPUT"
"""
    child = invoke("[0]", script)
    assert child.returncode == 0 and "suppressing further job output" in child.stderr
    result = report.read_text()
    assert "synthetic-undisclosed-value" not in child.stdout + child.stderr + result
    assert not json.loads(result).get("outputs")


def interrupt_job(runner, root, *, lose_worker):
    """A supervisor can distinguish a lost worker from a listener shutdown."""
    ready = workspace(root) / "cancel-ready"
    assert not ready.exists()
    with subprocess.Popen([runner, "run", "--once"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True) as process:
        try:
            deadline = time.monotonic() + 10
            while not ready.exists() and time.monotonic() < deadline and process.poll() is None:
                time.sleep(0.02)
            assert ready.exists(), "native worker did not start its interruption fixture"
            listener = Path(f"/proc/{process.pid}")
            assert (listener / "exe").readlink() == runner
            # Check actual kernel paths, not argv or a symlink to Runner.Listener.
            children = (listener / f"task/{process.pid}/children").read_text().split()
            workers = [int(pid) for pid in children
                       if Path(f"/proc/{pid}/exe").resolve() == runner.with_name("Runner.Worker")]
            assert len(workers) == 1, workers
            if lose_worker:
                # Only signal our fixture's child. The listener must survive to report failure.
                fd = os.pidfd_open(workers[0])
                try:
                    assert str(workers[0]) in (listener / f"task/{process.pid}/children").read_text().split()
                    signal.pidfd_send_signal(fd, signal.SIGKILL)
                finally:
                    os.close(fd)
            else:
                process.send_signal(signal.SIGTERM)
            output, errors = process.communicate(timeout=12)
        finally:
            if process.poll() is None:
                process.kill()
        expected = "Job failed." if lose_worker else "Job canceled."
        assert process.returncode == 0 and expected in output, errors
    ready.unlink()


def main():
    runner = Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory() as temporary, ProtocolServer(temporary, Fixture) as server:
        root = server.root
        check_action_roots(runner, root)
        check_artifact_files(runner, root)
        check_masking_failure(runner, root)
        fake_bin = root / "bin"
        fake_bin.mkdir()
        docker = fake_bin / "docker"
        docker.write_text('''#!/usr/bin/env python3
import os
from pathlib import Path
import sys

sys.stderr = Path("docker-fixture.trace").open("w")
if sys.argv[1:3] == ["network", "create"]:
    assert sys.argv[-1].startswith("github_network_")
    Path("fixture-network").write_text(sys.argv[-1])
    sys.exit(0)
if sys.argv[1:3] == ["network", "rm"]:
    assert Path("fixture-network").read_text() == sys.argv[-1]
    Path("fixture-network-removed").touch()
    sys.exit(0)
if sys.argv[1] == "pull":
    assert sys.argv[-1] in ["fixture.example/cache:v1", "fixture.example/job:v1"]
    sys.exit(0)
if sys.argv[1] == "create":
    assert "github_network_" in sys.argv[sys.argv.index("--network") + 1]
    if "fixture.example/cache:v1" in sys.argv:
        assert sys.argv[sys.argv.index("--network-alias") + 1] == "cache"
        assert sys.argv[sys.argv.index("-p") + 1] == "8080"
        print("cache-fixture")
    else:
        assert "fixture.example/job:v1" in sys.argv
        print("job-fixture")
    sys.exit(0)
if sys.argv[1] in ["start", "rm"]:
    assert sys.argv[-1] in ["cache-fixture", "job-fixture"]
    sys.exit(0)
if sys.argv[1] == "inspect":
    if sys.argv[-1] == "job-fixture":
        print("PATH=/usr/bin:/bin")
    elif ".State.Status" in sys.argv[3]:
        print("running")
    else:
        print("unhealthy" if Path("unhealthy-service").exists() else "healthy")
    sys.exit(0)
if sys.argv[1] == "port":
    assert sys.argv[2] == "cache-fixture"
    print("8080/tcp -> 0.0.0.0:18080")
    sys.exit(0)
if sys.argv[1] == "exec":
    assert sys.argv[2] == "--workdir"
    arguments = sys.argv[4:]
    forwarded = {}
    while arguments[0] == "-e":
        forwarded[arguments[1]] = os.environ[arguments[1]]
        arguments = arguments[2:]
    assert arguments[0] == "job-fixture" and arguments[1] == "sh"
    assert "GITHUB_OUTPUT" in forwarded
    assert "GITHUB_ARTIFACTS" in forwarded and "GITHUB_ARTIFACTS_LIST" in forwarded
    os.chdir(sys.argv[3])
    os.execvpe(arguments[1], arguments[1:], {**os.environ, **forwarded})
if sys.argv[1] == "build":
    assert sys.argv[2] == "--tag" and sys.argv[3].startswith("rattle-action:")
    assert sys.argv[4] == "--file" and Path(sys.argv[5]).read_text() == "FROM scratch\\n"
    assert Path(sys.argv[6]) == Path(sys.argv[5]).parent
    Path("built-fixture").write_text(sys.argv[3])
    sys.exit(0)
if sys.argv[1:3] == ["image", "rm"]:
    assert sys.argv[3] == Path("built-fixture").read_text()
    Path("docker-image-cleaned").touch()
    sys.exit(0)
assert sys.argv[1:3] == ["run", "--rm"]
arguments = sys.argv[3:]
mounts = []
environment = {}
entrypoint = None
while arguments[0].startswith("-"):
    option, value = arguments[:2]
    arguments = arguments[2:]
    if option == "--mount":
        mounts.append(value)
    elif option == "-e":
        key, separator, item = value.partition("=")
        environment[key] = item if separator else os.environ[key]
    elif option == "--workdir":
        assert value == "/github/workspace"
    else:
        assert option == "--entrypoint"
        entrypoint = value
assert mounts[0].endswith("dst=/github/workspace")
assert environment["ACTIONS_RUNTIME_TOKEN"] == "fixture-launch-token"
assert environment["GITHUB_WORKSPACE"] == "/github/workspace"
assert environment["JOB_VALUE"] == "fixture" and environment["VAR"] == "one"
assert environment["RUNNER_OS"] == "Linux"
if arguments[0].startswith("rattle-action:"):
    assert arguments == [Path("built-fixture").read_text(), "fixture greeting"]
    assert environment["MANIFEST_VALUE"] == environment["INPUT_GREETING"] == "fixture greeting"
    if entrypoint == "/post":
        assert environment["STATE_saved"] == "dockerfile-state"
        Path("docker-post-ran").touch()
        sys.exit(0)
    assert entrypoint == "/main"
    with Path(environment["GITHUB_STATE"]).open("a") as state:
        state.write("saved=dockerfile-state\\n")
    with Path(environment["GITHUB_OUTPUT"]).open("a") as output:
        output.write("result=dockerfile-output\\n")
    sys.exit(0)
assert entrypoint == "/usr/local/bin/fixture"
assert arguments == ["fixture.example/echo:v1", "two words", "plain"]
with Path(environment["GITHUB_OUTPUT"]).open("a") as output:
    output.write("result=docker-output\\n")
''')
        docker.chmod(0o755)
        server.fail = False
        server.cancel = False
        server.container_job = False
        server.refreshed = False
        server.busy_refresh = False
        server.acknowledge_not_found = False
        server.sent_unknown = False
        server.allow_updates = False
        server.update_offers = []
        server.package_actions = False
        server.reject_progress = False
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def run(*arguments, jit_config=None, hook=None, success=True):
            environment = {**os.environ, "ACTIONS_RUNNER_INPUT_TOKEN": "local-fixture-token",
                           "PATH": f"{fake_bin}:{os.environ['PATH']}"}
            if jit_config is not None:
                environment["ACTIONS_RUNNER_INPUT_JITCONFIG"] = jit_config
            else:
                environment.pop("ACTIONS_RUNNER_INPUT_JITCONFIG", None)
            if hook is not None:
                environment["ACTIONS_RUNNER_CONTAINER_HOOKS"] = str(hook)
                environment["ACTIONS_RUNNER_HOOK_JOB_STARTED"] = str(root / "job-started.sh")
                environment["ACTIONS_RUNNER_HOOK_JOB_COMPLETED"] = str(root / "job-completed.sh")
            child = subprocess.run([runner, *arguments], cwd=root, env=environment,
                                   capture_output=True, text=True, timeout=75)
            if server.errors:
                raise AssertionError(child.stdout + child.stderr) from server.errors[0]
            assert (child.returncode == 0) == success, f"{arguments[0]} exited {child.returncode}: {child.stderr}"
            return child.stdout

        try:
            assert "connectivity check passed" in run("check", "--url", f"{server.origin}/acme/demo")
            assert "connectivity check passed" in run("check", "--url", f"{server.origin}/acme/demo",
                                                      "--pat", "fixture-check-pat")
            assert not (root / ".runner-rattle").exists()
            run("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", "local-fixture",
                "--labels", "fixture,FIXTURE", "--disableupdate")
            assert stat.S_IMODE((root / ".runner-rattle").stat().st_mode) == 0o700
            assert stat.S_IMODE((root / ".runner-rattle/key.pem").stat().st_mode) == 0o600
            run("run", "--startuptype", "--once", success=False)
            assert "Job succeeded." in run("run", "--startupType", "service", "--once")
            assert (workspace(root) / "step dir/ran").is_file()
            assert (workspace(root) / "post-ran").is_file()
            assert (workspace(root) / "remote-post-ran").is_file()
            assert (workspace(root) / "docker-post-ran").is_file()
            assert (workspace(root) / "docker-image-cleaned").is_file()
            # Only the typed error in the body signals a missing job. A
            # rejected first lease prevents dispatch and broker refresh.
            (workspace(root) / "step dir/ran").unlink()
            # A successful status without a renewal object cannot start a
            # worker. Retry it on the job endpoint and respect a typed 404.
            server.renew_errors = [(200, None), (401, {"source": "actions-run-service", "statusCode": 404})]
            before = len(server.calls)
            run("run", "--once", success=False)
            rejected = server.calls[before:]
            assert len(oauth_requests(rejected)) == 1
            assert rejected.count(("POST", "/job/renewjob")) == 2
            assert ("POST", "/job/completejob") not in rejected
            assert not (workspace(root) / "step dir/ran").exists()
            # An intermediary's HTTP 404 is retryable. So are an untyped
            # renewal rejection and a completion error for an acquire-only code.
            server.acquire_errors = [(404, {"source": "gateway", "statusCode": 404})]
            server.renew_errors = [(401, {"source": "actions-run-service", "code": 404})]
            server.complete_errors = [(429, {"source": "actions-run-service", "statusCode": 409})]
            before = len(server.calls)
            assert "Job succeeded." in run("run", "--once")
            retried = server.calls[before:]
            assert len(oauth_requests(retried)) == 1
            assert retried.count(("POST", "/run/acquirejob")) == 2
            assert retried.count(("POST", "/job/renewjob")) == 2
            assert retried.count(("POST", "/job/completejob")) == 2
            assert (workspace(root) / "step dir/ran").is_file()
            abandoned = workspace(root).parent / "untracked-output"
            abandoned.mkdir()
            server.fail = True
            assert "Job failed." in run("run", "--once")
            assert not abandoned.exists()
            assert not (workspace(root) / "should-not-run").exists()
            assert (workspace(root) / "failure-handler-ran").is_file()
            assert (workspace(root) / "post-ran").is_file()
            server.fail = False
            server.container_job = True
            assert "Job succeeded." in run("run", "--once")
            assert (workspace(root) / "container-probe").is_file()
            assert (workspace(root) / "fixture-network-removed").is_file()
            (workspace(root) / "container-probe").unlink()
            (workspace(root) / "fixture-network-removed").unlink()
            (workspace(root) / "unhealthy-service").touch()
            server.container_job = "unhealthy"
            assert "Job failed." in run("run", "--once")
            assert not (workspace(root) / "container-probe").exists()
            assert (workspace(root) / "fixture-network-removed").is_file()
            server.container_job = False
            server.cancel = "signal"
            interrupt_job(runner, root, lose_worker=False)
            cancellation_handler = workspace(root) / "cancellation-handler-ran"
            assert cancellation_handler.is_file()
            cancellation_handler.unlink()
            server.cancel = "broker"
            assert "Job canceled." in run("run", "--once")
            assert cancellation_handler.is_file()
            assert not (workspace(root) / "should-not-run").exists()
            if server.errors:
                raise server.errors[0]
            assert server.sent_unknown and server.busy_refresh
            assert len(server.assertions) == 10
            assert server.calls.count(("POST", "/broker/session")) == 9
            assert server.calls.count(("DELETE", "/broker/session")) == 8
            (workspace(root) / "cancel-ready").unlink()
            server.cancel = "worker-loss"
            interrupt_job(runner, root, lose_worker=True)
            (workspace(root) / "unhealthy-service").unlink()
            (workspace(root) / "fixture-network-removed").unlink()
            server.cancel = False
            server.container_job = "hooks"
            (root / "job-started.sh").write_text('printf "FIXTURE_JOB_STARTED=yes\\n" >> "$GITHUB_ENV"\n')
            (root / "job-completed.sh").write_text('touch "$GITHUB_WORKSPACE/host-hook-completed"\n')
            assert "Job succeeded." in run("run", "--once", hook=container_hook_fixture(root))
            assert (root / "hook-trace").read_text().splitlines() == [
                "prepare_job", "run_script_step", "run_container_step", "cleanup_job"]
            assert not (workspace(root) / "fixture-network-removed").exists()
            assert (workspace(root) / "host-hook-completed").is_file()
            server.container_job = False
            # The runner credential is never a substitute for a missing,
            # ambiguous or unusable job connection.
            connection = {"name": "SystemVssConnection", "url": f"{server.origin}/job/",
                          "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": "fixture-launch-token"}}}
            for endpoints in ([], [connection, {**connection, "name": "systemvssconnection"}],
                              [{**connection, "authorization": {**connection["authorization"], "scheme": "Basic"}}],
                              [{**connection, "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": ""}}}]):
                server.endpoint_override = endpoints
                before = len(server.calls)
                run("run", "--once", success=False)
                rejected = server.calls[before:]
                assert rejected.count(("POST", "/run/acquirejob")) == 1
                assert not any(path.endswith(("/renewjob", "/completejob")) for _, path in rejected)
            server.endpoint_override = None
            files = configuration_files(runner, root, server.origin)
            run("remove")
            assert not (root / ".runner-rattle").exists()
            for name, content in files.items():
                (root / name).write_text(json.dumps(content))
                (root / name).chmod(0o600)
            server.cancel = False
            calls = len(server.calls)
            run("run", "--once", success=False)
            assert len(server.calls) == calls and not (root / ".runner-rattle").exists()
            run("migrate")
            assert "Job succeeded." in run("run", "--once")
            assert oauth_requests(server.calls[calls:]) == ["/oauth"]
            run("remove")
            for name, content in files.items():
                assert json.loads((root / name).read_text()) == content
            files[".runner"]["Ephemeral"] = True
            calls = len(server.calls)
            run("run", "--jitconfig", encoded_configuration({**files, "../jit-outside": "invalid"}), success=False)
            assert len(server.calls) == calls and not (root / ".runner-rattle").exists()
            server.acknowledge_not_found = True
            calls = len(server.calls)
            run("run", "--once", jit_config=encoded_configuration(files))
            rejected = server.calls[calls:]
            assert oauth_requests(rejected) == ["/oauth"]
            assert rejected.count(("DELETE", "/broker/session")) == 1
            assert ("POST", "/run/acquirejob") not in rejected
            assert not (root / ".runner-rattle").exists()
            data = files[".credentials"]["Data"]
            data["enableAuthMigrationByDefault"] = "true"
            check_auth_fallback(server, files, run)
            server.acknowledge_not_found = False
            server.package_actions = True
            server.reject_progress = True
            calls = len(server.calls)
            assert "Job succeeded." in run("run", jit_config=encoded_configuration(files))
            assert not (root / ".runner-rattle").exists()
            assert oauth_requests(server.calls[calls:]) == ["/oauth-v2"]
            # Upstream checks for the key, even when the stored string reads "false".
            del data["enableAuthMigrationByDefault"]
            data["EnableAuthMigrationByDefault"] = "false"
            for name, content in files.items():
                (root / name).write_text(json.dumps(content))
                (root / name).chmod(0o400)
            with (root / ".runner").open("rb") as held:
                fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
                calls = len(server.calls)
                run("run", success=False)
                assert len(server.calls) == calls
            assert "Job succeeded." in run("run")
            assert oauth_requests(server.calls[calls:]) == ["/oauth-v2"]
            assert not (root / ".runner-rattle").exists()
            for name, content in files.items():
                assert json.loads((root / name).read_bytes()) == content
                (root / name).unlink()
            valid, not_executable, mismatched, update_version = update_fixture(runner, root)
            server.update_bodies = [valid, not_executable, mismatched, valid]
            server.allow_updates = True
            offer = {"target_version": update_version, "os": "linux", "download_url": f"{server.origin}/update.tar.gz"}
            server.update_offers = [{**offer, "sha256_checksum": "0" * 64},
                                    {**offer, "sha256_checksum": hashlib.sha256(not_executable).hexdigest()},
                                    {**offer, "sha256_checksum": hashlib.sha256(mismatched).hexdigest()},
                                    {**offer, "sha256_checksum": hashlib.sha256(valid).hexdigest()}]
            run("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", "local-fixture",
                "--labels", "fixture,FIXTURE")
            assert "Installed a new version" in run("run", "--once")
            assert os.readlink(root / ".runner-current") == f".runner-releases/{update_version}"
            assert (root / "update-listener-restarted").is_file()
            assert server.calls.count(("GET", "/update.tar.gz")) == 4
            run("remove")
        finally:
            server.shutdown()
            thread.join()
    print("Rattle registration, broker, and worker smoke tests passed.")


if __name__ == "__main__":
    main()
