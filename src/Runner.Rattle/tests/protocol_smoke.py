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
import shlex
import shutil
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

FAILURE_MESSAGES = {
    "decode": "Runner.Worker failed to decode workflow steps.",
    "context": "Runner.Worker failed to decode job contexts.",
    "secret": "Runner.Worker failed to decode job contexts.",
    "workspace": "Runner.Listener failed to prepare the job workspace.",
    "environment": "Runner.Worker failed to evaluate the job environment.",
}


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


def expected_os_description():
    release = Path("/etc/os-release")
    fields = {}
    if release.is_file():
        for line in release.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if len(value) > 1 and value[0] in "'\"" and value[-1] == value[0]:
                value = value[1:-1]
            if key == "PRETTY_NAME" and value:
                return value
            fields[key] = value
    if fields.get("NAME"):
        return " ".join(filter(None, [fields["NAME"], fields.get("VERSION")]))
    return f"Linux {os.uname().release} {os.uname().version}"


def check_session_identity(body):
    host = re.escape(os.uname().nodename.split(".", 1)[0])
    owner = re.fullmatch(rf"{host} \(PID: ([1-9][0-9]*)\)", body["ownerName"])
    assert owner and any(entry.name == owner[1] and entry.is_dir() for entry in Path("/proc").iterdir())
    assert body["agent"]["osDescription"] == expected_os_description()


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


def check_migrated_files(server, files, run):
    # The alternate file has the other audience first. Its own default
    # flag cannot activate the second URL during startup.
    alternate = {"Scheme": "OAuth", "Data": {"clientId": CLIENT_ID,
                 "authorizationUrl": f"{server.origin}/oauth-v2",
                 "authorizationUrlV2": f"{server.origin}/oauth", "EnableAuthMigrationByDefault": "true"}}
    trial = {**files[".runner"], "AgentId": 9007199254740993, "AgentName": "trial",
             "UseV2Flow": True, "IsHostedServer": False, "SkipSessionRecover": True,
             "ServerUrlV2": f"{server.origin}/trial/"}
    trial.pop("GitHubUrl")

    def attempt(settings, credential, expected, *, timeout=75):
        start = len(server.calls)
        config = encoded_configuration({**files, ".credentials_migrated": credential,
                                        ".runner_migrated": settings})
        run("run", "--once", jit_config=config, expected=expected, timeout=timeout)
        assert not (server.root / ".runner-rattle").exists()
        calls = server.calls[start:]
        assert ("POST", "/run/acquirejob") not in calls
        return calls

    assert not attempt({**trial, "DisableUpdate": False}, alternate, 1)
    assert not attempt(trial, "invalid credential record", 1)
    # A successful session must not fall back after an expired poll.
    assert attempt(trial, alternate, 1) == [
        ("POST", "/oauth-v2"), ("POST", "/trial/session"),
        ("GET", "/trial/message"), ("DELETE", "/trial/session")]
    # An invalid client stops session retries immediately. Only a non-hosted
    # broker can consult the original settings and it keeps the same provider.
    server.rejected_endpoints = {"/oauth-v2"}
    assert attempt({**trial, "IsHostedServer": True}, alternate, 1) == [("POST", "/oauth-v2")]
    assert attempt(trial, alternate, 1) == [("POST", "/oauth-v2")] * 2
    server.rejected_endpoints.clear()
    # An unparseable optional setting leaves the original configuration
    # usable. A lowercase scheme is ineligible as the replacement.
    calls = attempt("invalid runner record", {**alternate, "Scheme": "oauth"}, 0)
    assert oauth_requests(calls) == ["/oauth"] and ("POST", "/broker/session") in calls
    # The original file enables migration by key presence even when its
    # serialized value is false. The alternate file supplies both URLs.
    original = files[".credentials"]["Data"]
    original["enableAuthMigrationByDefault"] = "false"
    try:
        calls = attempt(trial, alternate, 1)
        assert oauth_requests(calls) == ["/oauth"] and ("POST", "/trial/session") in calls
    finally:
        del original["enableAuthMigrationByDefault"]
    # AccessDenied is terminal for this target. A hosted runner may
    # neither repeat the denied session nor try the original target.
    server.session_errors = [403]
    assert attempt({**trial, "IsHostedServer": True}, alternate, 1) == [
        ("POST", "/oauth-v2"), ("POST", "/trial/session")]
    assert not server.session_errors
    # A normal registration must use its current audience exactly once
    # more on a challenge. An expired poll ends this isolated trial.
    send = [("POST", "/oauth-v2"), ("POST", "/trial/session")]
    hosted = {**trial, "IsHostedServer": True}
    for challenge in (401, 407):
        server.session_errors = [challenge]
        assert attempt(hosted, alternate, 1) == send * 2 + [
            ("GET", "/trial/message"), ("DELETE", "/trial/session")]
        assert not server.session_errors
    server.session_errors = [401, 401]
    assert attempt(hosted, alternate, 1) == send * 2
    assert not server.session_errors
    # A registration can also be revoked during the refresh itself.
    server.revoke_on_challenge = True
    try:
        server.session_errors = [401]
        assert attempt(hosted, alternate, 1) == send + [("POST", "/oauth-v2")]
        assert not server.session_errors
    finally:
        server.revoke_on_challenge = False
        server.rejected_endpoints.clear()
    # Run the complete three-attempt startup loop with the real 30s waits.
    server.session_errors = [400, 400, 400]
    calls = attempt(trial, alternate, 0, timeout=120)
    assert not server.session_errors
    assert calls[:8] == [("POST", "/oauth-v2"), ("POST", "/trial/session")] * 3 + [
        ("POST", "/oauth-v2"), ("POST", "/broker/session")]
    assert calls.count(("GET", "/broker/message")) == 1
    assert ("GET", "/trial/message") not in calls


def check_auth_fallback(server, files, run):
    config = encoded_configuration(files)

    def attempt(*, success, reject=(), sessions=()):
        server.rejected_endpoints = set(reject)
        server.session_errors = list(sessions)
        server.session_requests = []
        server.token_number = 0
        # Require another token refresh during the first successful poll.
        server.refreshed = not success
        start = len(server.calls)
        run("run", "--once", jit_config=config, success=success)
        calls = server.calls[start:]
        requests = server.session_requests
        server.session_requests = None
        server.token_number = None
        server.current_token = "fixture-access-token"
        assert calls.count(("POST", "/broker/session")) == len(sessions) + int(success) == len(requests)
        if sessions and len(requests) >= 2:
            assert requests[0][1] == requests[1][1]
            if sessions[0] == 403:
                # Forbidden is handled by the outer 30s migration delay.
                assert requests[1][0] - requests[0][0] >= 29
        assert not server.session_errors
        assert ("POST", "/run/acquirejob") not in calls
        assert not (server.root / ".runner-rattle").exists()
        if success:
            assert calls.count(("DELETE", "/broker/session")) == 1
        else:
            assert ("GET", "/broker/message") not in calls
        return oauth_requests(calls)

    # The first challenge refreshes the current provider. The poll then
    # issues an independent challenge and must still use that provider.
    for challenge in (401, 407):
        assert attempt(success=True, sessions=(challenge,)) == ["/oauth-v2"] * 3
    # Only the outer session policy can change the provider. A retry that
    # is also unauthorized exhausts the raw handler's one resend.
    recovered = ["/oauth-v2", "/oauth", "/oauth"]
    assert attempt(success=True, sessions=(401, 401)) == ["/oauth-v2", *recovered]
    assert attempt(success=True, sessions=(403,)) == recovered
    assert attempt(success=True, reject=("/oauth-v2",)) == recovered
    # Never cycle between two failed credentials. During migration, even
    # an initial conflict defers the alternate audience and retries.
    both = ["/oauth-v2", "/oauth"]
    assert attempt(success=False, reject=both) == both
    assert attempt(success=False, sessions=(403, 403)) == both
    assert attempt(success=False, sessions=(403, 401, 401)) == [*both, "/oauth"]
    assert attempt(success=True, sessions=(409,)) == recovered
    # A 500 is transient for the token client. The same signed form must
    # be replayed. A JSON 400 can still contain a usable access token.
    server.token_replies = [(500, "retry"), (400, "json")]
    assert attempt(success=False, sessions=(403, 403)) == ["/oauth-v2", "/oauth-v2", "/oauth"]
    assert not server.token_replies and not server.sdk_replays
    assert server.checked_replays.count(("POST", "/oauth-v2")) == 1
    # Invalid responses must never issue the token carried in their bodies.
    # The fallback endpoint is deliberately unavailable in each case.
    for reply in ((201, "json"), (400, "binary"), (500, "offline")):
        server.token_replies = [reply]
        assert attempt(success=False, reject=("/oauth",)) == both
        assert not server.token_replies
    server.rejected_endpoints.clear()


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


def container_hook_fixture(root, *, registry_token=False, response_mode="valid"):
    path = root / "container-hook.js"
    path.write_text(r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const trace = path.join(__dirname, 'hook-trace');
const responseMode = RESPONSE_MODE;
const servicesOnly = responseMode.startsWith('services-');
const workRoot = path.join(__dirname, '_work');
const hostWorkspace = path.join(workRoot, 'demo', 'demo');
const commandFileKeys = ['GITHUB_OUTPUT', 'GITHUB_STATE', 'GITHUB_PATH', 'GITHUB_ENV',
  'GITHUB_ARTIFACTS', 'GITHUB_ARTIFACTS_LIST', 'GITHUB_STEP_SUMMARY'];
function jobMounts(container) {
  const mounts = container.systemMountVolumes;
  const byTarget = new Map(mounts.map(mount => [mount.targetVolumePath, mount]));
  const hostTemp = byTarget.get('/__w/_temp')?.sourceVolumePath;
  assert(hostTemp && path.basename(hostTemp) === 'report.json.scratch');
  const expected = new Map([
    ['/__w/demo/demo', hostWorkspace],
    ['/__w/_temp', hostTemp],
    ['/github/home', path.join(hostTemp, '_github_home')],
    ['/github/workflow', path.join(hostTemp, '_github_workflow')],
    ['/__w/_tool', path.join(workRoot, '_tool')],
  ]);
  for (const name of ['node24', 'node24_alpine']) {
    const target = '/__e/' + name;
    const source = byTarget.get(target)?.sourceVolumePath;
    if (name === 'node24_alpine' && !source) continue;
    assert(source && source.endsWith('/externals/' + name) && fs.statSync(source).isDirectory(), target);
    expected.set(target, source);
  }
  assert.equal(mounts.length, expected.size);
  for (const [target, source] of expected) {
    const mount = byTarget.get(target);
    assert(mount, 'missing job mount ' + target);
    assert.equal(mount.sourceVolumePath, source);
    assert.equal(mount.readOnly, target.startsWith('/__e/'));
  }
  return mounts;
}
function localPath(value, mounts) {
  if (typeof value !== 'string') return value;
  const mappings = mounts.map(mount => [mount.targetVolumePath, mount.sourceVolumePath])
    .sort((left, right) => right[0].length - left[0].length);
  if (value === '/__w/demo' || value.startsWith('/__w/demo/')) {
    return path.join(workRoot, 'demo') + value.slice('/__w/demo'.length);
  }
  for (const [containerPath, hostPath] of mappings) {
    if (value === containerPath) return hostPath;
    if (value.startsWith(containerPath + '/')) return hostPath + value.slice(containerPath.length);
  }
  return value;
}
function localEnvironment(environment, mounts) {
  const local = {...environment};
  for (const key of ['HOME', 'RUNNER_WORKSPACE', 'GITHUB_WORKSPACE', 'RUNNER_TEMP', 'GITHUB_EVENT_PATH', ...commandFileKeys]) {
    if (local[key]) local[key] = localPath(local[key], mounts);
  }
  if (local.PATH) local.PATH = local.PATH.split(path.delimiter).map(item => localPath(item, mounts)).join(path.delimiter);
  return local;
}
process.on('uncaughtException', error => {
  fs.appendFileSync(trace, String(error) + '\n');
  process.exitCode = 1;
});
const requestPath = fs.readlinkSync('/proc/self/fd/0');
const wire = fs.readFileSync(0, 'utf8');
assert.ok(wire.endsWith('\n') && !/[\r\n]/.test(wire.slice(0, -1)), 'expected a single LF-terminated request');
const input = JSON.parse(wire);
const {command, args, state, responseFile} = input;
const reply = data => fs.writeFileSync(responseFile, JSON.stringify(data));
fs.appendFileSync(trace, command + '\n');
assert.equal(fs.fstatSync(0).mode & 0o777, 0o600);
if (command === 'prepare_job') {
  if (servicesOnly) assert.equal(args.container, null);
  else assert.equal(args.container.image, 'ghcr.io/acme/job:v1');
  assert.equal(args.services.length, 1);
  assert.deepEqual(args.services[0].portMappings, ['8080', '53/udp', '8080/tcp']);
  if (!servicesOnly) assert.deepEqual(args.container.portMappings, ['9090', '88']);
  assert.equal(args.services[0].entryPoint, 'serve');
  assert.deepEqual(args.services[0].entryPointArgs, ['--port', '8080']);
  assert.equal(args.services[0].image, 'ghcr.io.example.com/acme/cache:v1');
  assert.equal(args.services[0].registry, null);
  if (EXPECT_REGISTRY_TOKEN) {
    assert.deepEqual(args.container.registry, {
      username: 'fixture-actor', password: 'fixture-repo-token', serverUrl: 'ghcr.io',
    });
  } else if (!servicesOnly) {
    assert.equal(args.container.registry, null);
  }
  if (args.container) {
    jobMounts(args.container);
    assert.equal(args.container.environmentVariables.HOME, '/github/home');
  }
  for (const mount of args.container?.systemMountVolumes ?? []) {
    assert(!requestPath.startsWith(mount.sourceVolumePath + '/'));
    assert(!responseFile.startsWith(mount.sourceVolumePath + '/'));
  }
  if (args.container?.systemMountVolumes?.length) {
    fs.appendFileSync(trace, 'container-mounts:' + JSON.stringify(args.container.systemMountVolumes) + '\n');
  }
  // Carry exactly this job's mounts, even when another job has already
  // written trace records under the same runner root.
  const response = {state: {phase: 1, mounts: args.container?.systemMountVolumes}, isAlpine: false, context: {
    container: {id: 'job-fixture', network: 'job-network', untrusted: 'container-extra'},
    services: [{id: 'cache-fixture', network: 'service-network', alias: 'other', ports: {'8080': 18080},
      untrusted: 'service-extra'}], untrusted: 'context-extra'
  }};
  if (responseMode === 'missing-isAlpine' || servicesOnly) delete response.isAlpine;
  if (responseMode === 'non-object-state') response.state = ['phase'];
  if (responseMode === 'omitted-container' || servicesOnly) delete response.context.container;
  if (responseMode === 'missing-ports') delete response.context.services[0].ports;
  if (responseMode === 'extra-row') response.context.services.push({id: 'other', ports: {}});
  if (responseMode === 'services-missing') fs.unlinkSync(responseFile);
  else reply(response);
} else if (command === 'run_script_step') {
  assert.equal(state.phase, 1);
  const mounts = jobMounts({systemMountVolumes: state.mounts});
  assert.equal(args.workingDirectory, '/__w/demo/demo');
  const environment = {HOME: '/github/home', ...args.environmentVariables};
  assert.equal(environment.HOME, '/github/home');
  assert.equal(environment.RUNNER_WORKSPACE, '/__w/demo');
  assert.equal(environment.GITHUB_WORKSPACE, '/__w/demo/demo');
  assert.equal(environment.RUNNER_TEMP, '/__w/_temp');
  assert.equal(environment.GITHUB_EVENT_PATH, '/github/workflow/event.json');
  assert.equal(fs.readFileSync(localPath(environment.GITHUB_EVENT_PATH, mounts), 'utf8'), 'fixture-event');
  for (const key of commandFileKeys) {
    assert(path.posix.dirname(environment[key]) === '/__w/_temp/_runner_file_commands');
    const file = localPath(environment[key], mounts);
    assert.equal(path.dirname(file), path.join(localPath('/__w/_temp', mounts), '_runner_file_commands'));
    assert(fs.statSync(file).isFile(), file);
  }
  const entryPointArgs = args.entryPointArgs ?? [];
  assert(Array.isArray(entryPointArgs), entryPointArgs);
  const scriptArgs = [args.entryPoint, ...entryPointArgs];
  assert(scriptArgs.some(argument => typeof argument === 'string' && argument.includes('/__w/_temp/')),
    JSON.stringify(scriptArgs));
  assert(!scriptArgs.some(argument => typeof argument === 'string' && argument.includes(workRoot)),
    'script arguments must use container-visible aliases');
  const projection = Object.fromEntries(['JOB_CONTAINER', 'JOB_NETWORK', 'CONTAINER_EXTRA',
    'SERVICE_ID', 'SERVICE_NETWORK', 'SERVICE_PORT', 'SERVICE_EXTRA', 'JOB_EXTRA', 'FIXTURE_JOB_STARTED']
    .map(key => [key, environment[key] ?? null]));
  fs.appendFileSync(trace, 'context:' + JSON.stringify(projection) + '\n');
  const step = spawnSync(localPath(args.entryPoint, mounts), entryPointArgs.map(argument => localPath(argument, mounts)), {
    cwd: localPath(args.workingDirectory, mounts), stdio: 'inherit',
    env: {...process.env, ...localEnvironment(environment, mounts)},
  });
  if (step.status !== 0) process.exit(step.status || 1);
  reply({state: {phase: 2}});
} else if (command === 'run_container_step') {
  assert.equal(state.phase, servicesOnly ? 1 : 2);
  assert.equal(args.image, 'fixture.example/echo:v1');
  assert.equal(args.workingDirectory, '/github/workspace');
  assert.deepEqual(args.entryPointArgs, ['two words']);
  const volumes = args.systemMountVolumes;
  assert.deepEqual(volumes.map(v => v.targetVolumePath), [
    '/github/runner_temp', '/github/home', '/github/workflow', '/github/file_commands', '/github/workspace',
  ]);
  assert.ok(volumes.every(v => v.readOnly === false && path.isAbsolute(v.sourceVolumePath)));
  const [temp, home, workflow, files] = volumes.map(v => v.sourceVolumePath);
  assert.equal(home, path.join(temp, '_github_home'));
  assert.equal(workflow, path.join(temp, '_github_workflow'));
  assert.equal(files, path.join(temp, '_runner_file_commands'));
  const env = args.environmentVariables;
  assert.equal(env.HOME, '/github/home');
  assert.equal(env.GITHUB_WORKSPACE, '/github/workspace');
  assert.equal(env.RUNNER_TEMP, '/github/runner_temp');
  assert.equal(env.GITHUB_EVENT_PATH, '/github/workflow/event.json');
  assert.equal(fs.readFileSync(path.join(workflow, 'event.json'), 'utf8'), 'fixture-event');
  assert.equal(env.COPY_WORKSPACE, '/github/workspace');
  assert.equal(path.dirname(env.GITHUB_OUTPUT), '/github/file_commands');
  fs.appendFileSync(path.join(files, path.basename(env.GITHUB_OUTPUT)), 'result=hooked\n');
  console.log('::warning file=/github/workspace/action-missing.sh,line=5::action path');
  console.log('::notice file=/__w/demo/demo/action-literal::action only');
  reply({state: {phase: 3}});
} else if (command === 'cleanup_job') {
  fs.appendFileSync(trace, 'cleanup-phase:' + (state?.phase ?? 'none') + '\n');
  if (['missing-ports', 'extra-row'].includes(responseMode)) assert.equal(state.phase, 1);
  else if (['non-object-state', 'missing-isAlpine', 'services-missing'].includes(responseMode)) assert.equal(state, null);
  else if (state == null) assert.equal(responseMode, 'valid');
  else assert.equal(state.phase, 3);
} else {
  throw Error('unexpected hook command');
}
""".replace("EXPECT_REGISTRY_TOKEN", json.dumps(registry_token)).replace(
    "RESPONSE_MODE", json.dumps(response_mode)))
    return path


def inspect_job_fields(root, *, hook):
    initial, body = (workspace(root) / "job-fields.json").read_text().split("\n", 1)
    job = json.loads(body)
    assert initial == "failure" and job["Status"] == "success", (initial, job)
    assert list(job) == ["Status", "Container", "Services"], job
    container, services = job["Container"], job["Services"]
    assert container["extra"] == "retained" and container["network"], container
    assert list(container) == (["extra", "id", "network"] if hook else ["extra", "network", "id"])
    assert container["id"] == "job-fixture"
    assert list(services) == (["other", "CACHE"] if hook else ["other", "CACHE", "db"]), services
    assert services["other"] == {"id": "unchanged"}
    cache = services["CACHE"]
    assert list(cache) == ["id", "ports", "network"], cache
    assert cache["id"] == "cache-fixture" and cache["network"]


def check_container_hook_responses(server, root, run):
    server.container_job = "hooks"
    server.hook_response_failure = False
    version_probes = workspace(root) / "docker-version-probes.jsonl"
    version_probes.unlink(missing_ok=True)
    (root / "job-started.sh").write_text('printf "FIXTURE_JOB_STARTED=yes\\n" >> "$GITHUB_ENV"\n')
    (root / "job-completed.sh").write_text('touch "$GITHUB_WORKSPACE/host-hook-completed"\n')

    def attempt(response_mode, *, success=True, template_case=None):
        server.hook_response_failure = not success
        server.hook_services_only = response_mode.startswith("services-")
        server.template_case = template_case
        (workspace(root) / "job-fields.json").unlink(missing_ok=True)
        trace = root / "hook-trace"
        trace.unlink(missing_ok=True)
        completed = workspace(root) / "host-hook-completed"
        completed.unlink(missing_ok=True)
        probe = workspace(root) / "container-probe"
        probe.unlink(missing_ok=True)
        template_paths = workspace(root) / "template-paths"
        template_paths.unlink(missing_ok=True)
        hook = container_hook_fixture(root, response_mode=response_mode)
        if response_mode == "services-valid":
            # Exercise the operator shell and stdin path with shell metacharacters.
            wrapper = root / "container 'hook'.sh"
            wrapper.write_text("set -eu\nexec node " + shlex.quote(str(hook)) + "\n")
            hook = wrapper
        elif response_mode == "powershell":
            wrapper = root / "container 'hook'.ps1"
            wrapper.write_text('& node (Join-Path $PSScriptRoot "container-hook.js")\nexit $LASTEXITCODE\n')
            hook = wrapper
        # An ordinary one-shot listener exits zero after delivering either job result.
        try:
            output = run("run", "--once", hook=hook)
        except AssertionError as error:
            detail = trace.read_text() if trace.exists() else "hook trace was not created"
            raise AssertionError(f"{error}\ncontainer hook trace:\n{detail}") from error
        lines = trace.read_text().splitlines()
        commands = [line for line in lines if line in {"prepare_job", "run_script_step", "run_container_step", "cleanup_job"}]
        assert commands and commands[0] == "prepare_job", lines
        if success:
            assert "Job succeeded." in output
            assert probe.is_file()
            assert completed.is_file()
            assert "cleanup-phase:3" in lines, lines
            if template_case == "enabled":
                inspect_job_fields(root, hook=True)
            if template_case:
                quoted_workspace = f'"{workspace(root)}"'
                values = template_paths.read_text().splitlines()
                if template_case == "enabled":
                    mount_line = next(line for line in lines if line.startswith("container-mounts:"))
                    mounts = json.loads(mount_line[len("container-mounts:"):])
                    mount = next(mount for mount in mounts
                                 if f'"{mount["sourceVolumePath"]}"' == quoted_workspace)
                    expected = [quoted_workspace, mount["targetVolumePath"], quoted_workspace,
                                quoted_workspace, mount["targetVolumePath"]]
                elif template_case == "disabled":
                    expected = [quoted_workspace, quoted_workspace, quoted_workspace, quoted_workspace, ""]
                elif template_case == "services":
                    expected = [quoted_workspace, quoted_workspace, quoted_workspace, quoted_workspace,
                                str(workspace(root))]
                else:
                    raise AssertionError(f"unknown template case: {template_case}")
                assert values == expected, (template_case, values, expected)
            if server.hook_services_only:
                assert commands == ["prepare_job", "run_container_step", "cleanup_job"], lines
                return
            assert commands == ["prepare_job", "run_script_step", "run_container_step", "cleanup_job"], lines
            projection = json.loads(next(line[len("context:"):] for line in lines if line.startswith("context:")))
            if response_mode == "omitted-container":
                assert projection["JOB_CONTAINER"] in (None, "") and projection["JOB_NETWORK"] in (None, "")
            else:
                assert projection["JOB_CONTAINER"] == "job-fixture"
                assert projection["JOB_NETWORK"] == "job-network"
            assert projection["SERVICE_ID"] == "cache-fixture", projection
            assert projection["SERVICE_NETWORK"] == "service-network"
            assert projection["SERVICE_PORT"] == "18080"
            assert projection["CONTAINER_EXTRA"] in (None, "")
            assert projection["SERVICE_EXTRA"] in (None, "")
            assert projection["JOB_EXTRA"] in (None, "")
            assert projection["FIXTURE_JOB_STARTED"] == "yes"
        else:
            assert "Job failed." in output, response_mode
            assert commands == ["prepare_job", "cleanup_job"], lines
            expected = "1" if response_mode in ("missing-ports", "extra-row") else "none"
            assert f"cleanup-phase:{expected}" in lines, lines
            assert not probe.exists()

    attempt("valid")
    attempt("valid", template_case="disabled")
    attempt("valid", template_case="enabled")
    # The response omits the job container, so the service fields must still
    # be projected through the service alias requested by the job.
    attempt("omitted-container")
    attempt("services-valid", template_case="services")
    if shutil.which("pwsh") or shutil.which("powershell"):
        attempt("powershell")
    for mode in ("missing-isAlpine", "non-object-state", "services-missing", "missing-ports", "extra-row"):
        attempt(mode, success=False)
    server.hook_response_failure = False
    server.hook_services_only = False
    server.template_case = None
    server.container_job = False
    assert not version_probes.exists(), "container hooks must not run Docker version preflight"


def successful_steps():
    prepare = '''
test -z "${ACTIONS_RUNNER_INPUT_JITCONFIG+x}" || exit 5
test -z "${ACTIONS_RUNNER_INPUT_TOKEN+x}${ACTIONS_RUNNER_INPUT_PAT+x}" || exit 5
test -z "${actions_runner_input_WindowsLogonPassword+x}${ACTIONS_runner_INPUT_blank+x}" || exit 5
test -z "${Actions_Runner_Explicitly_Unrelated-}" && exit 5
if [ "${VERIFY_IMPORTED_ENV-}" = yes ]; then
    test -z "${CLEARED_BY_DOT_ENV+x}" || exit 5
    test "$LITERAL_DOT_ENV" = ' value=a ' || exit 5
fi
if env | grep -i '^ACTIONS_RUNNER_INPUT_' >/dev/null; then exit 5; fi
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
    verify["environment"] = mapping(
        ({"type": 4}, mapping(("WORKER_LOCAL", expression("steps.prepare.outputs.value")))),
        ({"type": 4}, expression("""fromJSON('{"INSERTED":"from-expression"}')""")),
    )
    first = step("prepare", ("script", 'test "$GITHUB_ACTIONS" = true\ntest "$CI" = custom\n' + prepare))
    first["environment"] = mapping(("GITHUB_ACTIONS", "false"), ("CI", "custom"))
    first.update(displayName="Prepare workspace", displayNameToken={"type": 0, "lit": "lower priority"})
    return [first, action, remote, composite, container, dockerfile, python, verify]


def action_archive(token):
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
const link = require('node:path').join(__dirname, 'nested', 'manifest');
if (require('node:fs').readlinkSync(link) !== '../action.yml') process.exit(11);
if (!require('node:fs').readFileSync(link, 'utf8').startsWith('name: Downloaded')) process.exit(12);
// A long preamble must not suppress commands later in the same stream.
// Use an ignored command property to keep the expected uploaded log small.
console.log('::set-output name=preamble,ignored=' + 'x'.repeat(8 * 1024 * 1024) + '::ignored');
console.log('::set-output name=result::archive-output');
console.log('::add-mask::new-private-value');
console.log('::group::show redacted new-private-value');
console.log('log mentions fixture-secret and new-private-value and ARCHIVE_TOKEN and BASIC_CREDENTIAL');
console.log('::endgroup::');
console.log('::debug::debug disabled');
require('node:fs').appendFileSync(process.env.GITHUB_STEP_SUMMARY, 'Summary mentions fixture-secret and new-private-value\\n');
console.log('::warning file=example.js,line=2::contains new-private-value');""",
        "post.js": "require('node:fs').writeFileSync('remote-post-ran', 'yes');",
    }
    encoded = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    files["main.js"] = files["main.js"].replace("ARCHIVE_TOKEN", token).replace("BASIC_CREDENTIAL", encoded)
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as archive:
        directory = tarfile.TarInfo("action-root")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o755
        archive.addfile(directory)
        # Mirror the relative data links carried by actions/setup-python.
        # Resolve against the entire archive, including later entries.
        link = tarfile.TarInfo("action-root/nested/manifest")
        link.type = tarfile.SYMTYPE
        link.linkname = "../action.yml"
        archive.addfile(link)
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
        self.assertion_algorithm = "PS256"
        self.rejected_endpoints = set()
        self.revoke_on_challenge = False
        self.token_replies = []
        self.session_errors = []
        self.session_requests = None
        self.binary_session = False
        self.raw_polls = []
        self.token_number = None
        self.current_token = "fixture-access-token"
        self.acquire_errors = []
        self.renew_errors = []
        self.fallback_download = False
        self.resolution_errors = []
        self.archive_errors = []
        self.archive_retries = []
        self.endpoint_override = None
        self.complete_errors = []
        self.retried = False
        self.sdk_replays = {}
        self.checked_replays = []
        self.expired = False
        self.registration_groups = None
        self.registration_matches = []
        self.registration_response_name = None
        self.registration_group_lookups = []
        self.registration_name_lookups = []
        self.registration_mutations = []


class Fixture(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def response(self, status, value=None, *, retry_after=None, host_offline=False):
        self.send_response(status)
        if host_offline:
            self.send_header("X-vSs-HostOfflineError", "1")
        if retry_after is not None:
            self.send_header("Retry-After", retry_after)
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
        query = parse_qs(request.query)
        incoming = self.rfile.read(int(headers.get("Content-Length", "0")))
        # An SDK replay must keep the exact URL, body and credential.
        # The worker can report progress while the listener polls the broker.
        key = (method, request.path)
        if key in server.sdk_replays:
            expected = server.sdk_replays.pop(key)
            assert headers.get_all("X-Is-Retry") == ["1"]
            assert (self.path, incoming, headers.get("Authorization")) == expected
            server.checked_replays.append(key)
        elif request.path != "/_CodeLoad/archive":
            assert "X-Is-Retry" not in headers

        def expect_replay():
            server.sdk_replays[key] = (self.path, incoming, headers.get("Authorization"))

        registered_routes = {
            "/api/v3/repos/acme/demo/actions/runner-groups",
            "/api/v3/actions/runner-registration",
            "/api/v3/actions/runners/register",
            "/api/v3/repos/acme/demo/actions/runners/45",
        }
        server.calls.append((method, request.path))
        if request.path in registered_routes:
            assert headers["Authorization"] == "RemoteAuth local-fixture-token"
        elif method == "GET" and request.path == "/api/v3/repos/acme/demo/actions/runners" and query.get("name"):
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
            assert not server.fallback_download and "X-Is-Retry" not in headers
            expected = base64.b64encode(b"x-access-token:fixture-download-token").decode()
            assert headers["Authorization"] == f"Basic {expected}"
        elif request.path == "/_CodeLoad/archive":
            assert server.fallback_download
            assert headers["Authorization"] == "Bearer fixture-repo-token"
            server.archive_retries.append(headers.get("X-Is-Retry"))
        elif request.path not in {"/oauth", "/oauth-v2"}:
            assert headers["Authorization"] == "Bearer " + server.current_token

        match method, request.path:
            case "GET", "/api/v3/rate_limit":
                self.response(200, {})
            case "GET", "/api/v3/repos/acme/demo/actions/runners" if query.get("name"):
                assert query["name"] == ["local-fixture"]
                server.registration_name_lookups.append((self.path, headers["Authorization"]))
                self.response(200, {"runners": server.registration_matches})
            case "GET", "/api/v3/repos/acme/demo/actions/runners":
                self.response(200, {})
            case "POST", "/api/v3/actions/runner-registration":
                assert json.loads(incoming) == {"url": f"{server.origin}/acme/demo", "runner_event": "register"}
                self.response(200, {"use_v2_flow": True})
            case "GET", "/api/v3/repos/acme/demo/actions/runner-groups":
                server.registration_group_lookups.append((self.path, headers["Authorization"]))
                groups = server.registration_groups
                if groups is None:
                    groups = [{"id": 13, "name": "Default", "default": True, "is_hosted": False}]
                self.response(200, {"runner_groups": groups})
            case "POST", "/api/v3/actions/runners/register":
                body = json.loads(incoming)
                assert body["url"] == f"{server.origin}/acme/demo"
                assert isinstance(body["group_id"], int) and body["name"].casefold() == "local-fixture"
                server.registration_mutations.append(body)
                assert body["updates_disabled"] is (not server.allow_updates) and body["ephemeral"] is False
                assert body["labels"] == [
                    {"id": 0, "name": name, "type": kind} for name, kind in [
                        ("self-hosted", "system"), ("Linux", "system"), ("X64", "system"),
                        ("fixture", "user"), ("linux", "user"), ("Été", "user"), (" leading", "user"),
                    ]
                ]
                pattern = r"<RSAKeyValue><Modulus>([^<]+)</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>"
                modulus = re.fullmatch(pattern, body["public_key"])
                assert modulus and len(base64.b64decode(modulus[1])) == 256
                server.public_modulus = base64.b64decode(modulus[1])
                authorization = {"authorization_url": f"{server.origin}/oauth", "client_id": CLIENT_ID,
                                 "server_url": f"{server.origin}/broker/"}
                if server.allow_updates:
                    authorization["legacy_authorization_url"] = authorization["authorization_url"]
                    authorization["authorization_url"] = f"{server.origin}/oauth-v2"
                response_name = server.registration_response_name or body["name"]
                self.response(201, {"id": body.get("runner_id", 45), "name": response_name,
                                    "authorization": authorization})
            case "POST", "/oauth" | "/oauth-v2":
                assert headers["Accept"] == "application/json"
                assert headers["Content-Type"] == "application/x-www-form-urlencoded"
                form = parse_qs(incoming.decode())
                assert form["grant_type"] == ["client_credentials"]
                assert form["client_assertion_type"] == ["urn:ietf:params:oauth:client-assertion-type:jwt-bearer"]
                header, claims, signature = form["client_assertion"][0].split(".")
                decode = lambda text: base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
                assert json.loads(decode(header)) == {"alg": server.assertion_algorithm, "typ": "JWT"}
                payload = json.loads(decode(claims))
                assert payload["iss"] == CLIENT_ID and payload["sub"] == CLIENT_ID
                assert payload["aud"] == f"{server.origin}{request.path}"
                assert payload["nbf"] <= time.time() < payload["exp"]
                assert (payload["jti"] in server.assertions) == ("X-Is-Retry" in headers)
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
                options = ["-sigopt", "rsa_padding_mode:pkcs1"]
                if server.assertion_algorithm == "PS256":
                    options = ["-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:32",
                               "-sigopt", "rsa_mgf1_md:sha256"]
                subprocess.run(["openssl", "dgst", "-sha256", "-verify", public, *options, "-signature", signed],
                               input=f"{header}.{claims}".encode(), capture_output=True, check=True)
                if request.path in server.rejected_endpoints:
                    self.response(400, {"error": "invalid_client"})
                    return
                if server.token_number is not None:
                    server.token_number += 1
                    server.current_token = f"fixture-access-token-{server.token_number}"
                token = {"access_token": server.current_token, "expires_in": 3600}
                if server.token_replies:
                    status, kind = server.token_replies.pop(0)
                    if kind == "retry":
                        expect_replay()
                    self.response(status, json.dumps(token).encode() if kind == "binary" else token,
                                  retry_after="10", host_offline=kind == "offline")
                else:
                    self.response(200, token)
            case "POST", "/trial/session":
                body = json.loads(incoming)
                assert body["agent"]["id"] == 9007199254740993 and body["agent"]["name"] == "trial"
                if server.session_errors:
                    if server.revoke_on_challenge:
                        server.rejected_endpoints.add("/oauth-v2")
                    self.response(server.session_errors.pop(0))
                else:
                    self.response(200, {"sessionId": SESSION_ID})
            case "GET", "/trial/message":
                assert parse_qs(request.query)["sessionId"] == [SESSION_ID]
                self.response(400, {"source": "actions-broker-listener", "errorKind": "RunnerSessionInvalid"})
            case "DELETE", "/trial/session":
                assert parse_qs(request.query) == {"sessionId": [SESSION_ID]}
                self.response(204)
            case "POST", "/broker/session":
                if server.session_requests is not None:
                    server.session_requests.append((time.monotonic(), incoming))
                body = json.loads(incoming)
                check_session_identity(body)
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
                server.session = getattr(server, "force_session", None) or (RECOVERED_SESSION_ID if server.expired else SESSION_ID)
                session = {"sessionId": server.session}
                self.response(200, json.dumps(session).encode() if server.binary_session else session)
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
                    if server.cancel == "shutdown" and ready.exists():
                        self.response(200, {"messageType": "RunnerShutdown", "body": "{}"})
                    elif server.cancel == "broker" and ready.exists() and not server.busy_refresh:
                        server.busy_refresh = True
                        self.response(200, {"messageType": "ForceTokenRefresh", "body": "{}"})
                    elif server.cancel == "broker" and ready.exists():
                        self.response(200, {"messageType": "JobCancellation",
                                            "body": json.dumps({"jobId": JOB_ID, "timeout": "00:05:00"})})
                    else:
                        self.response(200, None)
                elif server.raw_polls:
                    media, body, known_length = server.raw_polls.pop(0)
                    self.send_response(200)
                    if media is not None:
                        self.send_header("Content-Type", media)
                    if known_length:
                        self.send_header("Content-Length", str(len(body)))
                    else:
                        self.send_header("Connection", "close")
                        self.close_connection = True
                    self.end_headers()
                    self.wfile.write(body)
                elif getattr(server, "poll_failure", None):
                    status, body = server.poll_failure
                    server.poll_failure = getattr(server, "poll_followup", None)
                    server.poll_followup = None
                    self.response(status, body, host_offline=status == 503)
                elif server.controls:
                    self.response(200, {"messageType": server.controls.pop(0),
                                        "body": json.dumps({"reason": "fixture-untrusted-sentinel"})})
                elif not server.refreshed:
                    server.refreshed = True
                    self.response(401)
                elif not server.retried:
                    server.retried = True
                    expect_replay()
                    self.response(503, retry_after="10")
                elif not server.expired:
                    server.expired = True
                    self.response(400, {"source": "actions-broker-listener", "errorKind": "RunnerSessionInvalid"})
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
                    self.response(409, {"source": "actions-broker-listener",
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
                server.latest_progress_requests = []
                assert json.loads(incoming) == {
                    "jobMessageId": "message-1", "runnerOS": "Linux", "billingOwnerId": "fixture-owner"
                }
                steps = successful_steps()
                if getattr(server, "workspace_case", None):
                    steps = [step("workspace-probe", ("script", getattr(server, "workspace_probe", "touch workspace-case-ran")),
                                  ("shell", "bash"))]
                elif server.fail:
                    cleanup = step("cleanup", ("script", 'test ! -v WORKER_LOCAL; touch failure-handler-ran'))
                    cleanup["condition"] = "failure()"
                    steps = [step("fail", ("script", "false | true; touch should-not-run"), ("shell", "bash")), cleanup]
                if server.cancel == "worker-loss":
                    steps = [step("wait", ("script", "touch cancel-ready; exec sleep 3"))]
                elif server.cancel:
                    cleanup = step("cancel_cleanup", ("script", "touch cancellation-handler-ran"))
                    cleanup["condition"] = "cancelled()"
                    steps = [step("wait", ("script", "touch cancel-ready; sleep 60; touch should-not-run")), cleanup]
                inspect_fields = (getattr(server, "template_case", None) == "enabled" or
                                  getattr(server, "service_case", None) == "mixed-healthy")
                if server.container_job:
                    probe_script = "touch container-probe"
                    if getattr(server, "docker_version_case", None):
                        probe_script = "touch docker-version-case-ran"
                    template_case = getattr(server, "template_case", None)
                    if server.container_job == "hooks":
                        probe_script = ('test "$FIXTURE_JOB_STARTED" = yes; '
                                        'echo "::warning file=/__w/demo/demo/missing.sh,line=3::job path"; '
                                        + probe_script)
                        if getattr(server, "hook_services_only", False):
                            probe_script = ('test "$SERVICE_ID" = cache-fixture; test "$SERVICE_PORT" = 18080; '
                                            'test "$SERVICE_NETWORK" = service-network; ' + probe_script)
                    if template_case:
                        probe_script += (
                            " ; printf '%s\\n' '{0}' '{1}' '{2}' "
                            '"$TEMPLATE_STEP_ENV" "$TEMPLATE_HOST_CONTEXT" > template-paths'
                        )
                    if getattr(server, "service_case", None):
                        probe_script = (
                            'test "$SERVICE_CACHE_ID" = cache-fixture; '
                            'test "$SERVICE_CACHE_PORT" = 28080; '
                            'test -z "${SERVICE_CACHE_WORD:-}"; '
                            'test -z "${SERVICE_CACHE_NOHOST:-}"; '
                            'test "$SERVICE_DB_ID" = db-fixture; '
                            'test "$SERVICE_DB_PORT" = 38080; '
                            'touch service-case-step-ran')
                    if inspect_fields:
                        probe_script += """; printf '%s\\n%s' "$SETUP_STATUS" "$JOB_FIELDS" > job-fields.json"""
                    if template_case:
                        script_input = expression(
                            "format('" + probe_script.replace("'", "''") + "', "
                            "github.template.lower['host-workspace'], "
                            "github.template.mixed['Host-Workspace'], "
                            "github.template.items[0].path)")
                    else:
                        script_input = probe_script
                    container_probe = step("probe", ("script", script_input))
                    if getattr(server, "service_case", None):
                        container_probe["environment"] = mapping(
                            ("SERVICE_CACHE_ID", expression("job.services.cache.id")),
                            ("SERVICE_CACHE_PORT", expression("job.services.cache.ports['8080']")),
                            ("SERVICE_CACHE_WORD", expression("job.services.cache.ports['http']")),
                            ("SERVICE_CACHE_NOHOST", expression("job.services.cache.ports['9099']")),
                            ("SERVICE_DB_ID", expression("job.services.db.id")),
                            ("SERVICE_DB_PORT", expression("job.services.db.ports['8080']")))
                    else:
                        probe_environment = [("JOB_CONTAINER", expression("job.container.id")),
                                             ("JOB_NETWORK", expression("job.container.network")),
                                             ("CONTAINER_EXTRA", expression("job.container.untrusted")),
                                             ("JOB_EXTRA", expression("job.untrusted")),
                                             ("SERVICE_ID", expression("job.services.cache.id")),
                                             ("SERVICE_NETWORK", expression("job.services.cache.network")),
                                             ("SERVICE_PORT", expression("job.services.cache.ports['8080']")),
                                             ("SERVICE_EXTRA", expression("job.services.cache.untrusted"))]
                        if template_case:
                            probe_environment.extend([
                                ("TEMPLATE_STEP_ENV", expression("github.template.mixed['Host-Workspace']")),
                                ("TEMPLATE_HOST_CONTEXT", expression("github['host-workspace']")),
                            ])
                        container_probe["environment"] = mapping(*probe_environment)
                    if inspect_fields:
                        container_probe["environment"]["map"].append(
                            {"key": "JOB_FIELDS", "value": expression("toJSON(job)")})
                    steps = [container_probe]
                    if getattr(server, "service_case", "") in {"empty-first", "mixed-healthy"}:
                        # A container uses the first inspected PATH, bypassing both
                        # host overrides and the host prefix deduplication rule.
                        write = step("addpath", ("script", 'echo /usr/bin >> "$GITHUB_PATH"'))
                        expected_path = "/usr/bin" if server.service_case == "empty-first" else "/usr/bin:/usr/bin:/bin"
                        read = step("readpath", ("script", f'test "$PATH" = "{expected_path}"'))
                        read["environment"] = mapping(("PATH", "/step-path:/usr/bin:/bin"))
                        steps.extend([write, read])
                if server.container_job == "hooks":
                    registry = step("hook_image", ("args", '"two words"'))
                    registry["reference"] = {"type": 2, "image": "docker://fixture.example/echo:v1"}
                    registry["environment"] = mapping(("COPY_WORKSPACE", expression("github.workspace")))
                    steps.append(registry)
                features = {"DistributedTask.AllowRunnerContainerHooks": {"value": "true"}} if server.container_job == "hooks" else {}
                if getattr(server, "service_case", "") in {"empty-first", "mixed-healthy"}:
                    features["PaTh"] = {"value": "/host-path"}
                job_image, cache_image = "fixture.example/job:v1", "fixture.example/cache:v1"
                if server.container_job == "hooks":
                    job_image, cache_image = "docker://ghcr.io/acme/job:v1", "docker://ghcr.io.example.com/acme/cache:v1"
                    features["actions_service_container_command"] = {"value": " TrUe "}
                    features["DistributedTask.EnhancedAnnotations"] = {"value": "true"}
                elif server.container_job == "registry":
                    job_image, cache_image = "containers.pkg.github.com/acme/job:v1", "ghcr.io.example.com/acme/cache:v1"
                template_case = getattr(server, "template_case", None)
                if template_case:
                    features["DistributedTask.UseContainerPathForTemplate"] = {
                        "value": "false" if template_case == "disabled" else "true"
                    }
                verify_script = '''test "$VAR" = one; test "$JOB_VALUE" = fixture;
                    test "$WORKER_LOCAL" = one; test "$INSERTED" = from-expression
                    test "${PWD##*/}" = "step dir"; touch ran'''
                variables = [mapping(("JOB_VALUE", expression("matrix.label")))]
                extra_context = {}
                if inspect_fields:
                    # Job setup sees the supplied status. Before the first step
                    # the runner overwrites it, keeping spelling and order.
                    variables.append(mapping(("SETUP_STATUS", expression("job.status"))))
                    extra_context["job"] = {"t": 2, "d": [
                        {"k": "Status", "v": "failure"},
                        {"k": "Container", "v": {"t": 2, "d": [{"k": "extra", "v": "retained"}]}},
                        {"k": "Services", "v": {"t": 2, "d": [
                            {"k": "other", "v": {"t": 2, "d": [{"k": "id", "v": "unchanged"}]}},
                            {"k": "CACHE", "v": {"t": 2, "d": [{"k": "stale", "v": True}]}}
                        ]}}
                    ]}
                repository = getattr(server, "workspace_repository", "acme/demo")
                github = {"t": 2, "d": [{"k": "repository", "v": repository}, {"k": "actor", "v": "fixture-actor"}]}
                if template_case:
                    quoted_workspace = f'"{workspace(server.root)}"'
                    github["d"].append({"k": "template", "v": {"t": 2, "d": [
                        {"k": "lower", "v": {"t": 2, "d": [
                            {"k": "host-workspace", "v": quoted_workspace}]}},
                        {"k": "mixed", "v": {"t": 2, "d": [
                            {"k": "Host-Workspace", "v": quoted_workspace}]}},
                        {"k": "items", "v": {"t": 1, "a": [
                            {"t": 2, "d": [{"k": "path", "v": quoted_workspace}]}]}},
                    ]}})
                if server.container_job or any(step.get("reference", {}).get("image") == "docker://fixture.example/echo:v1"
                                               for step in steps):
                    github["d"].append({"k": "event", "v": "fixture-event"})
                initial_token = "fixture-repo-token"
                if server.fallback_download:
                    initial_token = "fixture-seed-token"
                    github["d"].append({"k": "token", "v": "fixture-repo-token"})
                    features["actions_use_bearer_token_for_codeload"] = {"value": "true"}
                secret_flag = "True" if server.quoted_enums else True
                if server.preflight == "decode":
                    steps = [{"type": "fixture-untrusted-sentinel"}]
                elif server.preflight == "context":
                    github = {"t": 2, "d": [{"k": "fixture-untrusted-sentinel", "v": {"t": 87}}]}
                elif server.preflight == "secret":
                    secret_flag = "fixture-untrusted-sentinel"
                elif server.preflight == "workspace":
                    github["d"][0]["v"] = "fixture-untrusted-sentinel/../demo"
                elif server.preflight == "environment":
                    variables = [mapping(("TEST", {"type": 93, "value": "fixture-untrusted-sentinel"}))]
                elif server.preflight == "file":
                    github["d"].extend([{"k": "ref_protected", "v": True}, {"k": "run_number", "v": 10},
                                        {"k": "head_ref", "v": {"t": 2}}, {"k": "base_ref", "v": {"t": 1}},
                                        {"k": "retention_days", "v": None}])
                    broken = step("broken", ("script", '''set -e
                        printf 'valid=42\nfixture-untrusted-sentinel\nignored=bad\n' >> "$GITHUB_OUTPUT"
                        printf 'PREFIX=kept\nfixture-untrusted-sentinel\n' >> "$GITHUB_ENV"
                        mkdir -p "$RUNNER_TEMP/file-bin"
                        printf '%s\n' "$RUNNER_TEMP/file-bin" >> "$GITHUB_PATH"
                    '''))
                    verify = step("independent", ("script", '''set -e
                        test "$PREFIX" = kept
                        test "${PATH%%:*}" = "$RUNNER_TEMP/file-bin"
                        test "$GITHUB_ACTOR" = fixture-actor
                        test "$GITHUB_REF_PROTECTED" = true
                        test -z "${GITHUB_RUN_NUMBER+x}${GITHUB_HEAD_REF+x}${GITHUB_BASE_REF+x}${GITHUB_RETENTION_DAYS+x}"
                        touch file-processing-continued
                    '''))
                    verify["condition"] = "failure() && steps.broken.outputs.valid == '42' && !steps.broken.outputs.ignored"
                    steps = [broken, verify]
                if server.quoted_enums:
                    for item in steps:
                        item["type"] = str(item["type"])
                        item["reference"]["type"] = str(item["reference"]["type"])
                        item["enabled"] = "True"
                        item["background"] = "false"
                server.log_bodies = {}
                server.job_log_finalized = False
                endpoints = server.endpoint_override
                if endpoints is None:
                    endpoints = [{"name": "SystemVssConnection", "url": f"{server.origin}/job/",
                                  "data": {"ResultsServiceUrl": f"{server.origin}/unused-results/"},
                                  "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": "fixture-launch-token"}}}]
                resources = {"endpoints": endpoints}
                containers = {}
                job_ports = ["9090", "88", "9090"]
                service_ports = ["8080", "53/udp", "8080", "8080/tcp", "53/udp"]
                if server.container_job == "registry":
                    # The SDK resolves a StringToken and a null services token
                    # from Resources.Containers before starting the worker.
                    containers = {"jobContainer": {"type": 0, "lit": "agent", "file": 1},
                                  "jobServiceContainers": {"type": 7, "line": 3},
                                  "jobSidecarContainers": {"cache": "redis"}}
                    resources["containers"] = [
                        {"alias": "Agent", "properties": {"image": job_image, "ports": job_ports}},
                        {"alias": "REDIS", "properties": {"image": cache_image, "ports": service_ports}},
                    ]
                elif server.container_job:
                    # A sequence-item expression contributes its elements in place.
                    # Repeated ports are still deduplicated by first occurrence.
                    job_ports = {"type": 1, "seq": [expression("fromJSON('[]')"),
                                                   expression("fromJSON('[\"9090\", \"88\"]')"), "9090"]}
                    service_ports = {"type": 1, "seq": ["8080", expression("fromJSON('[\"53/udp\", \"8080\"]')"),
                                                       "8080/tcp", "53/udp"]}
                    containers = {"jobContainer": mapping(("image", job_image), ("ports", job_ports)),
                                  "jobServiceContainers": mapping(("cache", mapping(("image", cache_image),
                                                                                   ("ports", service_ports))))}
                    if server.container_job == "hooks":
                        containers["jobServiceContainers"] = mapping(
                            ("disabled", "docker://"), ("cache", mapping(("image", cache_image),
                             ("ports", service_ports), ("entrypoint", "serve"), ("command", "--port 8080"))))
                    if getattr(server, "service_case", None):
                        containers["jobServiceContainers"] = mapping(
                            ("disabled", ""),
                            ("cache", mapping(("image", "docker://" + cache_image), ("ports", service_ports),
                                              ("entrypoint", "serve"), ("command", "--port 8080"))),
                            ("db", mapping(("image", cache_image), ("ports", service_ports))))
                    if getattr(server, "hook_services_only", False):
                        del containers["jobContainer"]
                workspace_data = {}
                workspace_clean = getattr(server, "workspace_clean", None)
                if getattr(server, "workspace_case", None) and workspace_clean:
                    workspace_data = {"clean": workspace_clean}
                elif server.fail:
                    workspace_data = {"clean": "outputs"}
                self.response(200, {"messageType": "rUnNeRjObReQuEsT",
                                    "billingOwnerId": "job-specific-owner",
                                    "jobId": JOB_ID, "requestId": 1, "plan": {"planId": PLAN_ID},
                                    "timeline": {"id": TIMELINE_ID}, "jobDisplayName": "protocol fixture", "steps": steps,
                                    "workspace": workspace_data,
                                    **containers,
                                    "environmentVariables": variables,
                                    "variables": {**features, "TEST_SECRET": {"value": "fixture-secret", "isSecret": secret_flag},
                                                  "system.github.token": {"value": initial_token, "isSecret": True},
                                                  "system.github.results_endpoint": {"value": f"{server.origin}/results/"},
                                                  "system.github.launch_endpoint": {"value": server.origin}},
                                    "resources": resources,
                                    "actionsEnvironment": {"name": "preview",
                                                           "url": expression("format('https://example.test/{0}', steps.node.outputs.result)")},
                                    "jobOutputs": mapping(("summary", expression("steps.node.outputs.result")),
                                                          ("omit", expression("format('hidden {0}', secrets.TEST_SECRET)"))),
                                    "contextData": {**extra_context, "github": github,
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
                if server.resolution_errors:
                    expect_replay()
                    self.response(server.resolution_errors.pop(0), retry_after="10")
                    return
                resolved = {"tar_url": f"{server.origin}/archive", "authentication": {"token": "fixture-download-token"},
                            "name": "acme/echo", "version": "v1", "resolved_name": "acme/echo", "resolved_sha": "a" * 40}
                if server.fallback_download:
                    resolved["tar_url"] = f"{server.origin}/_CodeLoad/archive"
                    resolved["authentication"] = {"token": None}
                if server.package_actions:
                    resolved["package_details"] = {"version": "v1", "manifest_digest": "sha256:" + "a" * 64}
                self.response(200, {"actions": {"acme/echo@v1": resolved}})
            case "GET", "/archive" | "/_CodeLoad/archive":
                if server.archive_errors:
                    status = server.archive_errors.pop(0)
                    self.response(status, retry_after="13" if status == 429 else None)
                    return
                self.response(200, action_archive("fixture-repo-token" if server.fallback_download else "fixture-download-token"))
            case "GET", "/update.tar.gz":
                self.response(200, server.update_bodies.pop(0))
            case "POST", path if path == STEP_PROGRESS:
                body = json.loads(incoming)
                assert body["workflow_run_backend_id"] == PLAN_ID and body["workflow_job_run_backend_id"] == JOB_ID
                assert body["change_order"] == len(server.latest_progress_requests) + 1
                records = body["steps"]
                assert isinstance(records, list) and records
                if len(server.latest_progress) < 2:
                    if len(records) != 1:
                        assert len(server.latest_progress) == 1 and len(records) == 2, records
                        assert records[0]["conclusion"] == 2
                        assert (records[1]["number"], records[1]["status"]) == (2, 3)
                        assert records[1]["external_id"] != records[0]["external_id"]
                    record = records[0]
                    assert record["name"] == "Set up job" and record["number"] == 1
                    assert record["status"] == (3 if not server.latest_progress else 6)
                    if server.latest_progress:
                        assert record["external_id"] == server.latest_progress[0]["external_id"]
                for record in records:
                    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z", record["started_at"])
                server.latest_progress_requests.append(body)
                server.latest_progress.extend(records)
                self.response(503 if server.reject_progress else 200, {"ok": not server.reject_progress},
                              host_offline=server.reject_progress)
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
                assert b"fixture-download-token" not in incoming and b"fixture-repo-token" not in incoming
                assert incoming.startswith(b"\xef\xbb\xbf") and incoming.endswith(b"\n")
                rows = incoming[3:].splitlines(keepends=True)
                stamp = rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}Z "
                assert rows and all(re.match(stamp, row) for row in rows)
                server.log_bodies[key] = b"".join(row[29:] for row in rows)
                if key == REMOTE_STEP_ID:
                    assert server.log_bodies[key] == (b"##[group]show redacted ***\nlog mentions *** and *** and *** and ***\n"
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
                assert body["billingOwnerId"] == "job-specific-owner"
                if server.complete_errors:
                    # Reach the outer JobRunner retry even for a rate limit.
                    self.response(*server.complete_errors.pop(0), host_offline=True)
                    return
                assert "jobTelemetry" not in body and "actionsStepsTelemetry" not in body
                steps = body.get("stepResults", [])
                if server.cancel == "worker-loss":
                    assert "telemetry" not in body
                    assert body["conclusion"] == "failed" and not steps, body.get("conclusion")
                    assert body["annotations"] == [{"level": "failure", "message": "Runner.Worker stopped without a job report."}]
                    assert all(len(request["steps"]) == 1 for request in server.latest_progress_requests)
                    self.response(204)
                    return
                if server.preflight:
                    assert body["conclusion"] == "failed"
                    assert "fixture-untrusted-sentinel" not in json.dumps(body)
                    if server.preflight == "file":
                        assert [item["conclusion"] for item in steps] == ["succeeded", "failed", "succeeded", "succeeded"]
                    elif server.preflight != "environment":
                        assert not steps and not server.latest_progress
                    else:
                        assert [row["status"] for row in server.latest_progress] == [3, 6]
                        assert len(steps) == 1 and steps[0]["conclusion"] == "failed"
                    if server.preflight in FAILURE_MESSAGES:
                        expected = FAILURE_MESSAGES[server.preflight]
                        assert body["annotations"] == [{"level": "failure", "message": expected}]
                    self.response(204)
                    return
                if getattr(server, "docker_version_case", "") not in {"", "empty-client"}:
                    assert body["conclusion"] == "failed"
                    self.response(204)
                    return
                hook_response_failure = getattr(server, "hook_response_failure", False)
                service_health_failure = getattr(server, "service_case", None) == "starting-empty"
                workspace_case = getattr(server, "workspace_case", None)
                workspace_case_failure = bool(getattr(server, "workspace_case_failure", False))
                if getattr(server, "service_case", None):
                    warnings = [item for item in steps[0].get("annotations", []) if item["level"] == "warning"]
                    assert warnings == [{
                        "level": "warning", "message": "Docker container cache-fixture is not in running state.",
                        "stepNumber": 1,
                    }], steps[0]
                if not workspace_case and server.container_job != "unhealthy" and not service_health_failure and not hook_response_failure:
                    assert steps[0]["action_name"] == "setup_job" and steps[0]["number"] == 1
                    assert steps[-1]["action_name"] == "complete_job"
                    assert steps[0]["type"] == steps[-1]["type"] == "runner"
                    assert steps[0]["conclusion"] == steps[-1]["conclusion"] == "succeeded"
                    assert steps[0]["external_id"] != steps[-1]["external_id"]
                    assert len({step["number"] for step in steps}) == len(steps)
                    steps = steps[1:-1]
                if workspace_case:
                    if workspace_case_failure:
                        assert body["conclusion"] == "failed"
                        assert not any(item.get("type") == "run" for item in steps), steps
                    else:
                        assert body["conclusion"] == "succeeded"
                        assert any(item["type"] == "run" and item["conclusion"] == "succeeded"
                                   for item in steps), steps
                    self.response(204)
                    return
                if server.cancel:
                    assert body["conclusion"] == "canceled"
                    if server.cancel == "broker":
                        assert steps[-1]["action_name"] == "Post Job Hook"
                        assert steps[-1]["conclusion"] == "succeeded"
                        steps = steps[:-1]
                    assert [item["conclusion"] for item in steps] == ["canceled", "succeeded"]
                    assert all(len(request["steps"]) == 1 for request in server.latest_progress_requests)
                elif hook_response_failure:
                    assert body["conclusion"] == "failed"
                elif service_health_failure:
                    assert body["conclusion"] == "failed"
                    assert [step["action_name"] for step in steps] == ["setup_job", "complete_job"]
                    assert steps[0]["conclusion"] == "failed"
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
                        if getattr(server, "template_case", None) == "enabled":
                            assert steps[1]["annotations"] == [{
                                "level": "warning", "message": "job path", "stepNumber": 3,
                                "path": "missing.sh", "startLine": 3, "endLine": 3,
                            }], steps[1]
                            assert steps[2]["annotations"] == [{
                                "level": "warning", "message": "action path", "stepNumber": 4,
                                "path": "action-missing.sh", "startLine": 5, "endLine": 5,
                            }, {
                                "level": "notice", "message": "action only", "stepNumber": 4,
                                "path": "/__w/demo/demo/action-literal",
                            }], steps[2]
                        assert [item["conclusion"] for item in steps] == ["succeeded"] * 4
                    elif getattr(server, "service_case", "") in {"empty-first", "mixed-healthy"}:
                        assert [item["conclusion"] for item in steps] == ["succeeded"] * 3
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
                        command_rows = [row for row in body["telemetry"] if row["type"] == "ActionCommand"]
                        assert command_rows == [
                            {"type": "ActionCommand", "message": "DeprecatedCommand: save-state"},
                            {"type": "ActionCommand", "message": "DeprecatedCommand: set-output"},
                        ]
                        assert steps[2]["action_name"] == "acme/echo" and steps[2]["ref"] == "v1"
                        assert body["environmentUrl"] == "https://example.test/node-output"
                        # A rejected batch cannot silence later Run Service progress.
                        tracked = [body["stepResults"][0], steps[2], *steps[8:]]
                        assert len({item["external_id"] for item in tracked}) == len(tracked)
                        assert [(r["external_id"], r["number"], r["status"]) for r in server.latest_progress] == [
                            (item["external_id"], item["number"], state) for item in tracked for state in (3, 6)
                        ]
                        if server.reject_progress:
                            assert all(len(request["steps"]) == 1 for request in server.latest_progress_requests)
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
                self.response(server.delete_status)
            case "DELETE", "/api/v3/repos/acme/demo/actions/runners/45":
                self.response(204)
            case _:
                raise AssertionError(f"Unexpected request {method} {request.path}")

    def dispatch(self):
        try:
            self.route()
        except Exception as error:
            self.server.errors.append(error)
            # The driver raises recorded assertions after the process exits.
            # A retryable status here hides a bad completion behind a timeout.
            completion = self.command == "POST" and urlsplit(self.path).path == "/job/completejob"
            self.response(204 if completion and isinstance(error, AssertionError) else 500)

    do_GET = dispatch
    do_POST = dispatch
    do_PUT = dispatch
    do_DELETE = dispatch


def check_admin_registration(server, root, run):
    name = "local-fixture"
    group_route = "/api/v3/repos/acme/demo/actions/runner-groups"
    name_route = "/api/v3/repos/acme/demo/actions/runners"
    register_route = "/api/v3/actions/runners/register"

    def attempt(groups, matches=(), arguments=(), *, expected=0, response_name=None):
        server.registration_groups = groups
        server.registration_matches = list(matches)
        server.registration_response_name = response_name
        server.registration_group_lookups = []
        server.registration_name_lookups = []
        server.registration_mutations = []
        before = len(server.calls)
        run("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", name,
            "--disableupdate", "--labels", "fixture,FIXTURE,,linux,LINUX,Été,été, leading",
            *arguments, expected=expected)
        calls = server.calls[before:]
        if expected:
            assert not server.registration_mutations
            assert not (root / ".runner-rattle").exists()
        else:
            assert len(server.registration_mutations) == 1
            settings = json.loads((root / ".runner-rattle/settings.json").read_text())
            shutil.rmtree(root / ".runner-rattle")
        return calls, settings if not expected else None

    def assert_lookup():
        assert server.registration_name_lookups == [
            (f"{name_route}?name={name}", "RemoteAuth local-fixture-token")]

    # The first internal pool supplies the default name even if hosted. Name
    # matching is case-insensitive, but only a non-hosted match can be used.
    calls, _ = attempt([
        {"id": 21, "name": "Local-Fixture", "default": True, "is_hosted": True},
        {"id": 22, "name": "local-fixture", "is_hosted": True},
        {"id": 23, "name": "LOCAL-FIXTURE", "is_hosted": False},
    ])
    assert_lookup()
    assert server.registration_group_lookups == [(group_route, "RemoteAuth local-fixture-token")]
    assert server.registration_mutations[0]["group_id"] == 23
    assert calls.index(("GET", group_route)) < calls.index(("GET", name_route)) < calls.index(("POST", register_route))

    # The hosted internal name remains the default hint. It must not silently
    # fall through to a differently named non-hosted group.
    calls, _ = attempt([
        {"id": 27, "name": "Hosted default", "default": True, "is_hosted": True},
        {"id": 28, "name": name, "is_hosted": False},
    ], expected=1)
    assert not server.registration_name_lookups
    assert not any(method == "POST" and path == register_route for method, path in calls)

    # An explicit actionable override is honored case-insensitively and still
    # selects the non-hosted match when a hosted group appears first.
    calls, _ = attempt([
        {"id": 24, "name": "selected", "default": True, "is_hosted": True},
        {"id": 25, "name": "selected", "is_hosted": True},
        {"id": 26, "name": "SELECTED", "is_hosted": False},
    ], arguments=("--runnergroup", "Selected"))
    assert_lookup()
    assert server.registration_mutations[0]["group_id"] == 26
    assert calls.index(("GET", name_route)) < calls.index(("POST", register_route))

    # With no non-hosted group, use the first internal pool even when the
    # optional override is present, because there is no group prompt to answer.
    calls, settings = attempt([
        {"id": 31, "name": "First internal", "default": True, "is_hosted": True},
        {"id": 32, "name": "Second internal", "default": True, "is_hosted": True},
    ], arguments=("--runnergroup", "Second internal"))
    assert_lookup()
    assert server.registration_mutations[0]["group_id"] == 31
    assert calls.index(("GET", name_route)) < calls.index(("POST", register_route))
    assert settings["name"] == name

    # A missing internal hint uses the literal default when non-hosted groups exist.
    calls, _ = attempt([
        {"id": 41, "name": "default", "is_hosted": False},
        {"id": 42, "name": "Another group", "is_hosted": False},
    ])
    assert_lookup()
    assert server.registration_mutations[0]["group_id"] == 41
    assert calls.index(("GET", name_route)) < calls.index(("POST", register_route))

    # An absent name defaults to "default". A present empty name must
    # fail validation before checking for an existing registration.
    for groups, args in (
        ([{"id": 51, "name": name, "default": True}], ("--runnergroup", "missing")),
        ([{"id": 52, "name": "", "default": True}, {"id": 53, "name": "default"}], ()),
        ([{"id": 54, "name": "custom"}], ()),
    ):
        calls, _ = attempt(groups, arguments=args, expected=1)
        assert server.registration_group_lookups == [(group_route, "RemoteAuth local-fixture-token")]
        assert not server.registration_name_lookups
        assert ("POST", register_route) not in calls

    # Duplicate names require --replace, but lookup still uses RemoteAuth.
    calls, _ = attempt([
        {"id": 61, "name": name, "default": True, "is_hosted": False},
    ], matches=({"id": 71, "name": "LOCAL-FIXTURE"},), expected=1)
    assert_lookup()
    assert calls.index(("GET", group_route)) < calls.index(("GET", name_route))
    assert not any(method == "POST" and path == register_route for method, path in calls)

    # Replacement refuses an ambiguous result whose first row does not match,
    # even if a later row would match by name.
    calls, _ = attempt([
        {"id": 62, "name": name, "default": True, "is_hosted": False},
    ], matches=({"id": 72, "name": "someone-else"}, {"id": 73, "name": name}),
        arguments=("--replace",), expected=1)
    assert_lookup()
    assert calls.index(("GET", group_route)) < calls.index(("GET", name_route))
    assert not any(method == "POST" and path == register_route for method, path in calls)

    # Admin conversion eagerly reads every row, including the unused tail.
    attempt([{"id": 62, "name": "Default"}], matches=({"id": 74, "name": name}, None),
            arguments=("--replace",), expected=1)
    assert_lookup()

    # Keep the server spelling on the wire and the requested spelling on disk.
    calls, settings = attempt([
        {"id": 63, "name": name, "default": True, "is_hosted": False},
    ], matches=({"id": 74, "name": "LOCAL-FIXTURE"}, {"id": 75, "name": "local-fixture"}),
        arguments=("--replace",), response_name="LOCAL-FIXTURE")
    assert_lookup()
    assert calls.index(("GET", name_route)) < calls.index(("POST", register_route))
    body = server.registration_mutations[0]
    assert body["runner_id"] == 74 and body["replace"] is True and body["name"] == "LOCAL-FIXTURE"
    assert settings["id"] == 74
    assert settings["name"] == name
    server.registration_groups = None
    server.registration_matches = []
    server.registration_response_name = None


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


def check_action_dockerfile_selection(runner, root, fake_bin):
    repository = root / "action-selection-repo"
    repository.mkdir()
    message = root / "action-selection-job.json"
    report = root / "action-selection-result.json"
    events_path = root / "docker-action-selection.jsonl"

    def dockerfile(name, *files):
        directory = repository / name
        directory.mkdir()
        for filename in files:
            (directory / filename).write_text("FROM scratch\n")
        return directory

    uppercase = dockerfile("only-upper", "Dockerfile")
    lowercase = dockerfile("only-lower", "dockerfile")
    both = dockerfile("both", "Dockerfile", "dockerfile")
    yaml_action = dockerfile("yaml-over-docker", "Dockerfile", "dockerfile")
    (yaml_action / "action.yml").write_text(
        "name: YAML wins over Dockerfiles\nruns:\n  using: node24\n  main: main.js\n")
    (yaml_action / "main.js").write_text(
        "require('node:fs').writeFileSync(require('node:path').join(__dirname, 'yaml-action-ran'), 'yes');\n")
    (yaml_action / "action.yaml").write_text("name: [must-not-parse\n")
    long_yaml = dockerfile("long-yaml", "Dockerfile")
    (long_yaml / "action.yml").mkdir()
    for original, new in [("action.yml", "action.yaml"), ("main.js", "main.js")]:
        (long_yaml / new).write_bytes((yaml_action / original).read_bytes())
    invalid_yaml = dockerfile("invalid-yaml", "Dockerfile", "dockerfile")
    (invalid_yaml / "action.yml").write_text("name: [broken\n")

    (invalid_yaml / "action.yaml").write_bytes((yaml_action / "action.yml").read_bytes())
    (invalid_yaml / "main.js").write_bytes((yaml_action / "main.js").read_bytes())
    escaped = dockerfile("outside")
    external = root / "outside-Dockerfile"
    external.write_text("FROM scratch\n")
    (escaped / "Dockerfile").symlink_to(external)
    (escaped / "dockerfile").write_text("FROM scratch\n")

    def invoke(case, action_name, *, success=True, inputs=()):
        action = step(REMOTE_STEP_ID, *inputs)
        action["reference"] = {
            "type": 1, "repositoryType": "self", "path": f"./{action_name}",
        }
        message.write_text(json.dumps({"jobId": JOB_ID, "steps": [action]}))
        report.unlink(missing_ok=True)
        events_path.unlink(missing_ok=True)
        environment = {
            **os.environ,
            "PATH": f"{fake_bin}:{os.environ['PATH']}",
            "HOME": str(root),
            "RATTLE_ACTION_DOCKERFILE_CASE": case,
            "RATTLE_ACTION_DOCKERFILE_TRACE": str(events_path),
        }
        child = subprocess.run(
            [runner, "worker", message, repository, report],
            cwd=root, capture_output=True, timeout=45, text=True, env=environment)
        assert (child.returncode == 0) == success, (
            f"{case} worker exited {child.returncode}: {child.stderr}")
        records = json.loads(report.read_text())["stepResults"]
        assert records[1]["conclusion"] == ("succeeded" if success else "failed"), records
        events = ([json.loads(line) for line in events_path.read_text().splitlines()]
                  if events_path.exists() else [])
        return events

    events = invoke("yaml-over-docker", yaml_action.name)
    assert not events, events
    assert (yaml_action / "yaml-action-ran").is_file()

    assert not invoke("long-yaml", long_yaml.name)
    assert (long_yaml / "yaml-action-ran").is_file()
    assert not invoke("outside", escaped.name, success=False)

    events = invoke("invalid-yaml", invalid_yaml.name, success=False)
    assert not events, events
    assert not (invalid_yaml / "yaml-action-ran").exists()

    for case, directory, filename in (
        ("only-upper", uppercase, "Dockerfile"),
        ("only-lower", lowercase, "dockerfile"),
        ("both", both, "Dockerfile"),
    ):
        inputs = (("ENTRYpoint", "/bin/tool"), ("args", 'one "two words"'), ("extra", "retained")) if case == "only-lower" else ()
        events = invoke(case, directory.name, inputs=inputs)
        assert [event[0] for event in events] == ["build", "run", "remove"], (case, events)
        assert events[0][2] == str((directory / filename).resolve()), (case, events[0])
        assert events[1][2] == ("/bin/tool" if inputs else None), (case, events[1])
        assert events[1][3] == [events[0][3], *(["one", "two words"] if inputs else [])], (case, events[1])
        assert events[2][1] == events[0][3], (case, events[2])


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


def check_worker_startup(runner, root):
    work = root / "startup"
    work.mkdir()
    marker = "fixture-untrusted-sentinel"
    message = work / "job.json"
    report = work / "result.json"

    def failed(workspace, diagnostic):
        child = subprocess.run([runner, "worker", message, workspace, report], cwd=work, capture_output=True,
                               timeout=15, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})
        assert child.returncode == 1
        raw = report.read_text()
        assert marker not in child.stdout + child.stderr + raw
        assert json.loads(raw) == {"annotations": [{"level": "failure", "message": "Runner.Worker " + diagnostic}]}
        report.unlink()

    message.write_text('{"' + marker + '":')
    failed(work, "failed to read the job request.")
    message.write_text(json.dumps({"jobId": JOB_ID, "steps": [], "name": marker}))
    failed(work / marker, "failed to enter the job workspace.")
    stale = report.with_suffix(".json.scratch")
    stale.write_text(marker)
    failed(work, "failed to prepare the temporary directory.")
    assert stale.read_text() == marker


def check_results_delivery(runner, root):
    """Exercise both delivery modes and the shared file and step failure limit."""
    class Results(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.headers.get("Authorization") != "Bearer offline-results":
                self.server.errors.append("incorrect credentials")
            status, ok, media = 200, True, "application/json"
            if self.path == STEP_PROGRESS:
                order = body["change_order"]
                records = body["steps"]
                assert records
                self.server.progress_payloads.append((order, records))
                self.server.calls.append((order, records[0]["status"]))
                # A false acknowledgement consumes its order. A delivered
                # non-401 reply with a true acknowledgement is successful.
                if order == 1:
                    ok = False
                elif order == 2:
                    status = 409
                elif order == 4:
                    status = 401
                elif order == 5:
                    media = "text/plain"
            elif self.path.startswith(RECEIVER + "/Get"):
                # Each attempt to get a signed URL fails before any external PUT.
                self.server.calls.append(self.path.split("/")[-1])
                status, ok = 403, False
            else:
                self.server.errors.append("unexpected receiver route")
            content = json.dumps({"ok": ok}).encode()
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    for only in (True, False):
        base = root / ("results-only" if only else "legacy-results")
        repository = workspace(base)
        repository.mkdir(parents=True)
        message, report = base / "job.json", base / "report.json"
        with ProtocolServer(base, Results) as server:
            server.progress_payloads = []
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                scripts = ['echo first; echo summary >> "$GITHUB_STEP_SUMMARY"', "echo second", "echo third"]
                message.write_text(json.dumps({
                    "messageType": "rUnNeRjObReQuEsT" if only else "PipelineAgentJobRequest",
                    "jobId": JOB_ID, "plan": {"planId": PLAN_ID},
                    "variables": {"system.github.results_endpoint": {"value": server.origin + "/results/"}},
                    "resources": {"endpoints": [{"name": "SystemVssConnection",
                        "authorization": {"parameters": {"AccessToken": "offline-results"}}}]},
                    "steps": [step(f"66666666-6666-6666-6666-{i:012d}", ("script", script))
                              for i, script in enumerate(scripts, 1)],
                }))
                child = subprocess.run([runner, "worker", message, repository, report], cwd=base,
                                       capture_output=True, timeout=30, text=True,
                                       env={"PATH": os.environ["PATH"], "HOME": str(base)})
            finally:
                server.shutdown()
                thread.join(timeout=5)
            assert not server.errors, server.errors
            assert child.returncode == 0, child.returncode
            assert all(row["conclusion"] == "succeeded" for row in json.loads(report.read_text())["stepResults"])
            logs = "GetStepLogsSignedBlobURL"
            expected = [(1, 3), (2, 6), (3, 3), "GetStepSummarySignedBlobURL", logs, (4, 6)]
            if only:
                expected.extend([(5, 3), logs, (6, 6), (7, 3), logs, (8, 6), "GetJobLogsSignedBlobURL"])
            assert server.calls == expected, (only, server.calls)
            assert all(len(records) == 1 for _, records in server.progress_payloads), server.progress_payloads

    check_results_batching(runner, root)


def check_results_batching(runner, root):
    class BatchResults(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            payload = self.rfile.read(int(self.headers["Content-Length"]))
            body = json.loads(payload)
            if self.headers.get("Authorization") != "Bearer offline-results":
                self.server.errors.append("incorrect batching credentials")
            if self.path != STEP_PROGRESS:
                self.server.errors.append(f"unexpected batching route {self.path}")
                status, ok = 500, False
            else:
                records = body["steps"]
                order = body["change_order"]
                if self.server.unanswered is not None:
                    if payload != self.server.unanswered or self.headers.get_all("X-Is-Retry") != ["1"]:
                        self.server.errors.append("lost reply did not retry the original Results request")
                    self.server.unanswered = None
                elif "X-Is-Retry" in self.headers:
                    self.server.errors.append("unexpected Results retry")
                if order != len(self.server.progress_payloads) + 1:
                    self.server.errors.append(f"unexpected Results change order {order}")
                if order == self.server.drop_order:
                    # Consume the pair but close before sending the reply. Only
                    # the acknowledged attempt counts in the logical timeline.
                    self.server.drop_order = None
                    self.server.unanswered = payload
                    self.close_connection = True
                    return
                self.server.progress_payloads.append((order, records))
                if len(records) == 2:
                    # The next script checks this file before it can pass.
                    marker = "setup-delivered" if records[0]["number"] == 1 else "pair-delivered"
                    (self.server.root / marker).touch()
                    if self.server.cancel_pair:
                        if not self.server.worker_ready.wait(timeout=5):
                            self.server.errors.append("worker PID was not ready for the cancellation probe")
                        else:
                            try:
                                self.server.worker.send_signal(signal.SIGINT)
                                self.server.signal_sent = True
                            except OSError as error:
                                self.server.errors.append(f"could not signal synthetic worker: {error}")
                status, ok = 200, order != self.server.reject_order
            content = json.dumps({"ok": ok}).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            try:
                self.wfile.write(content)
            except OSError as error:
                if not self.server.cancel_pair:
                    self.server.errors.append(f"could not acknowledge Results request: {error}")

        def unexpected(self):
            self.server.errors.append(f"unexpected batching route {self.command} {self.path}")
            self.send_error(500)

        do_GET = unexpected
        do_PUT = unexpected

    def run_case(name, entries, *, reject_order=None, cancel_pair=False, drop_order=None,
                 start_hook=None, legacy=False):
        base = root / name
        repository = workspace(base)
        repository.mkdir(parents=True)
        message, report = base / "job.json", base / "report.json"
        with ProtocolServer(base, BatchResults) as server:
            server.progress_payloads = []
            server.reject_order = reject_order
            server.drop_order = drop_order
            server.unanswered = None
            server.cancel_pair = cancel_pair
            server.worker_ready = threading.Event()
            server.signal_sent = False
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                message.write_text(json.dumps({
                    "messageType": "PipelineAgentJobRequest" if legacy else "rUnNeRjObReQuEsT",
                    "jobId": JOB_ID, "plan": {"planId": PLAN_ID},
                    "variables": {"system.github.results_endpoint": {"value": server.origin + "/results/"}},
                    "resources": {"endpoints": [{"name": "SystemVssConnection",
                        "authorization": {"parameters": {"AccessToken": "offline-results"}}}]},
                    "steps": entries,
                }))
                command = [runner, "worker", message, repository, report]
                environment = {"PATH": os.environ["PATH"], "HOME": str(base)}
                if start_hook:
                    environment["ACTIONS_RUNNER_HOOK_JOB_STARTED"] = str(start_hook)
                with subprocess.Popen(command, cwd=base, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True, env=environment) as child:
                    server.worker = child
                    server.worker_ready.set()
                    try:
                        _, child_stderr = child.communicate(timeout=30)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        child.communicate()
                        raise AssertionError(f"Results fixture timed out in {name}")
            finally:
                server.shutdown()
                thread.join(timeout=5)
            assert not server.errors, server.errors
            assert server.drop_order is None and server.unanswered is None, name
            if cancel_pair:
                assert server.signal_sent, (name, child.returncode, child_stderr)
            else:
                assert child.returncode == 0, (name, child.returncode, child_stderr)
            rows = server.progress_payloads
            assert [order for order, _ in rows] == list(range(1, len(rows) + 1)), rows
            return rows, json.loads(report.read_text())

    first_id = "77777777-7777-7777-7777-000000000001"
    second_id = "77777777-7777-7777-7777-000000000002"

    # Keep the initial setup update independent. Once it succeeds, require
    # each subsequent start to reach the receiver before its script runs.
    chain = root / "setup-chain"
    commands = [step(identifier, ("script", f"test -f {shlex.quote(str(chain / marker))}"))
                for identifier, marker in ((first_id, "setup-delivered"), (second_id, "pair-delivered"))]
    rows, report = run_case("setup-chain", commands)
    assert all(row["conclusion"] == "succeeded" for row in report["stepResults"])
    setup_id = report["stepResults"][0]["external_id"]
    assert [[(r["external_id"], r["number"], r["status"]) for r in records] for _, records in rows] == [
        [(setup_id, 1, 3)], [(setup_id, 1, 6), (first_id, 2, 3)],
        [(first_id, 2, 6), (second_id, 3, 3)], [(second_id, 3, 6)],
    ]

    # A rejected setup transition consumes its order and disables pairing.
    first = step(first_id, ("script", "true"))
    second = step(second_id, ("script", "true"))
    rows, report = run_case("setup-rejected", [first, second], reject_order=2)
    assert all(row["conclusion"] == "succeeded" for row in report["stepResults"])
    assert [[r["status"] for r in records] for _, records in rows] == [[3], [6, 3], [6], [3], [6]]
    assert [r["external_id"] for _, records in rows[2:] for r in records] == [first_id, second_id, second_id]

    # The hook occupies timeline position two. Setup must not jump over it.
    hook = root / "started.sh"
    hook.write_text("touch hook-ran\n")
    rows, report = run_case("setup-hook", [first], start_hook=hook)
    assert (workspace(root / "setup-hook") / "hook-ran").is_file()
    assert report["stepResults"][1]["action_name"] == "Pre Job Hook"
    assert [[(r["number"], r["status"]) for r in records] for _, records in rows] == [
        [(1, 3)], [(1, 6)], [(3, 3)], [(3, 6)],
    ]
    rows, _ = run_case("setup-legacy", [first, second], legacy=True)
    assert [[r["status"] for r in records] for _, records in rows] == [[3], [6]] * 3

    forbidden = root / "setup-canceled" / "ran"
    canceled = step(first_id, ("script", f"touch {shlex.quote(str(forbidden))}"))
    rows, report = run_case("setup-canceled", [canceled], cancel_pair=True)
    assert [[r["status"] for r in records] for _, records in rows] == [[3], [6, 3], [6]]
    terminal = rows[-1][1][0]
    assert (terminal["external_id"], terminal["conclusion"]) == (first_id, 4)
    assert report["stepResults"][1]["conclusion"] == "canceled" and not forbidden.exists()

    def dynamic_first(script):
        # Isolate the later transition tests by making the first start
        # ineligible for setup pairing. Its condition must run independently.
        entry = step(first_id, ("script", script))
        entry["condition"] = "success() && true"
        return entry

    # A static display label permits pairing. The script input must still
    # see the predecessor's GITHUB_ENV write when it is evaluated later.
    accepted = root / "accepted-batch"
    script = f"test -f {shlex.quote(str(accepted / 'pair-delivered'))} && touch {shlex.quote(str(accepted / 'ran'))}"
    first = dynamic_first(f"echo {shlex.quote('NEXT_SCRIPT=' + script)} >> \"$GITHUB_ENV\"")
    second = step(second_id, ("script", expression("env.NEXT_SCRIPT")))
    second["displayName"] = "Run the next script"
    rows, report = run_case("accepted-batch", [first, second])
    assert all(row["conclusion"] == "succeeded" for row in report["stepResults"])
    assert [order for order, _ in rows] == [1, 2, 3, 4, 5]
    groups = [records for _, records in rows]
    assert [[record["status"] for record in records] for records in groups] == [[3], [6], [3], [6, 3], [6]]
    setup_id = groups[0][0]["external_id"]
    assert [groups[index][0]["external_id"] for index in (0, 1)] == [setup_id, setup_id]
    assert [groups[index][0]["name"] for index in (0, 1)] == ["Set up job", "Set up job"]
    assert groups[2][0]["external_id"] == first_id
    assert [record["external_id"] for record in groups[3]] == [first_id, second_id]
    assert groups[4][0]["external_id"] == second_id
    assert (accepted / "ran").is_file()

    third_id = "77777777-7777-7777-7777-000000000003"
    first = dynamic_first("true")
    second = step(second_id, ("script", f"test -f {shlex.quote(str(root / 'rejected-batch' / 'pair-delivered'))}"))
    third = step(third_id, ("script", "true"))
    rows, report = run_case("rejected-batch", [first, second, third], reject_order=4)
    assert all(row["conclusion"] == "succeeded" for row in report["stepResults"])
    groups = [records for _, records in rows]
    assert [order for order, _ in rows] == [1, 2, 3, 4, 5, 6, 7]
    assert [[record["status"] for record in records] for records in groups] == [
        [3], [6], [3], [6, 3], [6], [3], [6],
    ]
    assert [record["external_id"] for record in groups[3]] == [first_id, second_id]
    assert groups[4][0]["external_id"] == second_id
    assert groups[5][0]["external_id"] == third_id
    assert groups[6][0]["external_id"] == third_id
    assert (root / "rejected-batch" / "pair-delivered").is_file()

    # A transport retry that succeeds must not disable pairing, repeat
    # either script, or allocate another change order for the same records.
    for name, dropped in (("retry-setup", 2), ("retry-batch", 3)):
        effects = root / name / "effects"
        entries = [step(identifier, ("script", f"echo {index} >> {shlex.quote(str(effects))}"))
                   for index, identifier in enumerate((first_id, second_id, third_id), 1)]
        rows, report = run_case(name, entries, drop_order=dropped)
        assert effects.read_text().splitlines() == ["1", "2", "3"]
        assert all(row["conclusion"] == "succeeded" for row in report["stepResults"])
        assert [(order, [record["status"] for record in records]) for order, records in rows] == [
            (1, [3]), (2, [6, 3]), (3, [6, 3]), (4, [6, 3]), (5, [6]),
        ]
        assert [[record["external_id"] for record in records] for _, records in rows[1:]] == [
            [report["stepResults"][0]["external_id"], first_id], [first_id, second_id], [second_id, third_id], [third_id],
        ]

    canceled_id = "77777777-7777-7777-7777-000000000010"
    canceled_marker = root / "canceled-batch" / "second-step-ran"
    first = dynamic_first("true")
    canceled = step(canceled_id, ("script", f"touch {shlex.quote(str(canceled_marker))}"))
    rows, report = run_case("canceled-batch", [first, canceled], cancel_pair=True)
    pairs = [(order, records) for order, records in rows if len(records) == 2]
    assert len(pairs) == 1, pairs
    pair_order, pair = pairs[0]
    assert pair_order == 4
    assert [record["status"] for record in pair] == [6, 3]
    assert [record["external_id"] for record in pair] == [first_id, canceled_id]
    assert len(rows) == 5, rows
    order, (terminal,) = rows[-1]
    assert (order, terminal["external_id"], terminal["status"], terminal["conclusion"]) == (5, canceled_id, 6, 4)
    canceled_report = next(row for row in report["stepResults"] if row.get("external_id") == canceled_id)
    assert canceled_report["conclusion"] == "canceled", canceled_report
    assert not canceled_marker.exists(), "step script ran after Results-pair cancellation"

    dynamic_id = "77777777-7777-7777-7777-000000000004"
    skipped_id = "77777777-7777-7777-7777-000000000005"
    failed_id = "77777777-7777-7777-7777-000000000006"
    missing_id = "77777777-7777-7777-7777-000000000007"
    later_id = "77777777-7777-7777-7777-000000000008"
    background_id = "77777777-7777-7777-7777-000000000009"
    prepare = dynamic_first("true")
    dynamic = step(dynamic_id, ("script", "true"))
    dynamic["displayNameToken"] = expression("hashFiles('missing-results-batch.fixture')")
    skipped = step(skipped_id, ("script", "true"))
    skipped["condition"] = "false"
    failed = step(failed_id, ("script", "false"))
    failed["continueOnError"] = True
    missing = step(missing_id, ("script", "true"))
    del missing["id"]
    later = step(later_id, ("script", "true"))
    background = step(background_id, ("script", "sleep 0.1"))
    background["background"] = True
    after_failure = step(third_id, ("script", "true"))
    rows, _ = run_case("batch-barriers", [prepare, dynamic, skipped, failed, after_failure, missing, later, background])
    groups = [records for _, records in rows]
    assert all(len(records) == 1 for records in groups), groups
    # The worker synthesizes a wait-all step, which starts before the
    # background completion and finishes after it. Both IDs are generated.
    events = [(record["external_id"], record["status"]) for (record,) in groups]
    setup, join = events[0][0], events[-1][0]
    assert setup != join
    assert events == [
        (setup, 3), (setup, 6), (first_id, 3), (first_id, 6), (dynamic_id, 3), (dynamic_id, 6),
        (skipped_id, 6), (failed_id, 3), (failed_id, 6), (third_id, 3), (third_id, 6),
        (later_id, 3), (later_id, 6), (background_id, 3), (join, 3), (background_id, 6), (join, 6),
    ], events


def check_github_context(runner, root):
    """Exercise worker context setup offline with synthetic stored settings."""
    base = root / "github-context"
    directory = base / ".runner-rattle"
    directory.mkdir(mode=0o700, parents=True)
    repository = workspace(base)
    repository.mkdir(parents=True)
    message, report = base / "job.json", base / "report.json"
    exported = repository / "exported"
    entry = step(REMOTE_STEP_ID, ("script", (
        'printf "%s" "$MEASURE" > exported\n'
        'printf "%s\\n" "$RUNNER_NAME" "${GITHUB_SERVER_URL-unset}" '
        '"${GITHUB_API_URL-unset}" "${GITHUB_GRAPHQL_URL-unset}" > variables\n'
    )))
    entry["environment"] = mapping(("MEASURE", expression("toJSON(github)")))
    settings = dict(id=45, name="github-context", work="_work", client_id=CLIENT_ID,
                    authorization_url="https://example.test/auth", broker_url="https://example.test/broker",
                    ephemeral=True, disable_update=True)
    original = [("repository", "acme/demo"), ("actor", "ci")]

    def observe(rows, *, location="https://CI.Example.test:443/acme/demo", hosted=False, label="build",
                expected_error=None):
        (directory / "settings.json").write_text(json.dumps({
            **settings, "github_url": location, "is_hosted_server": hosted}))
        github = {"t": 2, "d": [{"k": key, "v": value} for key, value in original + rows]}
        message.write_text(json.dumps({"jobId": JOB_ID, "steps": [entry],
                                       "variables": {"system.github.job": {"value": label}},
                                       "contextData": {"GitHub": github}}))
        exported.unlink(missing_ok=True)
        report.unlink(missing_ok=True)
        child = subprocess.run([runner, "worker", message, repository, report], cwd=base, capture_output=True,
                               timeout=20, text=True, env={"PATH": os.environ["PATH"], "HOME": str(base)})
        if expected_error:
            assert child.returncode == 1 and not exported.exists()
            assert expected_error in report.read_text()
            return
        assert child.returncode == 0, child.returncode
        github = json.loads(exported.read_text())
        variables = (repository / "variables").read_text().splitlines()
        assert variables[0] == settings["name"]
        return github, variables[1:]

    def urls(origin):
        return [origin, origin + "/api/v3", origin + "/api/graphql"]

    def ordered(github):
        return [key for key in github if key.lower() in {
            "token", "job", "actor", "repository", "host-workspace", "workspace",
            "server_url", "api_url", "graphql_url"}]

    # An override retains both the spelling and position of the original slot.
    github, actual = observe([("JOB", ""), ("ToKeN", "")])
    assert ordered(github) == ["token", "job", "repository", "actor", "workspace",
                               "server_url", "api_url", "graphql_url"], ordered(github)
    assert github["job"] == github["token"] == ""
    assert actual == urls("https://ci.example.test")
    github, actual = observe([("API_URL", "discard"), ("server_url", "")], label="",
                             location="https://GHES.example.test:8043/workflow")
    assert ordered(github) == ["token", "repository", "actor", "API_URL", "server_url", "workspace", "graphql_url"]
    assert github["API_URL"] == actual[1]
    assert actual == urls("https://ghes.example.test:8043")
    github, actual = observe([("server_url", "https://supplied.test")])
    assert github["job"] == "build" and actual == ["https://supplied.test", "unset", "unset"]
    for options in ({"hosted": True}, {"location": ""}):
        github, actual = observe([], **options)
        assert "server_url" not in github and actual == ["unset"] * 3
    github, actual = observe([("server_url", {"t": 5, "d": [{"k": "a", "v": None}]})])
    assert github["server_url"] == {"a": None} and actual == ["unset"] * 3
    observe([("server_url", None)], expected_error="failed to export the runner context")


def check_runner_context(runner, root):
    base = root / "runner-context"
    repository = workspace(base)
    repository.mkdir(parents=True)
    pipeline = repository.parent
    fallback = pipeline.parent / "_tool"
    message = base / "job.json"
    report = base / "report.json"
    exported = repository / "exported"
    entry = step(REMOTE_STEP_ID, ("script", (
        'printf "%s" "$MEASURE" > exported\n'
        'printf "%s\\n" "$RUNNER_OS" "$RUNNER_ARCH" "$RUNNER_NAME" "$RUNNER_TOOL_CACHE" '
        '"$RUNNER_TEMP" "$RUNNER_WORKSPACE" "${RUNNER_ENVIRONMENT-unset}" '
        '"${RUNNER_DEBUG-unset}" > variables\n'
    )))
    entry["environment"] = mapping(("MEASURE", expression("toJSON(runner)")))
    untrusted = {"t": 2, "d": [{"k": name, "v": "untrusted"} for name in
                                ("debug", "environment", "surprise", "tool_cache", "temp")]}
    github = {"t": 2, "d": [{"k": "repository", "v": "acme/demo"}]}
    keys = ("RUNNER_TOOL_CACHE", "RUNNER_TOOLSDIRECTORY", "AGENT_TOOLSDIRECTORY", "agent.ToolsDirectory")

    def check(values, expected, *, debug=False, environment=None, supplied=untrusted):
        variables = {"ACTIONS_STEP_DEBUG": {"value": " True " if debug else "1"}}
        if environment is not None:
            variables["system.runnerEnvironment"] = {"value": environment}
        message.write_text(json.dumps({"jobId": JOB_ID, "variables": variables, "steps": [entry],
                                       "contextData": {"github": github, "RuNnEr": supplied}}))
        exported.unlink(missing_ok=True)
        report.unlink(missing_ok=True)
        child = subprocess.run([runner, "worker", message, repository, report], cwd=base, capture_output=True,
                               timeout=20, text=True, env={"PATH": os.environ["PATH"], "HOME": str(base), **values})
        if expected is None:
            assert child.returncode == 1 and not exported.exists()
            assert "failed to export the runner context" in report.read_text()
            return
        assert child.returncode == 0, (child.returncode, child.stderr, report.read_text())
        context = json.loads(exported.read_text())
        fields = ["debug"] if debug else []
        fields.extend(["os", "arch", "name"])
        if environment is not None:
            fields.append("environment")
        fields.extend(["tool_cache", "temp", "workspace"])
        assert list(context) == fields, context
        assert context.get("debug") == ("1" if debug else None)
        assert context.get("environment") == environment
        assert context["tool_cache"] == str(expected) and expected.is_dir()
        assert context["workspace"] == str(pipeline)
        assert Path(context["temp"]).is_absolute()
        assert (repository / "variables").read_text().splitlines() == [
            "Linux", "X64", context["name"], str(expected), context["temp"], str(pipeline),
            environment if environment is not None else "unset", "1" if debug else "unset"]

    # First present wins. Empty selects work/_tool even before an invalid path.
    check({keys[0]: "", keys[1]: "/"}, fallback)
    check({}, fallback, debug=True, environment="self-hosted", supplied="untrusted")
    for index, key in enumerate(keys):
        selected = base / f"tools {index}"
        check({key: str(selected), **{later: "relative" for later in keys[index + 1:]}}, selected,
              environment="" if index == 0 else None)
    check({keys[1]: "", keys[2]: "relative"}, fallback)
    check({keys[0]: "/"}, None)
    check({keys[-1]: "relative"}, None)
    fallback.rmdir()
    fallback.symlink_to(base, target_is_directory=True)
    check({keys[0]: "", keys[1]: str(base)}, None)


def check_script_defaults(runner, root):
    work = root / "scripts"
    work.mkdir()
    (work / "nested").mkdir()
    message = work / "job.json"
    report = work / "result.json"

    def run(layers, script, *inputs):
        entry = step(REMOTE_STEP_ID, ("script", script), *inputs)
        entry["contextName"] = "example"
        message.write_text(json.dumps({"jobId": JOB_ID, "defaults": layers, "steps": [entry]}))
        report.unlink(missing_ok=True)
        child = subprocess.run([runner, "worker", message, work, report], cwd=work, capture_output=True,
                               timeout=15, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})
        assert child.returncode == 0, child.stderr
        _, executed, _ = json.loads(report.read_text())["stepResults"]
        assert executed["type"] == "run" and executed["conclusion"] == "succeeded", executed
        return executed["action_name"]

    # The first literal run key wins within each layer. An unrelated value or
    # shadowed definition may contain an expression that would throw if run.
    bad = expression("fromJSON('not-json')")
    initial = mapping(("run", mapping(("shell", "bash"), ("working-directory", "does-not-exist"))))
    next_layer = mapping(("other", bad), ({"type": 0, "lit": "RUN"}, mapping(("shell", "python3 -I {0}"))),
                         ("run", bad))
    assert run([initial, next_layer, mapping(("other", bad))], "from pathlib import Path\n"
               "Path('python-step').touch()", ("shell", "")) == "python3"
    assert (work / "python-step").is_file()

    # An empty workingDirectory is an explicit selection of the workspace.
    configured = mapping(("run", mapping(("shell", "bash"), ("working-directory", "nested"))))
    assert run([configured], "touch local", ("workingDirectory", ""), ("shell", "")) == "bash"
    assert (work / "local").is_file() and not (work / "nested" / "local").exists()
    assert run([configured], "touch relative", ("shell", "sh")) == "sh"
    assert (work / "nested" / "relative").is_file()

    # On Linux script bytes are preserved. The implicit POSIX recipe may run
    # under Bash, but its telemetry label is sh and pipefail stays disabled.
    script = "# preserved line ending\r\nfalse | true\ncat \"$0\" > original-script\n"
    assert run([initial, mapping(("run", mapping(("shell", ""))))], script) == "sh"
    assert (work / "original-script").read_bytes() == script.encode()
    assert run([initial, mapping(("run", mapping()))], "true") == "sh"


def check_finalization(runner, root):
    work = root / "finalization"
    work.mkdir()
    message = work / "job.json"
    report = work / "result.json"
    valid = {"type": 0, "lit": "https://example.test/review", "line": 3}
    invalid = {"type": 93, "lit": "fixture-untrusted-sentinel"}
    hidden = expression("format('hidden-{0}', secrets.TEST_SECRET)")
    entry = step(REMOTE_STEP_ID, ("script", 'echo "answer=42" >> "$GITHUB_OUTPUT"'))
    entry["contextName"] = "done"
    outputs = mapping(("answer", expression("steps.done.outputs.answer")), ("empty", ""), ("hidden", hidden))
    def finish(output_token, url_token, steps, failed):
        job = {"jobId": JOB_ID, "steps": steps,
               "variables": {"TEST_SECRET": {"value": "fixture-untrusted-sentinel", "isSecret": "True"}},
               "jobOutputs": output_token,
               "actionsEnvironment": {"name": "preview", "url": url_token}}
        message.write_text(json.dumps(job))
        child = subprocess.run([runner, "worker", message, work, report], cwd=work, capture_output=True,
                               timeout=15, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})
        assert child.returncode == int(failed)
        result = report.read_text()
        report.unlink()
        assert "fixture-untrusted-sentinel" not in child.stdout + child.stderr + result
        return json.loads(result)

    for bad_outputs, bad_url, masked_url in [(False, False, False), (False, False, True),
                                             (True, False, False), (False, True, False), (True, True, False)]:
        failed = bad_outputs or bad_url
        body = finish(invalid if bad_outputs else outputs, invalid if bad_url else hidden if masked_url else valid,
                      [entry], failed)
        setup, executed, last = body["stepResults"]
        assert setup["conclusion"] == executed["conclusion"] == "succeeded"
        assert last["action_name"] == "complete_job"
        assert last["conclusion"] == ("failed" if failed else "succeeded")
        assert body["outputs"] == ({} if bad_outputs else {"answer": {"value": "42"}})
        assert body.get("environmentUrl") == (None if bad_url or masked_url else valid["lit"])
        issues = last["annotations"]
        assert sum(a["level"] == "failure" for a in issues) == int(bad_outputs) + int(bad_url)
        assert sum(a["level"] == "warning" for a in issues) == int(not bad_outputs) + int(masked_url)

    # Job output names are nonempty strings. Validate the complete mapping
    # before skipping empty or masked values, even for plain adapter objects.
    for token, expected in [
        (mapping((" ", "ok")), {" ": {"value": "ok"}}),
        (mapping(("valid", "ok"), ("", "")), None),
        (mapping(("valid", hidden), ("", hidden)), None),
        (mapping(("key", "first"), ("KEY", "last")), None),
        ({"Name": "first", "nAME": "second"}, None),
        ({"valid": "ok", "": ""}, None),
        ({"type": 7}, {}),
    ]:
        body = finish(token, valid, [], expected is None)
        assert body["outputs"] == ({} if expected is None else expected)
        final = body["stepResults"][-1]
        assert final["action_name"] == "complete_job"
        assert final["conclusion"] == ("failed" if expected is None else "succeeded")
        assert [issue["level"] for issue in final.get("annotations", [])] == (
            ["failure"] if expected is None else []
        )


def check_masking_startup(runner, root):
    # Exercise the real worker and regex channel with a delayed Node exec.
    # A separate installation keeps the packaged runtime immutable.
    install = root / "cold-helper"
    work = install / "_work"
    work.mkdir(parents=True)
    worker = install / "bin" / "Runner.Worker"
    worker.parent.mkdir()
    shutil.copyfile(runner, worker)
    worker.chmod(0o700)
    helper = install / "externals/node24/bin/node"
    helper.parent.mkdir(parents=True)
    packaged = runner.parent.parent / "externals/node24/bin/node"
    message = work / "job.json"
    report = work / "report.json"
    proof_of_execution = work / "executed"
    entry = step(REMOTE_STEP_ID, ("script", "touch executed\necho '::warning::slow-mask-42 visible'"), ("shell", "bash"))
    message.write_text(json.dumps({"jobId": JOB_ID, "steps": [entry],
                                   "mask": [{"type": 2, "value": "slow-mask-[0-9]+"}]}))

    def attempt(source):
        helper.write_text("#!/bin/sh\n" + source, encoding="utf-8")
        helper.chmod(0o700)
        child = subprocess.run([worker, "worker", message, work, report], cwd=work, capture_output=True,
                               timeout=35, text=True, env={"PATH": os.environ["PATH"], "HOME": str(install)})
        result = report.read_text()
        assert "slow-mask-42" not in result + child.stdout + child.stderr
        report.unlink()
        return child.returncode, json.loads(result)

    code, result = attempt("exit 23\n")
    assert code and not proof_of_execution.exists()
    assert result == {"annotations": [{"level": "failure",
                                       "message": "Runner.Worker failed to start the masking helper."}]}
    code, result = attempt(f"sleep 3.5\nexec {shlex.quote(str(packaged))} \"$@\"\n")
    assert code == 0 and proof_of_execution.exists(), result.get("annotations")
    assert [a["message"] for a in result["stepResults"][1]["annotations"]] == ["*** visible"]


def check_masking_failure(runner, root):
    work = root / "masking"
    work.mkdir()
    message = work / "job.json"
    report = work / "result.json"

    def invoke(pattern, script, *, variables=None):
        entry = step(REMOTE_STEP_ID, ("script", script), ("shell", "bash"))
        entry["contextName"] = "test"
        hints = [{"type": 2, "value": pattern}] if isinstance(pattern, str) else pattern
        job = {"jobId": JOB_ID, "steps": [entry], "mask": hints, "variables": variables or {},
               "jobOutputs": mapping(("value", expression("steps.test.outputs.value")))}
        message.write_text(json.dumps(job))
        return subprocess.run([runner, "worker", message, work, report], cwd=work, capture_output=True,
                              timeout=35, text=True, env={"PATH": os.environ["PATH"], "HOME": str(root)})

    # Each failure sends only an allowlisted phase to the listener. A
    # partially configured masker must never let a step run.
    sentinel = "synthetic-private-pattern"
    for hints, variables, phase in [
        ([], {"system.workflowFileFullPath": None}, "failed to decode secret variable metadata"),
        ([], {sentinel: None}, "failed to decode secret variable metadata"),
        (sentinel + "[", {}, "failed to compile a masking expression"),
        ("(?>" + sentinel + ")", {}, "failed to compile a masking expression"),
        ([{"type": sentinel}], {}, "failed to decode a masking hint type"),
        ([{"type": 2, "value": {sentinel: True}}], {}, "failed to decode a masking expression"),
        ([{"type": 2, "value": sentinel + str(i)} for i in range(65)], {}, "exceeded the masking expression limit"),
        (sentinel + ("a" * 65536), {}, "exceeded the masking expression limit"),
        ([], {"system.accessToken": {"isSecret": sentinel}}, "failed to decode secret variable metadata"),
    ]:
        child = invoke(hints, "touch unexpected", variables=variables)
        assert child.returncode and not (work / "unexpected").exists()
        result = report.read_text()
        assert sentinel not in child.stderr + child.stdout + result
        assert json.loads(result) == {"annotations": [{"level": "failure", "message": f"Runner.Worker {phase}."}]}
        report.unlink()

    # Default and unknown integer enum members are not regular expressions.
    # Null and empty Regex values are no-ops, and a duplicate costs one slot.
    hints = [{"value": "["}, {"Type": 0}, {"type": -1}, {"type": 73}, {"type": "Variable", "value": "["},
             {"Type": 2}, {"Type": "Regex", "Value": None}, {"Type": " 2 ", "Value": ""}]
    hints += [{"Type": "rEgEX", "Value": r"(?i:demo)\-\d{3}"}] * 65
    child = invoke(hints, "echo '::warning::DEMO-123 / hidden-value / keep'",
                   variables={"secret": {"isSecret": 1, "value": "hidden-value"}})
    assert child.returncode == 0, child.stderr
    result = report.read_text()
    assert "DEMO-123" not in result and "hidden-value" not in result
    assert [a["message"] for a in json.loads(result)["stepResults"][1]["annotations"]] == ["*** / *** / keep"]
    report.unlink()

    # .NET anchors, escapes, named capture, Unicode boundaries and the
    # literal regex source are all independently covered.
    hints = [{"type": "2", "value": pattern} for pattern in (
        r"\Aabsolute\-start", r"absolute\-end\z", r"\bélève\b", r"(?'id'hi)\k'id'",
        r"(?i)(?s)quoted\#tag", r"visible\+\+",
    )]
    child = invoke(hints, r"echo '::warning::absolute-start / élève / hihi / QUOTED#TAG / visible\+\+ / absolute-end'")
    assert child.returncode == 0, child.stderr
    assert [a["message"] for a in json.loads(report.read_text())["stepResults"][1]["annotations"]] == [
        "*** / *** / *** / *** / *** / ***"]
    report.unlink()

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


def check_raw_responses(server, run):
    # The same valid control appears in three non-JSON responses. Only the
    # last poll may stop the listener, even when its length is unknown.
    shutdown = json.dumps({"messageType": "RunnerShutdown", "body": "{}"}).encode()
    server.raw_polls = [
        ("text/plain", shutdown, True),
        ("application/octet-stream", b"\xff", False),
        (None, shutdown, True),
        ("application/problem+json", shutdown, False),
        ("application/json", b"{", True),
        ("application/json", b"", True),
        ("application/json", b"null", False),
        ("ApPlIcAtIoN/JsOn; charset=UTF-8", shutdown, False),
    ]
    count = len(server.raw_polls)
    before = len(server.calls)
    assert "Job " not in run("run", "--once", timeout=15)
    assert not server.raw_polls, "a non-JSON response dispatched a control"
    calls = server.calls[before:]
    assert calls.count(("GET", "/broker/message")) == count
    assert calls.count(("POST", "/broker/session")) == 1
    assert ("POST", "/broker/acknowledge") not in calls
    assert ("POST", "/run/acquirejob") not in calls

    # Never poll with an ID from a non-JSON session response.
    server.binary_session = True
    try:
        before = len(server.calls)
        run("run", "--once", expected=1, timeout=15)
        assert ("GET", "/broker/message") not in server.calls[before:]
    finally:
        server.binary_session = False


def main():
    runner = Path(sys.argv[1]).resolve(strict=True)
    raw_only = sys.argv[2:] == ["--raw-responses-only"]
    registration_only = sys.argv[2:] == ["--registration-only"]
    container_hooks_only = sys.argv[2:] == ["--container-hooks-only"]
    container_services_only = sys.argv[2:] == ["--container-services-only"]
    workspace_only = sys.argv[2:] == ["--workspace-only"]
    action_dockerfiles_only = sys.argv[2:] == ["--action-dockerfiles-only"]
    with tempfile.TemporaryDirectory() as temporary, ProtocolServer(temporary, Fixture) as server:
        root = server.root
        if sys.argv[2:] == ["--results-delivery-only"]:
            check_results_delivery(runner, root)
            print("Rattle Results delivery smoke tests passed.")
            return
        if sys.argv[2:] == ["--github-context-only"]:
            check_github_context(runner, root)
            print("Rattle GitHub context smoke tests passed.")
            return
        if not (raw_only or registration_only or container_hooks_only or container_services_only or workspace_only or action_dockerfiles_only):
            check_action_roots(runner, root)
            check_artifact_files(runner, root)
            check_masking_failure(runner, root)
            check_masking_startup(runner, root)
            check_worker_startup(runner, root)
            check_script_defaults(runner, root)
            check_runner_context(runner, root)
            check_github_context(runner, root)
            check_results_delivery(runner, root)
            check_finalization(runner, root)
        fake_bin = root / "bin"
        fake_bin.mkdir()
        docker = fake_bin / "docker"
        docker.write_text('''#!/usr/bin/env python3
import base64
import json
import os
from pathlib import Path
import stat
import sys

sys.stderr = (Path(__file__).resolve().parent.parent / "docker-fixture.trace").open("a")
assert not any("fixture-repo-token" in arg for arg in sys.argv)
service_case = os.environ.get("RATTLE_SERVICE_CASE", "")
version_case = os.environ.get("RATTLE_DOCKER_VERSION_CASE", "")
action_selection_case = os.environ.get("RATTLE_ACTION_DOCKERFILE_CASE", "")
action_selection_trace = Path(os.environ.get("RATTLE_ACTION_DOCKERFILE_TRACE", "docker-action-selection.jsonl"))

def service_event(*event):
    if service_case:
        with Path("docker-service-events.jsonl").open("a") as trace:
            trace.write(json.dumps(event) + "\\n")

def version_case_event(*event):
    if version_case:
        with Path("docker-preflight-events.jsonl").open("a") as trace:
            trace.write(json.dumps(event) + "\\n")

def service_alias(container_id):
    for alias in ("cache", "db"):
        if container_id == alias + "-fixture":
            return alias
    return None

fixture_root = Path(__file__).resolve().parent.parent
work_root = fixture_root / "_work"
host_workspace = work_root / "demo" / "demo"
command_file_keys = ("GITHUB_OUTPUT", "GITHUB_STATE", "GITHUB_PATH", "GITHUB_ENV",
                     "GITHUB_ARTIFACTS", "GITHUB_ARTIFACTS_LIST", "GITHUB_STEP_SUMMARY")

def assert_job_container_mounts(arguments):
    mounts = {}
    for index, flag in enumerate(arguments):
        if flag != "--mount":
            continue
        fields = dict(item.partition("=")[::2] for item in arguments[index + 1].split(","))
        assert fields["type"] == "bind"
        target = fields["target"]
        assert target not in mounts and target.startswith("/")
        assert ("readonly" in fields) == target.startswith("/__e/"), target
        mounts[target] = fields["source"]
    temp = Path(mounts["/__w/_temp"])
    assert temp.is_absolute() and temp.name == "report.json.scratch"
    expected = {
        "/__w/demo/demo": str(host_workspace),
        "/__w/_temp": str(temp),
        "/github/home": str(temp / "_github_home"),
        "/github/workflow": str(temp / "_github_workflow"),
        "/__w/_tool": str(work_root / "_tool"),
    }
    for name in ["node24", "node24_alpine"]:
        target = "/__e/" + name
        if name == "node24_alpine" and target not in mounts:
            continue
        source = mounts[target]
        assert source.endswith("/externals/" + name) and Path(source).is_dir(), target
        expected[target] = source
    assert mounts == expected, mounts
    return mounts


def reverse_path(value, mounts):
    if not isinstance(value, str):
        return value
    if value == "/__w/demo" or value.startswith("/__w/demo/"):
        return str(work_root / "demo") + value[len("/__w/demo"):]
    for target, source in sorted(mounts.items(), key=lambda item: len(item[0]), reverse=True):
        if value == target or value.startswith(target + "/"):
            return source + value[len(target):]
    return value

def local_job_environment(environment, mounts):
    local = dict(environment)
    path_keys = {"HOME", "RUNNER_WORKSPACE", "GITHUB_WORKSPACE", "RUNNER_TEMP", "GITHUB_EVENT_PATH", *command_file_keys}
    for key in path_keys:
        if key in local:
            local[key] = reverse_path(local[key], mounts)
    if local.get("PATH"):
        local["PATH"] = os.pathsep.join(reverse_path(item, mounts) for item in local["PATH"].split(os.pathsep))
    return local

if sys.argv[1] == "version":
    if sys.argv[2:] == ["--format", "{{.Server.APIVersion}}"]:
        probe = "server"
    elif sys.argv[2:] == ["--format", "{{.Client.APIVersion}}"]:
        probe = "client"
    else:
        raise AssertionError(sys.argv)
    server_output, client_output = "\\nv1.35.0\\n", "1.22\\n"
    exit_code = 0
    if version_case == "old-server":
        server_output, client_output = "1.34.99\\n", "1.99\\n"
    elif version_case == "invalid-server":
        server_output, client_output = "not-an-api-version\\n", "1.99\\n"
    elif version_case == "missing-server":
        server_output, client_output = "", "1.99\\n"
    elif version_case == "failed-server" and probe == "server":
        exit_code = 43
    elif version_case == "space-first":
        server_output = " \\r\\nv1.35\\n"
    elif version_case == "overflow":
        server_output = "cli 1.35.2147483648 (1.90)\\n"
    elif version_case == "empty-client":
        client_output = ""
    elif version_case == "failed-client" and probe == "client":
        client_output, exit_code = "", 42
    output = server_output if probe == "server" else client_output
    if probe == "server":
        # The fixture's exception trace uses sys.stderr separately.
        os.write(2, b"warning about outdated API 1.13" + bytes([10]))
    with Path("docker-version-probes.jsonl").open("a") as trace:
        trace.write(json.dumps([probe, exit_code, output]) + "\\n")
    service_event("version", probe, exit_code)
    version_case_event("version", probe, exit_code)
    if output:
        sys.stdout.write(output)
    sys.exit(exit_code)

if sys.argv[1] == "--config":
    assert sys.argv[3:] == ["pull", "containers.pkg.github.com/acme/job:v1"]
    directory = Path(sys.argv[2])
    config = directory / "config.json"
    assert stat.S_IMODE(directory.stat().st_mode) == 0o700
    assert stat.S_IMODE(config.stat().st_mode) == 0o600
    auth = base64.b64encode(b"fixture-actor:fixture-repo-token").decode()
    assert json.loads(config.read_text()) == {"auths": {"containers.pkg.github.com": {"auth": auth}}}
    Path("fixture-pull-auth").write_text(str(directory))
    sys.exit(0)
if sys.argv[1:3] == ["network", "create"]:
    version_case_event("network-create")
    assert sys.argv[-1].startswith("github_network_")
    Path("fixture-network").write_text(sys.argv[-1])
    sys.exit(0)
if sys.argv[1:3] == ["network", "prune"]:
    version_case_event("network-prune")
    sys.exit(0)
if sys.argv[1:3] == ["network", "rm"]:
    version_case_event("network-remove")
    assert Path("fixture-network").read_text() == sys.argv[-1]
    Path("fixture-network-removed").touch()
    sys.exit(0)
if sys.argv[1] == "pull":
    version_case_event("pull", sys.argv[-1])
    assert sys.argv[-1] in ["fixture.example/cache:v1", "fixture.example/job:v1", "ghcr.io.example.com/acme/cache:v1"]
    if sys.argv[-1] == "ghcr.io.example.com/acme/cache:v1":
        assert not Path(Path("fixture-pull-auth").read_text()).exists()
        Path("fixture-anonymous-pull").touch()
    sys.exit(0)
if sys.argv[1] == "create":
    version_case_event("create")
    assert "github_network_" in sys.argv[sys.argv.index("--network") + 1]
    published = [sys.argv[i + 1] for i, arg in enumerate(sys.argv) if arg == "-p"]
    if "fixture.example/cache:v1" in sys.argv or "ghcr.io.example.com/acme/cache:v1" in sys.argv:
        alias = sys.argv[sys.argv.index("--network-alias") + 1]
        assert published == ["8080", "53/udp", "8080/tcp"], published
        if service_case and alias == "cache":
            assert sys.argv[sys.argv.index("--entrypoint") + 1] == "serve"
            assert sys.argv[-3:] == ["fixture.example/cache:v1", "--port", "8080"]
        service_event("create", alias)
        print(alias + "-fixture")
    else:
        assert "fixture.example/job:v1" in sys.argv or "containers.pkg.github.com/acme/job:v1" in sys.argv
        assert published == ["9090", "88"], published
        mounts = assert_job_container_mounts(sys.argv[2:])
        env_file = Path(sys.argv[sys.argv.index("--env-file") + 1])
        assert "HOME=/github/home" in env_file.read_text().splitlines()
        assert not any(Path(source) in env_file.parents for source in mounts.values())
        (fixture_root / "job-container-mounts.json").write_text(json.dumps(mounts))
        print("job-fixture")
    sys.exit(0)
if sys.argv[1] in ["start", "rm"]:
    version_case_event(sys.argv[1], sys.argv[-1])
    assert sys.argv[-1] in ["cache-fixture", "db-fixture", "job-fixture"]
    alias = service_alias(sys.argv[-1])
    service_event("start" if sys.argv[1] == "start" else "remove", alias or sys.argv[-1])
    sys.exit(0)
if sys.argv[1] == "ps":
    version_case_event("ps")
    ps_arguments = " ".join(sys.argv)
    id_filter = ps_arguments.find("id=")
    container_id = ps_arguments[id_filter + 3:].split()[0] if id_filter >= 0 else sys.argv[-1]
    # Model the service as absent from the running-only query. The worker
    # should report a warning and continue to service port/health handling.
    running = not service_case or container_id != "cache-fixture"
    status_filter = "status=running" in ps_arguments
    service_event("ps", container_id, status_filter, running)
    if status_filter and running:
        print(container_id + " Up 5 seconds")
    elif not status_filter:
        print(container_id + " Exited (0) 1 second ago")
    sys.exit(0)
if sys.argv[1] == "logs":
    version_case_event("logs")
    service_event("logs", sys.argv[-1])
    sys.exit(0)
if sys.argv[1] == "inspect":
    version_case_event("inspect")
    container_id = sys.argv[-1]
    options = " ".join(sys.argv[2:-1])
    alias = service_alias(container_id)
    if ".State.Health.Status" in options:
        if service_case:
            statuses = {
                "empty-first": {"cache": [""], "db": ["healthy"]},
                "mixed-healthy": {"cache": ["HeAlThY"], "db": [""]},
                "starting-empty": {"cache": ["StArTiNg", ""], "db": ["healthy"]},
            }
            sequence = statuses[service_case][alias]
            counter = Path(".service-health-" + alias)
            index = int(counter.read_text()) if counter.exists() else 0
            status = sequence[min(index, len(sequence) - 1)]
            counter.write_text(str(index + 1))
            service_event("health", alias, status)
            if status:
                print(status)
        elif Path("unhealthy-service").exists():
            print("unhealthy")
        else:
            print("healthy")
    elif sys.argv[-1] == "job-fixture" and ".Config.Env" in options:
        if service_case == "empty-first":
            print("path=/wrong-case")
        else:
            print("PATH=/usr/bin:/bin")
            print("PATH=/ignored")
    elif ".State.Status" in options or ".State.Running" in options:
        print("running")
    else:
        print("running")
    sys.exit(0)
if sys.argv[1] == "port":
    version_case_event("port")
    container_id = sys.argv[2]
    alias = service_alias(container_id)
    assert alias is not None
    service_event("port", alias)
    if service_case and alias == "cache":
        print("8080/tcp -> 0.0.0.0:18080")
        print("http/tcp -> 0.0.0.0:19080")
        print("9099/tcp -> :10001")
        print("8080/udp -> [::]:28080")
    elif service_case and alias == "db":
        print("8080/tcp -> 10.0.0.8:38080")
    else:
        print("8080/tcp -> 0.0.0.0:18080")
    sys.exit(0)
if sys.argv[1] == "exec":
    version_case_event("exec")
    if sys.argv[2:] == ["job-fixture", "test", "-f", "/etc/alpine-release"]:
        sys.exit(1)
    assert sys.argv[2] == "--workdir"
    arguments = sys.argv[4:]
    # docker exec inherits HOME from the env file checked at create.
    forwarded = {"HOME": "/github/home"}
    while arguments[0] == "-e":
        forwarded[arguments[1]] = os.environ[arguments[1]]
        arguments = arguments[2:]
    assert arguments[0] == "job-fixture" and arguments[1] == "sh"
    assert "GITHUB_OUTPUT" in forwarded
    assert "GITHUB_ARTIFACTS" in forwarded and "GITHUB_ARTIFACTS_LIST" in forwarded
    assert sys.argv[3] == "/__w/demo/demo", sys.argv[3]
    mounts = json.loads((fixture_root / "job-container-mounts.json").read_text())
    host_temp = Path(mounts["/__w/_temp"])
    assert forwarded["HOME"] == "/github/home"
    assert forwarded["RUNNER_WORKSPACE"] == "/__w/demo"
    assert forwarded["GITHUB_WORKSPACE"] == "/__w/demo/demo"
    assert forwarded["RUNNER_TEMP"] == "/__w/_temp"
    assert forwarded["GITHUB_EVENT_PATH"] == "/github/workflow/event.json"
    assert Path(reverse_path(forwarded["GITHUB_EVENT_PATH"], mounts)).read_text() == "fixture-event"
    for key in command_file_keys:
        assert forwarded[key].startswith("/__w/_temp/_runner_file_commands/"), (key, forwarded[key])
        host_file = Path(reverse_path(forwarded[key], mounts))
        assert host_file.parent == host_temp / "_runner_file_commands", host_file
        assert host_file.is_file(), host_file
    script_arguments = arguments[2:]
    assert any("/__w/_temp/" in argument for argument in script_arguments), script_arguments
    assert not any(str(work_root) in argument for argument in script_arguments), script_arguments
    local_arguments = [arguments[1], *(reverse_path(argument, mounts) for argument in script_arguments)]
    for argument in script_arguments:
        if argument.startswith("/__w/_temp/"):
            assert Path(reverse_path(argument, mounts)).is_file(), argument
    os.chdir(reverse_path(sys.argv[3], mounts))
    os.execvpe(arguments[1], local_arguments, local_job_environment({**os.environ, **forwarded}, mounts))
if sys.argv[1] == "build":
    assert sys.argv[2] == "--tag" and sys.argv[3].startswith("rattle-action:")
    assert sys.argv[4] == "--file" and Path(sys.argv[5]).read_text() == "FROM scratch\\n"
    assert Path(sys.argv[6]) == Path(sys.argv[5]).parent
    if action_selection_case:
        with action_selection_trace.open("a") as trace:
            trace.write(json.dumps(["build", action_selection_case, str(Path(sys.argv[5]).resolve()), sys.argv[3]]) + "\\n")
    Path("built-fixture").write_text(sys.argv[3])
    sys.exit(0)
if sys.argv[1:3] == ["image", "rm"]:
    if action_selection_case:
        with action_selection_trace.open("a") as trace:
            trace.write(json.dumps(["remove", sys.argv[3]]) + "\\n")
        sys.exit(0)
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
if action_selection_case:
    if action_selection_case == "only-lower":
        assert environment["INPUT_EXTRA"] == "retained"
        assert environment["INPUT_ENTRYPOINT"] == "/bin/tool"
        assert environment["INPUT_ARGS"] == 'one "two words"'
    with action_selection_trace.open("a") as trace:
        trace.write(json.dumps(["run", action_selection_case, entrypoint, arguments]) + "\\n")
    sys.exit(0)
assert len(mounts) == 5 and all(mount.startswith("type=bind,src=") for mount in mounts)
bindings = {mount.split(",dst=")[1]: Path(mount.split(",")[1].removeprefix("src=")) for mount in mounts}
assert list(bindings) == ["/github/runner_temp", "/github/home", "/github/workflow",
                          "/github/file_commands", "/github/workspace"]
tmp = bindings["/github/runner_temp"]
assert bindings["/github/home"] == tmp / "_github_home"
assert bindings["/github/workflow"] == tmp / "_github_workflow"
assert bindings["/github/file_commands"] == tmp / "_runner_file_commands"
assert environment["HOME"] == "/github/home" and environment["RUNNER_TEMP"] == "/github/runner_temp"
assert environment["GITHUB_EVENT_PATH"] == "/github/workflow/event.json"
assert (bindings["/github/workflow"] / "event.json").read_text() == "fixture-event"
for suffix in ("OUTPUT", "STATE", "PATH", "ENV", "ARTIFACTS", "ARTIFACTS_LIST", "STEP_SUMMARY"):
    key = "GITHUB_" + suffix
    projected = Path(environment[key])
    assert projected.parent == Path("/github/file_commands")
    host_file = bindings["/github/file_commands"] / projected.name
    assert host_file == Path(os.environ[key]) and host_file.is_file()
    environment[key] = str(host_file)
assert all("fixture-launch-token" not in arg for arg in sys.argv)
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
        if not (registration_only or raw_only) and (action_dockerfiles_only or not (container_hooks_only or container_services_only or workspace_only)):
            check_action_dockerfile_selection(runner, root, fake_bin)
        if action_dockerfiles_only:
            print("Rattle action Dockerfile selection smoke tests passed.")
            return
        server.fail = False
        server.cancel = False
        server.container_job = False
        server.refreshed = False
        server.busy_refresh = False
        server.controls = []
        server.delete_status = 204
        server.acknowledge_not_found = False
        server.sent_unknown = False
        server.allow_updates = False
        server.update_offers = []
        server.package_actions = False
        server.preflight = ""
        server.quoted_enums = False
        server.reject_progress = False
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def run(*arguments, jit_config=None, hook=None, success=True, hosted="", version="", expected=None,
                inputs=None, timeout=75):
            environment = {**os.environ, "ACTIONS_RUNNER_INPUT_TOKEN": " local-fixture-token ",
                           "actions_runner_input_WindowsLogonPassword": "input-do-not-report",
                           "ACTIONS_runner_INPUT_blank": "  ", "Actions_Runner_Explicitly_Unrelated": "retained",
                           "ACTIONS_RUNNER_INPUT_UNKNOWN": "input-do-not-report",
                           "_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF": "1",
                           "ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED": hosted,
                           "ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE": version,
                           "RATTLE_SERVICE_CASE": getattr(server, "service_case", "") or "",
                           "RATTLE_DOCKER_VERSION_CASE": getattr(server, "docker_version_case", "") or "",
                           "ACTIONS_SERVICE_CONTAINER_COMMAND": "$true" if getattr(server, "service_case", None) else "",
                           "PATH": f"{fake_bin}:{os.environ['PATH']}"}
            if server.preflight == "file":
                for key in ("GITHUB_RUN_NUMBER", "GITHUB_HEAD_REF", "GITHUB_BASE_REF", "GITHUB_RETENTION_DAYS"):
                    environment.pop(key, None)
            environment.pop("ACTIONS_RUNNER_INPUT_JITCONFIG", None)
            if jit_config is not None:
                environment["Actions_Runner_Input_JitConfig"] = f" {jit_config}\t"
            environment.update(inputs or {})
            if hook is not None:
                bundled = runner.parent.parent / "externals/node24/bin"
                if (bundled / "node").is_file():
                    environment["PATH"] = f"{bundled}:{environment['PATH']}"
                environment["ACTIONS_RUNNER_CONTAINER_HOOKS"] = str(hook)
                environment["ACTIONS_RUNNER_HOOK_JOB_STARTED"] = str(root / "job-started.sh")
                environment["ACTIONS_RUNNER_HOOK_JOB_COMPLETED"] = str(root / "job-completed.sh")
            child = subprocess.run([runner, *arguments], cwd=root, env=environment,
                                   capture_output=True, text=True, timeout=timeout)
            assert "input-do-not-report" not in child.stdout + child.stderr
            if server.errors:
                raise AssertionError(child.stdout + child.stderr) from server.errors[0]
            if server.preflight:
                assert "fixture-untrusted-sentinel" not in child.stderr + child.stdout
                if server.preflight in FAILURE_MESSAGES:
                    assert f"runner: {FAILURE_MESSAGES[server.preflight]}" in child.stderr.splitlines()
            if expected is not None:
                assert child.returncode == expected, f"expected {expected}, got {child.returncode}: {child.stderr}"
            else:
                assert (child.returncode == 0) == success, f"{arguments[0]} exited {child.returncode}: {child.stderr}"
            return child.stdout

        def check_container_service_case(case, *, success):
            server.container_job = "services"
            server.service_case = case
            server.docker_version_case = ""
            service_work = workspace(root)
            for name in ("docker-service-events.jsonl", "docker-version-probes.jsonl",
                         "fixture-network-removed", "service-case-step-ran", "job-fields.json"):
                marker = service_work / name
                if marker.exists():
                    marker.unlink()
            for counter in service_work.glob(".service-health-*"):
                counter.unlink()

            # Process success is separate from the delivered job conclusion.
            try:
                output = run("run", "--once", timeout=90)
            except AssertionError as error:
                traces = list(root.rglob("docker-fixture.trace"))
                detail = "\n".join(path.read_text() for path in traces) if traces else "docker trace was not created"
                raise AssertionError(f"{error}\nfake docker trace:\n{detail}") from error
            assert ("Job succeeded." if success else "Job failed.") in output
            assert (service_work / "fixture-network-removed").is_file()
            step_ran = (service_work / "service-case-step-ran").is_file()
            assert step_ran == success
            if case == "mixed-healthy":
                inspect_job_fields(root, hook=False)

            events = [json.loads(line) for line in
                      (service_work / "docker-service-events.jsonl").read_text().splitlines()]
            assert events[:2] == [["version", "server", 0], ["version", "client", 0]], events[:2]
            version_probes = [json.loads(line) for line in
                              (service_work / "docker-version-probes.jsonl").read_text().splitlines()]
            assert version_probes[0][2] == "\nv1.35.0\n", version_probes[0]
            assert version_probes[1][2] == "1.22\n", version_probes[1]
            starts = {event[1]: index for index, event in enumerate(events)
                      if event[0] == "start" and event[1] in ("cache", "db")}
            ports = {event[1]: index for index, event in enumerate(events)
                     if event[0] == "port" and event[1] in ("cache", "db")}
            assert set(starts) == set(ports) == {"cache", "db"}
            start_order = [event[1] for event in events
                           if event[0] == "start" and event[1] in ("cache", "db")]
            assert len(start_order) == 2 and set(start_order) == {"cache", "db"}
            for index, alias in enumerate(start_order):
                assert starts[alias] < ports[alias]
                if index + 1 < len(start_order):
                    assert ports[alias] < starts[start_order[index + 1]]
            first_health = next(index for index, event in enumerate(events) if event[0] == "health")
            assert max(ports.values()) < first_health

            # The worker reports the missing cache row on the setup record.
            assert [event for event in events if event[:2] == ["ps", "cache-fixture"] and event[2]] == [
                ["ps", "cache-fixture", True, False],
            ]
            removed = [event[1] for event in events if event[0] == "remove"]
            assert sorted(removed) == ["cache", "db", "job-fixture"], removed

            health = [(event[1], event[2]) for event in events if event[0] == "health"]
            expected_health = {
                "empty-first": [("cache", ""), ("db", "healthy")],
                "mixed-healthy": [("cache", "HeAlThY"), ("db", "")],
                "starting-empty": [("cache", "StArTiNg"), ("cache", ""), ("db", "healthy")],
            }
            assert health == expected_health[case]

        def check_container_services():
            check_container_service_case("empty-first", success=True)
            check_container_service_case("mixed-healthy", success=True)
            check_container_service_case("starting-empty", success=False)
            server.service_case = ""
            server.container_job = False

        def check_container_version_cases():
            service_work = workspace(root)
            server.container_job = "version"
            server.service_case = ""

            def reset_case(case):
                server.docker_version_case = case
                for name in ("docker-version-probes.jsonl", "docker-preflight-events.jsonl",
                             "docker-version-case-ran", "fixture-network-removed"):
                    (service_work / name).unlink(missing_ok=True)

            reset_case("empty-client")
            output = run("run", "--once", timeout=90)
            assert "Job succeeded." in output
            assert (service_work / "docker-version-case-ran").is_file()
            probes = [json.loads(line) for line in
                      (service_work / "docker-version-probes.jsonl").read_text().splitlines()]
            assert [(item[0], item[1]) for item in probes] == [("server", 0), ("client", 0)], probes
            assert probes[0][2] == "\nv1.35.0\n", probes[0]
            assert probes[1][2] == "", probes[1]
            events = [json.loads(line) for line in
                      (service_work / "docker-preflight-events.jsonl").read_text().splitlines()]
            assert events[:2] == [["version", "server", 0], ["version", "client", 0]], events
            assert any(event[0] == "network-create" for event in events), events

            for case in ("old-server", "invalid-server", "space-first", "overflow",
                         "missing-server", "failed-server", "failed-client"):
                reset_case(case)
                output = run("run", "--once", timeout=90)
                assert "Job failed." in output
                assert not (service_work / "docker-version-case-ran").exists()
                probes = [json.loads(line) for line in
                          (service_work / "docker-version-probes.jsonl").read_text().splitlines()]
                expected = [("server", 43 if case == "failed-server" else 0)]
                # The source checks for a nonempty server row before the
                # client command. Version parsing happens after that command.
                if case not in ("missing-server", "failed-server"):
                    expected.append(("client", 42 if case == "failed-client" else 0))
                assert [(item[0], item[1]) for item in probes] == expected, (case, probes)
                events = [json.loads(line) for line in
                          (service_work / "docker-preflight-events.jsonl").read_text().splitlines()]
                assert events == [["version", *probe] for probe in expected], (case, events)
                assert not (service_work / "fixture-network-removed").exists()

            server.docker_version_case = ""
            server.container_job = False

        def check_workspace_preparation():
            work_root = root / "_work"
            old_run = "2000-01-01T00:00:00Z"

            def seed_tracking(repository, pipeline, workspace_directory, repositories):
                data = {
                    "repositoryName": repository,
                    "pipelineDirectory": pipeline,
                    "workspaceDirectory": workspace_directory,
                    "repositories": {
                        name: {"repositoryPath": path, "lastRunOn": old_run}
                        for name, path in repositories.items()
                    },
                    "lastRunOn": old_run,
                }
                tracking_file = work_root / "_PipelineMapping" / Path(repository) / "PipelineFolder.json"
                tracking_file.parent.mkdir(parents=True, exist_ok=True)
                tracking_file.write_bytes(b"\xef\xbb\xbf" + json.dumps(data).encode())
                return tracking_file

            def read_tracking(path):
                return json.loads(path.read_bytes().decode("utf-8-sig"))

            def invoke(repository, workspace_directory, *, clean=None, failed=False):
                server.workspace_case = repository.rsplit("/", 1)[1]
                server.workspace_repository = repository
                server.workspace_clean = clean
                server.workspace_case_failure = failed
                server.container_job = False
                server.service_case = ""
                server.fail = False
                server.cancel = False
                server.preflight = ""
                marker = work_root / workspace_directory / "workspace-case-ran"
                assert not marker.exists()
                probe = "touch workspace-case-ran"
                if server.workspace_case == "all":
                    probe = ('test "$GITHUB_WORKSPACE" = "$RUNNER_WORKSPACE/tree/relocated" && '
                             "touch workspace-case-ran")
                server.workspace_probe = probe
                try:
                    output = run("run", "--once", timeout=90)
                except subprocess.TimeoutExpired:
                    if server.errors:
                        raise AssertionError(f"workspace loopback fixture failed: {server.calls[-8:]}") from server.errors[0]
                    raise
                assert ("Job failed." if failed else "Job succeeded.") in output
                assert marker.is_file() is not failed
                return marker

            # A new repository gets the stock work-relative pipeline layout.
            default_repo = "acme/fresh"
            default_workspace = "fresh/fresh"
            default_marker = invoke(default_repo, default_workspace)
            default_file = work_root / "_PipelineMapping/acme/fresh/PipelineFolder.json"
            default_config = read_tracking(default_file)
            assert default_config["repositoryName"] == default_repo
            assert default_config["pipelineDirectory"] == "fresh"
            assert default_config["workspaceDirectory"] == default_workspace
            assert default_config["repositories"][default_repo]["repositoryPath"] == default_workspace
            assert default_config["lastRunOn"] and default_marker.is_file()

            # A BOM-prefixed seeded config with a relocated workspace and a
            # second repository retains both tracked directories and files.
            outputs_repo = "acme/outputs"
            outputs_pipeline = "outputs"
            outputs_workspace = outputs_pipeline + "/relocated"
            outputs_second = outputs_pipeline + "/second"
            outputs_file = seed_tracking(outputs_repo, outputs_pipeline, outputs_workspace,
                                         {outputs_repo: outputs_workspace, "acme/second": outputs_second})
            outputs_root = work_root / outputs_pipeline
            for relative in (outputs_workspace, outputs_second, outputs_pipeline + "/untracked"):
                (work_root / relative).mkdir(parents=True, exist_ok=True)
            (work_root / outputs_workspace / "tracked.txt").write_text("workspace")
            (work_root / outputs_second / "tracked.txt").write_text("second")
            (outputs_root / "direct-kept.txt").write_text("kept")
            (outputs_root / "another-direct-file.txt").write_text("kept too")
            (work_root / outputs_pipeline / "untracked" / "remove.txt").write_text("remove")
            invoke(outputs_repo, outputs_workspace, clean="outputs")
            assert (work_root / outputs_workspace / "tracked.txt").read_text() == "workspace"
            assert (work_root / outputs_second / "tracked.txt").read_text() == "second"
            assert not (outputs_root / "untracked").exists()
            assert (outputs_root / "direct-kept.txt").read_text() == "kept"
            assert (outputs_root / "another-direct-file.txt").read_text() == "kept too"
            assert read_tracking(outputs_file)["lastRunOn"] != old_run

            # Resource cleaning recreates every tracked repository directory.
            resources_repo = "acme/resources"
            resources_pipeline = "resources"
            resources_workspace = resources_pipeline + "/current"
            resources_second = resources_pipeline + "/second"
            seed_tracking(resources_repo, resources_pipeline, resources_workspace,
                          {resources_repo: resources_workspace, "acme/resources-second": resources_second})
            for relative in (resources_workspace, resources_second):
                (work_root / relative).mkdir(parents=True, exist_ok=True)
                (work_root / relative / "old.txt").write_text("remove")
            invoke(resources_repo, resources_workspace, clean="resources")
            assert (work_root / resources_workspace).is_dir()
            assert (work_root / resources_workspace / "workspace-case-ran").is_file()
            assert not (work_root / resources_workspace / "old.txt").exists()
            assert (work_root / resources_second).is_dir()
            assert not (work_root / resources_second / "old.txt").exists()

            # Full cleaning removes the pipeline contents and recreates the
            # selected relocated workspace before the job step runs.
            all_repo = "acme/all"
            all_pipeline = "all"
            all_workspace = all_pipeline + "/tree/relocated"
            all_second = all_pipeline + "/second"
            seed_tracking(all_repo, all_pipeline, all_workspace,
                          {all_repo: all_workspace, "acme/all-second": all_second})
            (work_root / all_workspace).mkdir(parents=True)
            (work_root / all_second).mkdir()
            (work_root / all_pipeline / "pipeline-old.txt").write_text("remove")
            (work_root / all_workspace / "workspace-old.txt").write_text("remove")
            invoke(all_repo, all_workspace, clean="all")
            assert (work_root / all_pipeline).is_dir()
            assert not (work_root / all_pipeline / "pipeline-old.txt").exists()
            assert not (work_root / all_second).exists()
            assert not (work_root / all_workspace / "workspace-old.txt").exists()

            # Outputs cleaning requires its pipeline directory to exist.
            missing_repo = "acme/missing"
            missing_pipeline = "missing"
            missing_workspace = missing_pipeline + "/current"
            missing_file = seed_tracking(missing_repo, missing_pipeline, missing_workspace,
                                         {missing_repo: missing_workspace})
            invoke(missing_repo, missing_workspace, clean="outputs", failed=True)
            assert not (work_root / missing_pipeline).exists()
            assert read_tracking(missing_file)["workspaceDirectory"] == missing_workspace

            # A tracked path escaping the work directory must fail without
            # touching the canary outside it.
            escape_repo = "acme/escape"
            escape_pipeline = "escape"
            escape_workspace = escape_pipeline + "/current"
            escape_canary = root / "workspace-canary"
            escape_canary.mkdir()
            (escape_canary / "keep.txt").write_text("synthetic canary")
            seed_tracking(escape_repo, escape_pipeline, escape_workspace,
                          {escape_repo: "../workspace-canary"})
            (work_root / escape_pipeline).mkdir()
            invoke(escape_repo, escape_workspace, clean="resources", failed=True)
            assert (escape_canary / "keep.txt").read_text() == "synthetic canary"

            # A seeded pipelineDirectory must remain the repository's own
            # pipeline. clean=all must reject substitution before deleting a
            # canary in another pipeline under the same work directory.
            substitution_repo = "acme/substitute"
            substitution_workspace = "substitute/substitute"
            substitution_canary = work_root / "pipeline-canary"
            substitution_canary.mkdir()
            (substitution_canary / "keep.txt").write_text("synthetic pipeline canary")
            seed_tracking(substitution_repo, "pipeline-canary", substitution_workspace,
                          {substitution_repo: substitution_workspace})
            invoke(substitution_repo, substitution_workspace, clean="all", failed=True)
            assert (substitution_canary / "keep.txt").read_text() == "synthetic pipeline canary"

            # The metadata repository directory itself cannot redirect writes
            # through a symlink outside the runner work tree.
            symlink_repo = "acme/symlink"
            symlink_workspace = "symlink/symlink"
            metadata_canary = root / "metadata-canary"
            metadata_canary.mkdir()
            (metadata_canary / "keep.txt").write_text("synthetic metadata canary")
            metadata_dir = work_root / "_PipelineMapping/acme/symlink"
            metadata_dir.parent.mkdir(parents=True, exist_ok=True)
            metadata_dir.symlink_to(metadata_canary, target_is_directory=True)
            invoke(symlink_repo, symlink_workspace, failed=True)
            assert metadata_dir.is_symlink()
            assert (metadata_canary / "keep.txt").read_text() == "synthetic metadata canary"
            assert not (metadata_canary / "PipelineFolder.json").exists()

            # A tracked ancestor is resolved one directory at a time. A
            # link to a real directory must not grant permission to erase it.
            indirect = "indirect/linked/checkout"
            seed_tracking("acme/indirect", "indirect", indirect, {"acme/indirect": indirect})
            (work_root / "indirect").mkdir()
            (escape_canary / "checkout").mkdir()
            (escape_canary / "checkout/keep.txt").write_text("untouched")
            (work_root / "indirect/linked").symlink_to(escape_canary, target_is_directory=True)
            invoke("acme/indirect", indirect, clean="resources", failed=True)
            assert (escape_canary / "checkout/keep.txt").read_text() == "untouched"

            # Preflight a missing checkout before removing other outputs.
            absent = "absent/current"
            seed_tracking("acme/absent", "absent", absent, {"acme/absent": absent})
            remains = work_root / "absent/preserve"
            remains.mkdir(parents=True)
            (remains / "file").write_text("kept")
            invoke("acme/absent", absent, clean="outputs", failed=True)
            assert (remains / "file").read_text() == "kept"

            server.workspace_case = ""
            del server.workspace_repository
            server.workspace_clean = None
            server.workspace_probe = ""
            server.workspace_case_failure = False

        try:
            if registration_only:
                check_admin_registration(server, root, run)
                print("Rattle admin registration smoke tests passed.")
                return
            if raw_only or container_hooks_only or container_services_only or workspace_only:
                run("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", "local-fixture",
                    "--labels", "fixture,FIXTURE,,linux,LINUX,Été,été, leading",
                    inputs={"actions_runner_input_ephemeral": "1",
                            "Actions_Runner_Input_DisableUpdate": " TrUe ",
                            "ACTIONS_RUNNER_INPUT_NAME": "overridden"})
                # Skip the startup retry/failure sequence exercised by the
                # broader smoke suite so this focused mode reaches its job
                # without the deliberate broker delays.
                server.refreshed = server.retried = server.expired = server.sent_unknown = True
                if raw_only:
                    check_raw_responses(server, run)
                    print("Rattle broker response smoke tests passed.")
                elif container_hooks_only:
                    check_container_hook_responses(server, root, run)
                    print("Rattle container hook smoke tests passed.")
                elif container_services_only:
                    check_container_services()
                    check_container_version_cases()
                    print("Rattle container service smoke tests passed.")
                else:
                    check_workspace_preparation()
                    print("Rattle workspace preparation smoke tests passed.")
                run("remove")
                return
            check_admin_registration(server, root, run)
            assert "connectivity check passed" in run("check", "--url", f"{server.origin}/acme/demo")
            assert "connectivity check passed" in run("check", "--url", f"{server.origin}/acme/demo",
                                                      "--pat", "fixture-check-pat")
            assert not (root / ".runner-rattle").exists()
            run("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", "local-fixture",
                "--labels", "fixture,FIXTURE,,linux,LINUX,Été,été, leading", inputs={"actions_runner_input_ephemeral": "1",
                    "Actions_Runner_Input_DisableUpdate": " TrUe ", "ACTIONS_RUNNER_INPUT_NAME": "overridden"})
            assert stat.S_IMODE((root / ".runner-rattle").stat().st_mode) == 0o700
            assert stat.S_IMODE((root / ".runner-rattle/key.pem").stat().st_mode) == 0o600
            run("run", "--startuptype", "--once", success=False)
            plain_version_trace = workspace(root) / "docker-version-probes.jsonl"
            plain_version_trace.unlink(missing_ok=True)
            assert "Job succeeded." in run("run", "--startupType", "service", inputs={"actions_runner_input_once": " tRue "})
            assert not plain_version_trace.exists(), "plain jobs must not run Docker version preflight"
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
            server.renew_errors = [(200, None), (200, b"{}"),
                                   (401, {"source": "actions-run-service", "statusCode": 404})]
            before = len(server.calls)
            run("run", "--once", success=False)
            rejected = server.calls[before:]
            assert len(oauth_requests(rejected)) == 1
            assert rejected.count(("POST", "/job/renewjob")) == 3
            assert ("POST", "/job/completejob") not in rejected
            assert not (workspace(root) / "step dir/ran").exists()
            # An intermediary's HTTP 404 is retryable. So are an untyped
            # renewal rejection and a completion error for an acquire-only code.
            server.acquire_errors = [(200, b"{}"), (404, {"source": "gateway", "statusCode": 404})]
            server.renew_errors = [(401, {"source": "actions-run-service", "code": 404})]
            server.complete_errors = [(429, {"source": "actions-run-service", "statusCode": 409})]
            before = len(server.calls)
            assert "Job succeeded." in run("run", "--once")
            retried = server.calls[before:]
            assert len(oauth_requests(retried)) == 1
            assert retried.count(("POST", "/run/acquirejob")) == 3
            assert retried.count(("POST", "/job/renewjob")) == 2
            assert retried.count(("POST", "/job/completejob")) == 2
            assert (workspace(root) / "step dir/ran").is_file()
            abandoned = workspace(root).parent / "untracked-output"
            abandoned.mkdir()
            server.fail = True
            assert "Job failed." in run("run", hosted="$TrUe", expected=102)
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
            check_container_services()

            server.cancel = "signal"
            interrupt_job(runner, root, lose_worker=False)
            cancellation_handler = workspace(root) / "cancellation-handler-ran"
            assert cancellation_handler.is_file()
            cancellation_handler.unlink()
            server.cancel = "broker"
            # Setup succeeded before cancellation. The administrator hook must
            # run once after the workflow's cancelled() step has finished.
            completion = root / "after-cancellation.sh"
            completion.write_text(
                'test -f "$GITHUB_WORKSPACE/cancellation-handler-ran" || exit 5\n'
                'printf c >> "$GITHUB_WORKSPACE/cancellation-hook"\n'
            )
            assert "Job canceled." in run("run", hosted="1", expected=103,
                                         inputs={"ACTIONS_RUNNER_HOOK_JOB_COMPLETED": str(completion)})
            assert (workspace(root) / "cancellation-hook").read_text() == "c"
            assert cancellation_handler.is_file()
            assert not (workspace(root) / "should-not-run").exists()
            if server.errors:
                raise server.errors[0]
            assert server.sent_unknown and server.busy_refresh
            assert len(server.assertions) == 13
            assert server.calls.count(("POST", "/broker/session")) == 12
            assert server.calls.count(("DELETE", "/broker/session")) == 11
            check_workspace_preparation()
            (workspace(root) / "cancel-ready").unlink()
            # Hosted shutdown cancels an in-flight worker and leaves the
            # message and session for the service. Control tags are exact.
            cancellation_handler.unlink()
            server.cancel = "shutdown"
            before = len(server.calls)
            assert "Job canceled." in run("run", "--once")
            assert cancellation_handler.is_file()
            assert server.calls[before:].count(("POST", "/job/completejob")) == 1
            assert ("DELETE", "/broker/session") not in server.calls[before:]
            (workspace(root) / "cancel-ready").unlink()
            server.controls = ["forcetokenrefresh", "runnerrefreshconfig", "rUnNeRsHuTdOwN"]
            before = len(server.calls)
            assert "Job " not in run("run", hosted="true", expected=0)
            assert not server.controls and len(oauth_requests(server.calls[before:])) == 1
            assert ("DELETE", "/broker/session") not in server.calls[before:]
            assert ("POST", "/broker/acknowledge") not in server.calls[before:]
            check_raw_responses(server, run)
            server.cancel = "worker-loss"
            interrupt_job(runner, root, lose_worker=True)
            (workspace(root) / "unhealthy-service").unlink()
            (workspace(root) / "fixture-network-removed").unlink()
            server.cancel = False
            # Run version probes after the unhealthy-service fixture and its
            # broker session counts have been checked and cleared.
            check_container_version_cases()
            check_container_hook_responses(server, root, run)
            assert not (workspace(root) / "fixture-network-removed").exists()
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
            # Typed acquisition errors end the current delivery. A different
            # HTTP status (even 401) must not turn this into an inner retry
            # with refreshed credentials. Only the accepted job may start.
            server.acquire_errors = [(401, {"source": "actions-run-service", "statusCode": 409}),
                                     (423, {"source": "actions-run-service", "statusCode": 422})]
            before = len(server.calls)
            assert "Job succeeded." in run("run", hosted="true", expected=100)
            deliveries = server.calls[before:]
            assert len(oauth_requests(deliveries)) == 1
            assert deliveries.count(("POST", "/broker/acknowledge")) == 3
            assert deliveries.count(("POST", "/run/acquirejob")) == 3
            assert deliveries.count(("POST", "/job/renewjob")) == 1
            assert deliveries.count(("POST", "/job/completejob")) == 1
            issuer = "actions-broker-listener"
            # A persistent delete failure supersedes the version exit.
            # A one-job release tolerates that same failure. Empty session
            # IDs never reach DELETE even if an endpoint was provided.
            for flags, status, session, expected in [
                ([], 204, None, 7), ([], 404, None, 1), (["--once"], 404, None, 7),
                ([], 403, "00000000-0000-0000-0000-000000000000", 7),
            ]:
                before = len(server.calls)
                server.force_session = session
                server.delete_status = status
                server.poll_failure = (403, {"source": issuer, "errorKind": "RunnerVersionTooOld"})
                run("run", *flags, version="true", expected=expected)
                assert server.calls[before:].count(("DELETE", "/broker/session")) == int(session is None)
            server.delete_status = 204
            server.force_session = None
            # A generic poll failure must retry the same session. Follow it
            # with an authentic version rejection so an early exit cannot pass.
            for source, kind, version, status, retry, expected in [
                (issuer, "RunnerVersionTooOld", "false", 403, False, 1),
                (issuer, "RunnerVersionTooOld", "$TRUE", 503, False, 7),
                ("gateway", "RunnerVersionTooOld", "true", 403, True, 7),
                (issuer, "runnerversiontooold", "1", 403, True, 7),
                ("gateway", "RunnerSessionInvalid", "1", 400, True, 7),
                (issuer, "RunnerNotFound", "true", 503, False, 1),
            ]:
                before = len(server.calls)
                server.poll_failure = (status, {"source": source, "errorKind": kind})
                server.poll_followup = (403, {"source": issuer, "errorKind": "RunnerVersionTooOld"}) if retry else None
                assert "Job " not in run("run", "--once", version=version, expected=expected)
                assert server.poll_failure is None and server.poll_followup is None
                assert server.calls[before:].count(("GET", "/broker/message")) == 1 + int(retry)
                assert server.calls[before:].count(("POST", "/broker/session")) == 1
                assert ("POST", "/run/acquirejob") not in server.calls[before:]
            files = configuration_files(runner, root, server.origin)
            run("remove")
            files[".runner"]["SkipSessionRecover"] = "True"
            # Existing OAuth files without the optional flag retain RS256.
            server.assertion_algorithm = "RS256"
            assert not (root / ".runner-rattle").exists()
            for name, content in files.items():
                (root / name).write_text(json.dumps(content))
                (root / name).chmod(0o600)
            server.cancel = False
            calls = len(server.calls)
            run("run", "--once", success=False)
            assert len(server.calls) == calls and not (root / ".runner-rattle").exists()
            (root / ".env").write_text(
                "CLEARED_BY_DOT_ENV=first\r\nLITERAL_DOT_ENV= value=a \r\nCLEARED_BY_DOT_ENV=\r\n"
            )
            run("migrate")
            (root / ".env").unlink()
            assert json.loads((root / ".runner-rattle/settings.json").read_text())["skip_session_recover"] is True
            # A one-job runner can be removed by the server before session
            # cleanup. The completed job must still exit successfully.
            server.delete_status = 403
            assert "Job succeeded." in run("run", "--once", inputs={
                "VERIFY_IMPORTED_ENV": "yes", "CLEARED_BY_DOT_ENV": "inherited", "LITERAL_DOT_ENV": "old",
            })
            server.delete_status = 204
            assert oauth_requests(server.calls[calls:]) == ["/oauth"]
            # An operator can delete a session to stop this runner. Recreating
            # the session here would allow it to accept another assignment.
            before = len(server.calls)
            server.poll_failure = (400, {"source": issuer, "errorKind": "RunnerSessionInvalid"})
            assert "Job " not in run("run", "--once", expected=1)
            assert server.poll_failure is None
            assert server.calls[before:].count(("POST", "/broker/session")) == 1
            assert ("POST", "/run/acquirejob") not in server.calls[before:]
            run("remove")
            for name, content in files.items():
                assert json.loads((root / name).read_text()) == content
            files[".runner"].pop("SkipSessionRecover")
            files[".runner"]["Ephemeral"] = True
            calls = len(server.calls)
            run("run", "--jitconfig", encoded_configuration({**files, "../jit-outside": "invalid"}), success=False)
            assert len(server.calls) == calls and not (root / ".runner-rattle").exists()
            for value in (2147483648, "18446744073709551615"):
                invalid = {**files, ".runner": {**files[".runner"], "PoolId": value}}
                run("run", "--jitconfig", encoded_configuration(invalid), success=False)
                assert len(server.calls) == calls and not (root / ".runner-rattle").exists()
            server.acknowledge_not_found = True
            calls = len(server.calls)
            run("run", "--once", "--jitconfig", encoded_configuration(files),
                jit_config="input-do-not-report", hosted="true", expected=0)
            rejected = server.calls[calls:]
            assert oauth_requests(rejected) == ["/oauth"]
            assert rejected.count(("DELETE", "/broker/session")) == 1
            assert ("POST", "/run/acquirejob") not in rejected
            assert not (root / ".runner-rattle").exists()
            check_migrated_files(server, files, run)
            data = files[".credentials"]["Data"]
            data["enableAuthMigrationByDefault"] = "true"
            data["requireFipsCryptography"] = "$TrUe"
            server.assertion_algorithm = "PS256"
            check_auth_fallback(server, files, run)
            server.acknowledge_not_found = False
            for phase in (*FAILURE_MESSAGES, "file"):
                server.preflight = phase
                assert "Job failed." in run("run", jit_config=encoded_configuration(files))
            assert (workspace(root) / "file-processing-continued").is_file()
            server.preflight = ""
            server.quoted_enums = True
            # The operator's JIT setting can enable the hosted registry
            # default. The lookalike service still receives no credential.
            files[".runner"]["IsHostedServer"] = "True"
            server.container_job = "hooks"
            assert "Job succeeded." in run("run", jit_config=encoded_configuration(files),
                                            hook=container_hook_fixture(root, registry_token=True))
            server.container_job = "registry"
            assert "Job succeeded." in run("run", jit_config=encoded_configuration(files))
            assert (workspace(root) / "fixture-anonymous-pull").is_file()
            assert not Path((workspace(root) / "fixture-pull-auth").read_text()).exists()
            del files[".runner"]["IsHostedServer"]
            server.container_job = False
            server.package_actions = True
            server.reject_progress = True
            server.fallback_download = True
            server.resolution_errors = [503]
            server.archive_errors = [429, 503]
            calls = len(server.calls)
            assert "Job succeeded." in run("run", jit_config=encoded_configuration(files))
            assert not server.resolution_errors and not server.archive_errors
            assert not server.sdk_replays
            assert server.checked_replays.count(("GET", "/broker/message")) == 1
            assert sum(path.endswith("/runnerresolve/actions") for _, path in server.checked_replays) == 1
            assert sum(path.endswith("/runnerresolve/actions") for _, path in server.calls[calls:]) == 2
            assert server.archive_retries == [None, "1", "1"]
            server.fallback_download = False
            assert not (root / ".runner-rattle").exists()
            assert oauth_requests(server.calls[calls:]) == ["/oauth-v2"]
            server.quoted_enums = False
            # Upstream checks for the key, even when the stored string reads "false".
            del data["enableAuthMigrationByDefault"]
            data["EnableAuthMigrationByDefault"] = "false"
            data["requireFipsCryptography"] = True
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
                "--labels", "fixture,FIXTURE,,linux,LINUX,Été,été, leading")
            settings = json.loads((root / ".runner-rattle/settings.json").read_text())
            assert settings["authorization_url"] == f"{server.origin}/oauth"
            assert settings["authorization_url_v2"] == f"{server.origin}/oauth-v2"
            assert settings["require_fips"] is True
            before = len(server.calls)
            assert "Installed a new version" in run("run", "--once")
            assert oauth_requests(server.calls[before:])[0] == "/oauth-v2"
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
