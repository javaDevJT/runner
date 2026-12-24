#!/usr/bin/env python3
"""Exercise legacy task-agent registration and an encrypted job against loopback."""

import base64
import io
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from runner_console import LiveConsoleFixture

from protocol_smoke import (
    CLIENT_ID, JOB_ID, PLAN_ID, RECOVERED_SESSION_ID, SESSION_ID, TIMELINE_ID, Fixture, ProtocolServer,
    check_session_identity, expected_os_description, expression, mapping, step, workspace,
)


def resource(identifier, name, route):
    return {"identifier": identifier, "serviceType": "distributedtask", "displayName": name,
            "relativePath": route, "minVersion": "1.0", "maxVersion": "6.0", "releasedVersion": "5.0",
            "resourceVersion": 2}


LOCATIONS = [
    resource("a8c47e17-4d56-4a56-92bb-de7ea7dc65be", "pools", "_apis/{area}/{resource}/{poolId}"),
    resource("e298ef32-5878-4cab-993c-043836571f42", "agents", "_apis/{area}/pools/{poolId}/{resource}/{agentId}"),
    resource("134e239e-2df3-4794-a6f6-24f1f19ec8dc", "sessions", "_apis/{area}/pools/{poolId}/{resource}/{sessionId}"),
    resource("c3a054f6-7a8a-49c0-944e-3a8e5d7adfd7", "messages", "_apis/{area}/pools/{poolId}/{resource}/{messageId}"),
    resource("fc825784-c92a-4299-9221-998a02d1b54f", "jobrequests", "_apis/{area}/pools/{poolId}/{resource}/{requestId}"),
    resource("8893bc5b-35b2-4be7-83cb-99e683551db4", "records",
             "_apis/{area}/{hubName}/{scopeIdentifier}/plans/{planId}/timelines/{timelineId}/{resource}"),
    resource("83597576-cc2c-453c-bea6-2882ae6a1653", "timelines",
             "_apis/{area}/{hubName}/{scopeIdentifier}/plans/{planId}/{resource}/{timelineId}"),
    resource("557624af-b29e-4c20-8ab0-0399d2204f3f", "events",
             "_apis/{area}/{hubName}/{scopeIdentifier}/plans/{planId}/{resource}"),
    resource("46f5667d-263a-4684-91b1-dff7fdcf64e2", "logs",
             "_apis/{area}/{hubName}/{scopeIdentifier}/plans/{planId}/{resource}/{logId}"),
    resource("25adab70-1379-4186-be8e-b643061ebe3a", "jobmessages", "_apis/{area}/{resource}/{messageId}"),
    resource("13b5d709-74aa-470b-a8e9-bf9f3ded3f18", "configurations",
             "_apis/{area}/agents/{agentId}/configurations/{configType}"),
    resource("27d7f831-88c1-4719-8ca1-6a061dad90eb", "actiondownloadinfo",
             "_apis/{area}/{hubName}/{scopeIdentifier}/plans/{planId}/{resource}"),
]

SCOPE_ID = "55555555-6666-7777-8888-999999999999"
TASK_ID = "11111111-aaaa-bbbb-cccc-222222222222"
HANG_TASK_ID = "44444444-aaaa-bbbb-cccc-555555555555"
JOB_REQUESTS_LOCATION_ID = "fc825784-c92a-4299-9221-998a02d1b54f"
TIMELINE_LOCATION_ID = "83597576-cc2c-453c-bea6-2882ae6a1653"
TIMELINE_RECORDS_LOCATION_ID = "8893bc5b-35b2-4be7-83cb-99e683551db4"
TIMELINE_FEED_LOCATION_ID = "858983e4-19bd-4c5e-864c-507b59b58b12"
LOGS_LOCATION_ID = "46f5667d-263a-4684-91b1-dff7fdcf64e2"
POOL = "/vss/_apis/distributedtask/pools/71"
PLAN = f"/vss/_apis/distributedtask/build/{SCOPE_ID}/plans/{PLAN_ID}"
LEGACY_FEED_PATH = (
    f"/vss/_apis/distributedtask/legacy-feed-route-marker/build/{SCOPE_ID}/plans/{PLAN_ID}"
    f"/timelines/{TIMELINE_ID}/records/{JOB_ID}/feed/legacy-feed-route-suffix"
)
VSS_MESSAGE_SENTINEL = "fixture-vss-message-must-not-be-exposed"


def distributed_task_type_name(name, version14=False):
    type_name = f"GitHub.DistributedTask.WebApi.{name}, GitHub.DistributedTask.WebApi"
    if version14:
        type_name += ", Version=14.0.0.0, Culture=neutral, PublicKeyToken=b03f5f7f11d50a3a"
    return type_name if version14 else f"GitHub.DistributedTask.WebApi.{name}, Sdk"


def encrypted_job(server):
    script = """
const crypto = require('node:crypto');
const fs = require('node:fs');
const key = crypto.randomBytes(32);
const iv = crypto.randomBytes(16);
const cipher = crypto.createCipheriv('aes-256-cbc', key, iv);
const body = Buffer.concat([cipher.update(fs.readFileSync(0)), cipher.final()]);
const encryptedKey = crypto.publicEncrypt({
  key: fs.readFileSync(process.argv[1]),
  padding: crypto.constants.RSA_PKCS1_OAEP_PADDING,
  oaepHash: 'sha256',
}, key);
console.log(JSON.stringify({body: body.toString('base64'), iv: iv.toString('base64'),
                            key: encryptedKey.toString('base64'), rawKey: key.toString('base64')}));
"""
    commands = ""
    if server.delivery == "direct":
        commands = ("printf '::set-output name=one::secret-value\\n::set-output name=two::other-value\\n"
                    "::save-state name=root::private-state\\n::add-mask::DeprecatedCommand\\n"
                    "::warning::late-mask value\\n::add-mask::late-mask\\n"
                    "::warning::second\\n::warning::third\\n::warning::fourth\\n'; ")
    commands += "printf '%s' \"$RUNNER_NAME\" >legacy-agent-name; "
    recovery = server.delivery == "forced-termination"
    renewal_loss = getattr(server, "renewal_loss_active", False)
    if renewal_loss:
        task_script = (commands +
                       "printf '%s %s\\n' \"$PPID\" \"$$\" >legacy-renewal-loss-worker-pid; "
                       "printf 'lease-loss-active\\n' >legacy-job-ran; "
                       "while :; do sleep 30; done")
    else:
        task_script = (commands + "printf 'old_runner=ok\\n' >> \"$GITHUB_OUTPUT\"; touch legacy-job-ran; " +
                       ("printf 'recovery safe marker\\n::add-mask::fixture-log-secret\\nmasked fixture-log-secret\\n'"
                        if recovery else
                        "printf '::add-mask::fixture-log-secret\\nlegacy output fixture-log-secret\\n'"))
    if getattr(server, "legacy_feed_case", False):
        # These files are created only by the receiving endpoint. An
        # implementation that waits until process exit cannot pass.
        task_script += "; " + wait_for_delivery("legacy-live-seen")
        if server.legacy_feed_case == "disconnected":
            task_script += ("; sleep 0.5; printf 'after disconnect fixture-log-secret\\nsecond line\\n'; "
                            + wait_for_delivery("legacy-rest-seen"))
    task = step("legacy", ("script", task_script))
    task["id"] = TASK_ID
    steps = [task]
    if recovery:
        hanging = step("recovery_hang", ("script",
            "printf 'hang safe marker\\n::add-mask::hang-log-secret\\nmasked hang-log-secret\\n'; "
            "printf 'partial trailing line'; printf '%s %s\\n' \"$PPID\" \"$$\" >legacy-recovery-worker-pid; "
            "while :; do sleep 30; done"))
        hanging["id"] = HANG_TASK_ID
        steps.append(hanging)
    job = {
        "jobId": JOB_ID, "requestId": 11,
        "plan": {"planId": PLAN_ID, "scopeIdentifier": SCOPE_ID, "planType": "build", "version": server.plan_version},
        "timeline": {"id": TIMELINE_ID}, "steps": steps, "jobDisplayName": "legacy loopback job",
        "contextData": {"github": {"t": 2, "d": [{"k": "repository", "v": "acme/demo"}]}},
        "resources": {"endpoints": [{"name": "SystemVssConnection", "url": f"{server.origin}/vss/",
                                     "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": server.job_token}}}]},
    }
    if server.delivery == "direct":
        job["jobOutputs"] = mapping(("OutputCase", expression("steps.legacy.outputs.old_runner")))
    if server.delivery in {"run-service", "migration", "inline-run", "get-run", "broker-inline-run"}:
        job["messageType"] = "rUnNeRjObReQuEsT"
    elif server.delivery != "direct":
        job["messageType"] = "PipelineAgentJobRequest"
    if server.delivery == "legacy-reference":
        # This variable alone must never route a legacy token to Launch.
        job["variables"] = {"system.github.launch_endpoint": {"value": server.origin + "/forbidden"}}
        job["steps"].append({
            "type": 4, "id": "22222222-aaaa-bbbb-cccc-333333333333", "contextName": "legacy_action",
            "condition": "success()", "reference": {"type": 1, "repositoryType": "github",
                                                     "name": "acme/legacy-action", "ref": "v1", "path": ""},
        })
        job["steps"].append({
            "type": 4, "id": "33333333-aaaa-bbbb-cccc-444444444444", "contextName": "nested",
            "condition": "success()", "reference": {"type": 1, "repositoryType": "github",
                                                     "name": "acme/legacy-action", "ref": "v1", "path": "nested"},
        })
    if getattr(server, "legacy_feed_case", False):
        endpoint = job["resources"]["endpoints"][0]
        assert endpoint["authorization"]["parameters"]["AccessToken"] == server.job_token
        if server.legacy_stream_url:
            endpoint["data"] = {"FeedStreamUrl": server.legacy_stream_url}
        assert ("FeedStreamUrl" in endpoint.get("data", {})) == bool(server.legacy_stream_url)
        assert "system.github.results_endpoint" not in job.get("variables", {})
    server.job = job
    server.reference = {"runner_request_id": "legacy-ref", "billing_owner_id": "legacy-fixture-owner",
                        "should_acknowledge": True}
    if server.delivery in {"run-service", "migration", "acquire-legacy"}:
        server.reference["run_service_url"] = f"{server.origin}/run/"
    if server.delivery == "broker-reference":
        server.reference["run_service_url"] = ""
    if server.delivery in {"migration", "broker-reference", "broker-inline-run"}:
        payload = {"brokerBaseUrl": f"{server.origin}/broker/"}
    elif server.delivery not in {"direct", "inline-run", "forced-termination"}:
        payload = server.reference
    else:
        payload = job
    public = server.root / "legacy-fixture.pub"
    subprocess.run(["openssl", "pkey", "-in", server.root / ".runner-rattle/key.pem", "-pubout", "-out", public],
                   check=True, capture_output=True)
    data = subprocess.check_output([server.node, "-e", script, public], input=json.dumps(payload).encode())
    return json.loads(data)


def encrypted_body(server, payload):
    script = """
const crypto = require('node:crypto');
const fs = require('node:fs');
const key = Buffer.from(process.argv[1], 'base64');
const iv = crypto.randomBytes(16);
const cipher = crypto.createCipheriv('aes-256-cbc', key, iv);
const body = Buffer.concat([cipher.update(fs.readFileSync(0)), cipher.final()]);
console.log(JSON.stringify({body: body.toString('base64'), iv: iv.toString('base64')}));
"""
    data = subprocess.check_output([server.node, "-e", script, server.message["rawKey"]],
                                   input=json.dumps(payload).encode())
    return json.loads(data)


def legacy_action_archive():
    output = io.BytesIO()
    sources = {
        "action.yml": "name: Legacy downloaded action\nruns:\n  using: node24\n  main: action.js\n  post: post.js\n",
        "post.js": "require('node:fs').writeFileSync('legacy-post-ran', 'yes')\n",
        "nested/action.yml": ("name: Nested\nruns:\n  using: composite\n  steps:\n"
                              "    - id: inner\n      shell: bash\n      run: 'touch legacy-inner-ran'\n"),
        "action.js": "require('node:fs').writeFileSync('legacy-downloaded-action-ran', 'yes')\n",
    }
    with tarfile.open(fileobj=output, mode="w:gz") as archive:
        directory = tarfile.TarInfo("legacy-action")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o755
        archive.addfile(directory)
        for name, source in sources.items():
            data = source.encode()
            member = tarfile.TarInfo(f"legacy-action/{name}")
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return output.getvalue()


def check_step_telemetry(body, delivery):
    rows = body["actionsStepsTelemetry"]
    setup, script, *actions, finish = rows
    assert [(row["action"], row["type"], row["stage"]) for row in (setup, script, finish)] == [
        ("setup_job", "runner", "Pre"), ("sh", "run", "Main"), ("complete_job", "runner", "Post")
    ]
    assert script["stepId"] == TASK_ID and script["stepContextName"] == "legacy"
    assert "stepContextName" not in setup and "stepContextName" not in finish
    for row in rows:
        assert "containerHookData" not in row and isinstance(row["errorMessages"], list)
        if row.get("isEmbedded"):
            assert not {"result", "startTime", "finishTime", "executionTimeInSeconds"} & row.keys()
        else:
            assert "isEmbedded" not in row and row["result"] == "succeeded"
            assert row["startTime"].endswith("Z") and row["finishTime"] >= row["startTime"]
            assert isinstance(row["executionTimeInSeconds"], int) and row["executionTimeInSeconds"] >= 0
    if delivery == "direct":
        assert script["errorMessages"] == ["*** value", "second", "third"]
        assert "late-mask" not in json.dumps(rows)
    if delivery == "legacy-reference":
        main, child, composite, post = actions
        assert main["type"] == post["type"] == "node24"
        assert main["stage"] == "Main" and post["stage"] == "Post"
        assert main["action"] == post["action"] == "acme/legacy-action" and main["ref"] == post["ref"] == "v1"
        assert main["hasPreStep"] is False and main["hasPostStep"] is True
        assert "hasPostStep" not in post and "stepContextName" not in post and main["stepId"] != post["stepId"]
        assert child["isEmbedded"] and child["type"] == "run" and child["errorMessages"] == []
        assert child["stepId"] == composite["stepId"] and child["stepContextName"] == "nested.inner"
        assert composite["type"] == "composite" and composite["action"] == "acme/legacy-action/nested"
        assert composite["stepCount"] == 1 and composite["hasRunsStep"] and not composite["hasUsesStep"]
    else:
        assert not actions


class LegacyFixture(Fixture):
    def route(self):
        server = self.server
        url = urlsplit(self.path)
        path, method = url.path, self.command
        if path in {"/oauth", "/oauth-v2"}:
            return super().route()
        query = parse_qs(url.query)
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = raw if self.headers.get("Content-Type") == "application/octet-stream" else json.loads(raw or b"{}")
        auth = self.headers.get("Authorization")
        job_auth = f"Bearer {server.job_token}"
        if method != "PATCH" or path != f"{POOL}/jobrequests/11" or "finishTime" in body:
            assert "X-VSS-OrchestrationId" not in self.headers
        server.calls.append((method, path))
        if path.endswith(("/registration-token", "/remove-token")):
            assert method == "POST" and auth == "Basic " + base64.b64encode(b"github:fixture-pat").decode()
            self.response(200, {"token": "legacy-token"})
        elif path == "/api/v3/actions/runner-registration":
            assert method == "POST" and auth == "RemoteAuth legacy-token"
            assert body["url"] == f"{server.origin}/acme/demo" and body["runner_event"] in {"register", "remove"}
            self.response(200, {"use_v2_flow": False, "url": f"{server.origin}/vss", "token_schema": "OAuthAccessToken",
                                "token": "legacy-tenant-token"})
        elif path == "/vss/_apis/connectionData":
            assert auth in {"Bearer legacy-tenant-token", "Bearer fixture-access-token", job_auth}
            assert query == {"connectOptions": ["1"], "lastChangeId": ["-1"], "lastChangeId64": ["-1"]}
            if getattr(server, "renewal_probe", False):
                server.renewal_trace.append({"kind": "connectionData", "at": time.monotonic(),
                                             "auth": auth, "host": self.headers.get("Host")})
            locations = LOCATIONS
            if server.delivery == "forced-termination":
                locations = [item for item in LOCATIONS if item["identifier"] != TIMELINE_RECORDS_LOCATION_ID]
                server.recovery_connection_ids.append({item["identifier"] for item in locations})
            elif getattr(server, "renewal_probe", False) and server.renewal_attempts:
                locations = [item for item in LOCATIONS if item["identifier"] != JOB_REQUESTS_LOCATION_ID]
            if auth == job_auth:
                locations = [*locations, resource(
                    TIMELINE_FEED_LOCATION_ID, "feed",
                    "_apis/{area}/legacy-feed-route-marker/{hubName}/{scopeIdentifier}/plans/{planId}"
                    "/timelines/{timelineId}/records/{recordId}/{resource}/legacy-feed-route-suffix")]
            self.response(200, {"locationServiceData": {"serviceDefinitions": locations}})
        elif method == "OPTIONS" and path == "/vss/_apis/":
            if server.delivery == "forced-termination":
                assert auth == job_auth
                server.recovery_options += 1
                records = next(item for item in LOCATIONS if item["identifier"] == TIMELINE_RECORDS_LOCATION_ID)
                server.recovery_option_ids.update([records["identifier"]])
                self.response(200, {"value": [records]})
            else:
                assert getattr(server, "renewal_probe", False)
                assert auth == "Bearer fixture-access-token"
                server.renewal_trace.append({"kind": "options", "at": time.monotonic(),
                                             "auth": auth, "host": self.headers.get("Host")})
                job_requests = next(item for item in LOCATIONS
                                    if item["identifier"] == JOB_REQUESTS_LOCATION_ID)
                self.response(200, {"value": [job_requests]})
        elif method == "GET" and path == "/vss/_apis/distributedtask/pools":
            assert auth == "Bearer legacy-tenant-token" and query["poolType"] == ["Automation"]
            pools = [{"id": 70, "name": "Default", "isHosted": True, "isInternal": True},
                     {"id": 71, "name": "DEFAULT", "isHosted": False, "isInternal": False}]
            self.response(200, {"count": len(pools), "value": pools})
        elif method == "GET" and path == "/vss/_apis/distributedtask/pools/0/agents":
            assert auth == "Bearer legacy-tenant-token" and query["agentName"] == ["legacy-fixture"]
            server.legacy_name_lookups.append((self.path, auth))
            agents = server.legacy_existing_agents
            self.response(200, {"count": len(agents), "value": agents})
        elif (method, path) in {("POST", f"{POOL}/agents"), ("PUT", f"{POOL}/agents/45")}:
            assert auth == "Bearer legacy-tenant-token"
            public = body["authorization"]["publicKey"]
            assert public["exponent"] == "AQAB"
            server.public_modulus = base64.b64decode(public["modulus"])
            assert body["name"].casefold() == "legacy-fixture" and body["maxParallelism"] == 1
            if method == "PUT":
                assert body["id"] == 45 and body["name"] == "LEGACY-FIXTURE"
            else:
                assert "id" not in body and body["name"] == "legacy-fixture"
            assert body["osDescription"] == expected_os_description()
            server.legacy_registration_mutations.append((method, path, body))
            assert body["labels"] == [
                {"id": 0, "name": "X64", "type": "user"},
                {"id": 0, "name": "🌱" * 128, "type": "user"},
            ]
            response_name = server.legacy_response_name or body["name"]
            self.response(200, {"id": 45, "name": response_name, "disableUpdate": True,
                                "authorization": {"clientId": CLIENT_ID, "authorizationUrl": f"{server.origin}/oauth"},
                                "properties": {"EnableAuthMigrationByDefault": True, "RequireFipsCryptography": False,
                                               "AuthorizationUrlV2": f"{server.origin}/oauth-v2"}})
        elif method == "POST" and path == "/vss/_apis/distributedtask/agents/45/configurations/runner":
            assert auth == "Bearer fixture-access-token"
            assert query == {}
            assert self.headers["Accept"] == "application/json;api-version=6.0-preview.1"
            assert self.headers["Content-Type"] == "application/json; charset=utf-8; api-version=6.0-preview.1"
            assert isinstance(body, str)
            sent_config = json.loads(base64.b64decode(body, validate=True))
            assert sent_config["agentId"] == 45 and sent_config["agentName"] == "legacy-fixture"
            assert sent_config["serverUrl"] == f"{server.origin}/vss"
            assert not any(key.lower() in {"privatekey", "environment", "token", "authorization"}
                           for key in sent_config)
            assert "fixture-access-token" not in json.dumps(sent_config)
            server.refresh_requests += 1
            mode = server.refresh_modes.pop(0)
            refreshed = {
                "agentId": 45, "agentName": "legacy-fixture", "disableUpdate": True,
                "ephemeral": False, "gitHubUrl": f"{server.origin}/acme/demo",
                "serverUrl": f"{server.origin}/vss", "workFolder": "_work",
            }
            encoded = base64.b64encode(json.dumps(refreshed).encode()).decode()
            if mode == "no-content":
                self.response(204)
            elif mode == "missing":
                self.response(200, {"count": 0})
            elif mode == "bare":
                # The same payload is valid only inside the response wrapper.
                self.response(200, encoded)
            else:
                assert mode == "success"
                self.response(200, {"count": len(encoded), "value": encoded})
        elif method == "POST" and path == "/vss/_apis/distributedtask/agents/45/configurations/credentials":
            assert auth == "Bearer fixture-access-token"
            assert query == {}
            assert self.headers["Accept"] == "application/json;api-version=6.0-preview.1"
            assert self.headers["Content-Type"] == "application/json; charset=utf-8; api-version=6.0-preview.1"
            assert isinstance(body, str)
            sent_credentials = json.loads(base64.b64decode(body, validate=True))
            assert sent_credentials["scheme"] == "OAuth"
            assert sent_credentials["data"]["clientId"] == CLIENT_ID
            assert sent_credentials["data"]["authorizationUrl"] == f"{server.origin}/oauth"
            assert sent_credentials["data"]["requireFipsCryptography"] == "False"
            assert not any(key.lower() in {"privatekey", "environment", "token", "authorization"}
                           for key in sent_credentials)
            assert "fixture-access-token" not in json.dumps(sent_credentials)
            server.refresh_requests += 1
            mode = server.refresh_modes.pop(0)
            if mode == "null":
                self.response(200, {"count": 0, "value": None})
            elif mode == "redirect":
                self.send_response(302)
                self.send_header("Location", f"{server.origin}/redirect-target")
                self.send_header("Content-Length", "0")
                self.end_headers()
            else:
                refreshed = {"scheme": "OAuth", "data": {
                    "clientId": CLIENT_ID, "authorizationUrl": f"{server.origin}/oauth",
                    "authorizationUrlV2": f"{server.origin}/oauth-v2",
                }}
                encoded = base64.b64encode(json.dumps(refreshed).encode()).decode()
                self.response(200, {"Count": len(encoded), "Value": encoded})
        elif path in {"/refresh-redirect", "/redirect-target"}:
            server.redirect_hits += 1
            raise AssertionError("runner refresh followed an untrusted redirect")
        elif method == "DELETE" and path == f"{POOL}/agents/45":
            assert auth == "Bearer legacy-tenant-token"
            self.response(204)
        else:
            self.job_route(path, method, query, body, auth, job_auth)

    def completion_fault(self, body):
        server = self.server
        if not server.completion_replies:
            return False
        now = time.monotonic()
        if server.completion_attempts:
            started, first = server.completion_attempts[-1]
            assert now - started >= 4.9, "legacy completion skipped its 5-second retry delay"
            # The dispatcher refreshes finishTime on every attempt.
            assert first == {k: v for k, v in body.items() if k != "finishTime"}
        server.completion_attempts.append((now, {k: v for k, v in body.items() if k != "finishTime"}))
        failure = server.completion_replies.pop(0)
        if not failure:
            return False
        self.response(400, {**failure, "message": VSS_MESSAGE_SENTINEL})
        return True

    def job_route(self, path, method, query, body, auth, job_auth):
        server = self.server
        if method == "POST" and path == f"{POOL}/sessions":
            assert auth == "Bearer fixture-access-token" and body["agent"]["id"] == 45
            check_session_identity(body)
            server.session_names.append(body["agent"]["name"])
            server.message = encrypted_job(server)
            server.session = RECOVERED_SESSION_ID if server.expired else SESSION_ID
            self.response(200, {"sessionId": server.session, "useFipsEncryption": True,
                                "encryptionKey": {"encrypted": True, "value": server.message["key"]}})
        elif method == "DELETE" and path == f"{POOL}/sessions/{server.session}":
            assert auth == "Bearer fixture-access-token"
            self.response(204)
        elif method == "GET" and path == f"{POOL}/messages":
            assert auth == "Bearer fixture-access-token" and query["sessionId"] == [server.session]
            if query["status"] == ["Busy"]:
                if server.delivery == "forced-termination" and getattr(server, "recovery_cancel_ready", False) \
                    and not getattr(server, "recovery_cancel_sent", False):
                    encrypted = encrypted_body(server, {"jobId": JOB_ID, "timeout": "00:00:01"})
                    server.recovery_cancel_sent = True
                    self.response(200, {"messageId": 22, "messageType": "JobCancellation",
                                        "body": encrypted["body"], "iv": encrypted["iv"]})
                else:
                    self.response(200)
            elif getattr(server, "auth_challenges", None):
                status, bearer = server.auth_challenges.pop(0)
                # A typed denial must still be seen without a client
                # challenge, even with a realm header or a bare HTTP 401.
                payload = json.dumps({
                    "typeKey": "AccessDeniedException",
                    "typeName": distributed_task_type_name("AccessDeniedException"),
                    "errorCode": 1,
                    "message": VSS_MESSAGE_SENTINEL,
                }).encode()
                self.send_response(status)
                self.send_header("x-tfs-fedauthrealm", "fixture")
                self.send_header("WWW-Authenticate", "Basic")
                if bearer:
                    self.send_header("www-authenticate", "Basic, bEaReR")
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            elif not server.retried:
                server.retried = True
                self.response(403, {"typeKey": "OtherException", "errorCode": 1})
            elif not server.expired:
                server.expired = True
                self.response(404, {
                    "typeKey": "TaskAgentSessionExpiredException",
                    "typeName": distributed_task_type_name("TaskAgentSessionExpiredException", version14=True),
                    "message": VSS_MESSAGE_SENTINEL,
                    "errorCode": 907,
                })
            elif getattr(server, "poll_failure", None):
                failure = server.poll_failure
                server.poll_failure = None
                self.response(403, failure)
            elif server.hosted_shutdown:
                server.hosted_shutdown = False
                encrypted = encrypted_body(server, {"reason": "fixture-untrusted-sentinel"})
                self.response(200, {"messageId": 20, "messageType": "RUNNERSHUTDOWN",
                                    "body": encrypted["body"], "iv": encrypted["iv"]})
            elif server.refresh_messages:
                refresh_type, response_mode = server.refresh_messages.pop(0)
                refresh_body = {
                    "runnerQualifiedId": "acme/demo/Default/45",
                    "configType": refresh_type,
                    "serviceType": "pipelines",
                    "configRefreshURL": f"{server.origin}/refresh-redirect",
                }
                encrypted = encrypted_body(server, refresh_body)
                message_id = 18 if refresh_type == "runner" else 19
                server.refresh_modes.append(response_mode)
                self.response(200, {"messageId": message_id, "messageType": "RunnerRefreshConfig",
                                    "body": encrypted["body"], "iv": encrypted["iv"]})
            else:
                kind = {"direct": "PipelineAgentJobRequest", "forced-termination": "PipelineAgentJobRequest",
                        "inline-run": "pIpElInEaGeNtJoBrEqUeSt",
                        "migration": "BrokerMigration", "broker-inline-run": "BrokerMigration",
                        "broker-reference": "BrokerMigration"}.get(server.delivery, "RunnerJobRequest")
                self.response(200, {"messageId": 17, "messageType": kind,
                                    "body": server.message["body"], "iv": server.message["iv"]})
        elif method == "DELETE" and path == f"{POOL}/messages/17":
            assert auth == "Bearer fixture-access-token" and query["sessionId"] == [server.session]
            # The outer C# listener catches the failed deletion after dispatch.
            self.response(403 if server.delivery == "direct" else 204)
        elif method == "DELETE" and path in {f"{POOL}/messages/18", f"{POOL}/messages/19"}:
            assert auth == "Bearer fixture-access-token" and query["sessionId"] == [server.session]
            self.response(204)
        elif method == "DELETE" and path == f"{POOL}/messages/22":
            assert auth == "Bearer fixture-access-token" and query["sessionId"] == [server.session]
            server.recovery_cancel_acked += 1
            self.response(204)
        elif method == "PATCH" and path == f"{POOL}/jobrequests/11":
            assert auth == "Bearer fixture-access-token" and body["requestId"] == 11
            assert query == {"lockToken": ["00000000-0000-0000-0000-000000000000"]}
            assert body["data"] == {}
            if "finishTime" in body:
                assert set(body) == {"requestId", "finishTime", "result", "data"}
                assert server.plan_version < 8
                if getattr(server, "renewal_loss_active", False):
                    server.renewal_loss_finish_results.append(body["result"])
                else:
                    assert body["result"] == "succeeded"
                if self.completion_fault(body):
                    return
                server.finished += 1
            else:
                assert set(body) == {"requestId", "data"}
                assert self.headers.get("X-VSS-OrchestrationId") == server.expected_orchestration
                server.renewed.append(server.expected_orchestration)
                if getattr(server, "renewal_loss_active", False):
                    attempt = {"at": time.monotonic(), "body": body.copy(),
                               "orchestration": self.headers.get("X-VSS-OrchestrationId"), "auth": auth}
                    server.renewal_loss_attempts.append(attempt)
                    index = len(server.renewal_loss_attempts)
                    if index == 1:
                        self.response(200, {"requestId": 11,
                                            "lockedUntil": "2099-01-01T00:00:00.1234567Z"})
                        return
                    if index == 2 or (index == 3 and server.renewal_loss_mode == "typed-expired"):
                        pid_file = workspace(server.root) / "legacy-renewal-loss-worker-pid"
                        marker = workspace(server.root) / "legacy-job-ran"
                        assert marker.read_text() == "lease-loss-active\n", \
                            "periodic renewal arrived without the test job active"
                        worker_pid, shell_pid = (int(value) for value in pid_file.read_text().split())
                        proc_identity(worker_pid)
                        proc_identity(shell_pid)
                        server.renewal_loss_active_checks.append({"at": attempt["at"],
                                                                  "worker": worker_pid, "shell": shell_pid})
                        if server.renewal_loss_mode == "null-locked-until":
                            # A successful JSON response with a null lease time
                            # must not fall through to successful request finish.
                            self.response(200, {"requestId": 11, "lockedUntil": None})
                        elif index == 2:
                            # A response reader failure occurs before assignment. The
                            # previous grant must cover the next retry and its worker.
                            malformed = b'{"lockedUntil":"\xff"}'
                            self.send_response(200)
                            self.send_header("Content-Type", "application/json")
                            self.send_header("Content-Length", str(len(malformed)))
                            self.end_headers()
                            self.wfile.write(malformed)
                        elif server.renewal_loss_mode == "typed-expired":
                            self.response(400, {"typeName": distributed_task_type_name(
                                "TaskAgentJobTokenExpiredException", version14=True)})
                        else:
                            raise AssertionError(f"unexpected renewal-loss mode {server.renewal_loss_mode!r}")
                        return
                    raise AssertionError(f"unexpected periodic renewal-loss attempt {index}")
                if getattr(server, "renewal_probe", False):
                    attempt = {"at": time.monotonic(), "body": body.copy(),
                               "orchestration": self.headers.get("X-VSS-OrchestrationId"), "auth": auth}
                    server.renewal_attempts.append(attempt)
                    server.renewal_trace.append({"kind": "renewal", "at": attempt["at"],
                                                 "auth": auth, "host": self.headers.get("Host")})
                    index = len(server.renewal_attempts)
                    if server.renewal_mode == "retry" and index == 1:
                        self.response(400, {"typeKey": "FutureRenewalFailureWithoutTypeName"})
                        return
                    if server.renewal_mode == "retry" and index == 2:
                        # This decodes as a request but cannot grant the lease
                        # because LockedUntil is absent. Its rename is ignored.
                        self.response(200, {"requestId": 11,
                                            "ReservedAgent": {"Name": "ungranted-renamed-agent"}})
                        return
                    if server.renewal_mode == "retry" and index == 3:
                        settings = json.loads((server.root / ".runner-rattle/settings.json").read_text())
                        assert settings["name"] == server.renewal_original_name, \
                            "a response without LockedUntil changed the runner name"
                        assert not (workspace(server.root) / "legacy-job-ran").exists(), \
                            "worker launched before a renewal with LockedUntil granted the lease"
                        assert len(server.events) == server.renewal_events_before
                        assert server.finished == server.renewal_finished_before
                        reply = {"requestId": 11, "lockedUntil": "2099-01-01T00:00:00.1234567Z",
                                 "ReservedAgent": {"Name": server.renewal_original_name}}
                        self.response(200, reply)
                        return
                    if server.renewal_mode == "terminal" and index == 1:
                        self.response(400, {"typeName": distributed_task_type_name(
                            "TaskAgentJobTokenExpiredException", version14=True)})
                        return
                    raise AssertionError(f"unexpected {server.renewal_mode} renewal attempt {index}")
                if getattr(server, "recover_after_renewal", False):
                    # Force session recovery on the next free poll, then stop.
                    server.expired = False
                    server.hosted_shutdown = True
                    server.recover_after_renewal = False
            reply = {"requestId": 11}
            if "finishTime" in body:
                reply["reservedAgent"] = {"name": "ignored-on-completion"}
            else:
                reply["lockedUntil"] = "2099-01-01T00:00:00.1234567Z"
                if hasattr(server, "reserved_name"):
                    reply["ReservedAgent"] = {"Name": server.reserved_name}
            self.response(200, reply)
        elif method == "PATCH" and path == f"{PLAN}/timelines/{TIMELINE_ID}/records":
            assert auth == job_auth and body["count"] == len(body["value"])
            if server.delivery == "forced-termination":
                server.recovery_patches.append(body)
            elif getattr(server, "renewal_loss_active", False):
                server.renewal_loss_timeline_patches.append(body)
            else:
                assert all(record["state"] == "completed" and record["result"] in {"succeeded", "skipped"}
                           for record in body["value"])
            server.timelines.append(body)
            self.response(200, {"value": []})
        elif method == "POST" and path == LEGACY_FEED_PATH:
            assert auth == job_auth
            assert query == {}
            assert self.headers["Accept"] == "application/json;api-version=5.1-preview.1"
            assert self.headers["Content-Type"] == "application/json; charset=utf-8; api-version=5.1-preview.1"
            assert "fixture-log-secret" not in json.dumps(body) and "hang-log-secret" not in json.dumps(body)
            if getattr(server, "legacy_feed_case", False):
                assert auth == "Bearer fixture-job-token"
                check_feed_frame(body)
                server.legacy_feed_observations.append(("feed", body.copy()))
                if any("legacy output ***" in line for line in body["value"]):
                    (workspace(server.root) / "legacy-live-seen").touch()
                if any("after disconnect ***" in line for line in body["value"]):
                    assert body["value"][-2:] == ["after disconnect ***", "second line"]
                    (workspace(server.root) / "legacy-rest-seen").touch()
            self.response(200, {})
        elif method == "GET" and path == f"{PLAN}/timelines/{TIMELINE_ID}":
            assert server.delivery == "forced-termination" and auth == job_auth
            assert query == {"includeRecords": ["True"]} and "changeId" not in query
            server.recovery_timeline_reads += 1
            self.response(200, {"id": TIMELINE_ID, "records": [
                {"id": TASK_ID, "log": {"id": 21}},
                {"id": HANG_TASK_ID},
            ]})
        elif method == "POST" and path == f"{PLAN}/logs":
            assert auth == job_auth
            if server.delivery == "forced-termination":
                assert body["path"] == f"logs\\{HANG_TASK_ID}"
                server.recovery_log_creates += 1
                self.response(200, {"id": 22})
            else:
                assert body["path"] == f"logs\\{TASK_ID}"
                self.response(200, {"id": 21})
        elif method == "POST" and path == f"{PLAN}/logs/21":
            assert auth == job_auth and isinstance(body, bytes)
            if server.delivery == "forced-termination":
                assert b"recovery safe marker" in body and b"masked ***" in body
                assert b"fixture-log-secret" not in body
                server.recovery_appends.add(21)
            elif getattr(server, "renewal_loss_active", False):
                server.renewal_loss_log_uploads.append(body)
            else:
                assert b"legacy output ***" in body and b"fixture-log-secret" not in body
            server.log_uploads += 1
            self.response(200, {"id": 21})
        elif method == "POST" and path == f"{PLAN}/logs/22":
            assert server.delivery == "forced-termination" and auth == job_auth and isinstance(body, bytes)
            assert b"hang safe marker" in body and b"masked ***" in body
            assert b"partial trailing line" not in body and b"hang-log-secret" not in body
            server.recovery_appends.add(22)
            server.log_uploads += 1
            self.response(200, {"id": 22})
        elif method == "POST" and path == f"{PLAN}/events":
            if getattr(server, "legacy_feed_case", False):
                assert any(kind in {"feed", "socket"} and any("legacy output ***" in line for line in payload["value"])
                           for kind, payload in server.legacy_feed_observations), \
                    "JobCompleted arrived before the masked legacy console feed"
                server.legacy_feed_observations.append(("completion", body.copy()))
            if server.delivery == "forced-termination":
                server.recovery_completion_events.append(body)
                self.response(204)
                return
            if getattr(server, "renewal_loss_active", False):
                server.renewal_loss_plan_events.append(body)
                self.response(204)
                return
            assert auth == job_auth and server.plan_version >= 8
            assert body["name"] == "JobCompleted" and body["jobId"] == JOB_ID
            assert body["result"] == "succeeded" and body["requestId"] == 11
            check_step_telemetry(body, server.delivery)
            if server.delivery != "direct":
                assert body["outputs"] == {}
            if server.delivery == "direct":
                assert body["outputs"] == {"OutputCase": {"value": "ok"}}
                assert body["jobTelemetry"] == [
                    {"type": "actionCommand", "message": "***: set-output"},
                    {"type": "actionCommand", "message": "***: save-state"},
                ]
            elif server.delivery == "legacy-reference":
                assert body["jobTelemetry"] == [
                    {"message": 'resolve_download_actions_telemetry:{"operation":"resolve_actions","result":"succeeded"}'},
                    {"message": 'resolve_download_actions_telemetry:{"operation":"download_action","result":"succeeded"}'},
                    {"message": 'resolve_download_actions_telemetry:{"operation":"download_action","result":"succeeded"}'},
                ]
            else:
                assert body["jobTelemetry"] == []
            assert "telemetry" not in body
            if self.completion_fault(body):
                return
            server.events.append(body)
            self.response(204)
        elif method == "GET" and path == "/vss/_apis/distributedtask/jobmessages/legacy-ref":
            assert auth == "Bearer fixture-access-token" and server.delivery in {"legacy-reference", "broker-reference", "get-run"}
            assert not query
            self.response(200, server.job)
        elif method == "POST" and path == f"{PLAN}/actiondownloadinfo":
            assert auth == job_auth and query["jobId"] == [JOB_ID]
            assert body == {"actions": [{"nameWithOwner": "acme/legacy-action", "ref": "v1", "path": ""}]}
            self.response(200, {"actions": {"acme/legacy-action@v1": {"TarballUrl": f"{server.origin}/legacy/archive",
                "NameWithOwner": "acme/legacy-action", "Ref": "v1", "ResolvedSha": "a" * 40,
                "Authentication": {"Token": "legacy-action-archive-token"}}}})
        elif method == "GET" and path == "/legacy/archive":
            expected = base64.b64encode(b"x-access-token:legacy-action-archive-token").decode()
            assert auth == f"Basic {expected}"
            self.response(200, legacy_action_archive())
        elif method == "GET" and path == "/broker/message":
            assert auth == "Bearer fixture-access-token" and query["sessionId"] == [server.session]
            if server.delivery == "broker-inline-run":
                self.response(200, {"messageType": "PIPELINEAGENTJOBREQUEST", "body": json.dumps(server.job)})
            else:
                assert server.delivery in {"migration", "broker-reference"}
                self.response(200, {"messageType": "RunnerJobRequest", "body": json.dumps(server.reference)})
        elif method == "POST" and path == "/broker/acknowledge":
            assert auth == "Bearer fixture-access-token" and server.delivery in {"migration", "broker-reference"}
            assert body == {"runnerRequestId": "legacy-ref"}
            self.response(204)
        elif method == "POST" and path == "/run/acquirejob":
            assert auth == "Bearer fixture-access-token" and server.delivery in {"run-service", "migration", "acquire-legacy"}
            assert body == {"jobMessageId": "legacy-ref", "runnerOS": "Linux", "billingOwnerId": "legacy-fixture-owner"}
            self.response(200, server.job)
        elif method == "POST" and path == "/vss/renewjob":
            assert auth == job_auth and body == {"planId": PLAN_ID, "jobId": JOB_ID}
            self.response(200, {})
        elif method == "POST" and path == "/vss/completejob":
            assert auth == job_auth and body["conclusion"] == "succeeded"
            # The reference's billing owner is for acquisition only.
            assert "billingOwnerId" not in body
            assert not {"telemetry", "jobTelemetry", "actionsStepsTelemetry"} & body.keys()
            setup, task, complete = body["stepResults"]
            assert setup["action_name"] == "setup_job" and complete["action_name"] == "complete_job"
            assert task["external_id"] == TASK_ID and task["conclusion"] == "succeeded"
            self.response(204)
        else:
            raise AssertionError(f"Unexpected legacy request {method} {path}")

    do_PATCH = Fixture.dispatch
    do_OPTIONS = Fixture.dispatch


def check_legacy_registration(server, run):
    args = ("configure", "--unattended", "--url", f"{server.origin}/acme/demo", "--name", "legacy-fixture",
            "--pat", "fixture-pat", "--disableupdate", "--no-default-labels", "--labels", "X64,x64," + "🌱" * 128)
    settings_path = server.root / ".runner-rattle/settings.json"
    existing = {"id": 45, "name": "LEGACY-FIXTURE"}
    for rows, extra in (([existing], ()), ([{"id": 44, "name": "other"}, existing], ("--replace",))):
        server.legacy_existing_agents = rows
        run(*args, *extra, expected=1)
        assert not server.legacy_registration_mutations and not settings_path.parent.exists()

    server.legacy_existing_agents = [existing, {"id": 46, "name": "legacy-fixture"}]
    server.legacy_response_name = "LeGaCy-FiXtUrE"
    run(*args, "--replace")
    assert json.loads(settings_path.read_text())["name"] == "legacy-fixture"
    assert [entry[:2] for entry in server.legacy_registration_mutations] == [("PUT", f"{POOL}/agents/45")]
    shutil.rmtree(settings_path.parent)

    server.legacy_existing_agents = []
    server.legacy_response_name = None
    run(*args)
    assert len(server.legacy_name_lookups) == 4
    assert all(auth == "Bearer legacy-tenant-token" for _, auth in server.legacy_name_lookups)
    assert server.legacy_registration_mutations[-1][:2] == ("POST", f"{POOL}/agents")
    settings = json.loads(settings_path.read_text())
    assert settings.pop("skip_session_recover") is False
    # Existing installations without this field retain recovery.
    settings_path.write_text(json.dumps(settings))
    return settings_path


def wait_for_delivery(marker):
    return (f'i=0; while [ ! -f {marker} ]; do i=$((i + 1)); '
            'if [ "$i" -gt 300 ]; then exit 43; fi; sleep 0.05; done')


class LegacySocket(LiveConsoleFixture):
    """Use the same authenticated frame reader as the packaged Results jobs."""

    def record_message(self, payload):
        frame = super().record_message(payload)
        check_feed_frame(frame)
        self.server.observations.append(("socket", frame))
        if any("legacy output ***" in line for line in frame["value"]):
            if self.server.disconnect:
                # End the authenticated socket before allowing the next batch.
                self.connection.sendall(bytes([0x88, 2, 0x03, 0xE8]))
            self.server.release.touch()
        return frame


def check_feed_frame(body):
    assert set(body) == {"count", "value", "stepId", "startLine"}
    assert type(body["count"]) is int and body["count"] == len(body["value"]) > 0
    assert isinstance(body["value"], list) and all(isinstance(line, str) for line in body["value"])
    assert body["stepId"] == TASK_ID
    assert type(body["startLine"]) is int and body["startLine"] >= 1
    for value in ("fixture-log-secret", "fixture-job-token", "late-mask"):
        assert value not in json.dumps(body)


def verify_legacy_console_feed(server, run):
    for mode in ("absent", "accepted", "rejected", "disconnected"):
        with ThreadingHTTPServer(("127.0.0.1", 0), LegacySocket) as live:
            live.reject_feed = mode == "rejected"
            live.release = workspace(server.root) / "legacy-live-seen"
            live.disconnect = mode == "disconnected"
            live.access_token = lambda: server.job_token
            live.errors = []
            live.calls = []
            live.feed_timeout = 20
            live.feed_connected = threading.Event()
            live.feed_messages = []
            live.job_completed = threading.Event()
            live.observations = []
            thread = threading.Thread(target=live.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
            thread.start()
            try:
                verify_delivery(server, run, live, mode)
            finally:
                live.job_completed.set()
                live.shutdown()
                thread.join(3)
                assert not thread.is_alive()
            if live.errors:
                raise live.errors[0]


def verify_delivery(server, run, live, mode):
    missing = object()
    names = ("delivery", "plan_version", "job_token", "expected_orchestration", "retried", "expired",
             "legacy_feed_case", "legacy_feed_observations", "legacy_stream_url")
    previous = {name: getattr(server, name, missing) for name in names}
    before_events = len(server.events)
    before_calls = len(server.calls)
    try:
        server.delivery = "direct"
        server.plan_version = 8
        server.job_token = "fixture-job-token"
        server.expected_orchestration = None
        server.retried = True
        server.expired = True
        server.legacy_feed_case = mode
        assert not live.release.exists() and not (workspace(server.root) / "legacy-rest-seen").exists()
        server.legacy_feed_observations = live.observations
        server.legacy_stream_url = "" if mode == "absent" else f"http://127.0.0.1:{live.server_port}/console-feed"

        output = run("run", "--once")
        assert "Job succeeded." in output
        assert len(server.events) == before_events + 1
        calls = server.calls[before_calls:]
        used_rest = ("POST", LEGACY_FEED_PATH) in calls
        assert used_rest == (mode != "accepted"), mode
        assert live.feed_connected.is_set() == (mode in {"accepted", "disconnected"}), mode
        expected = {"absent": 0, "accepted": 1, "rejected": 1, "disconnected": 2}
        assert live.calls == [("GET", "/console-feed")] * expected[mode], (mode, live.calls)
        assert live.release.exists()
        if mode == "disconnected":
            assert (workspace(server.root) / "legacy-rest-seen").exists()
        channel = "socket" if mode in {"accepted", "disconnected"} else "feed"
        observations = server.legacy_feed_observations
        marker_feed = next(index for index, (kind, payload) in enumerate(observations)
                           if kind == channel and any("legacy output ***" in line for line in payload["value"]))
        completion = next(index for index, (kind, _) in enumerate(observations) if kind == "completion")
        assert marker_feed < completion, "masked legacy console feed was not posted before completion"
        marker_frames = [kind for kind, payload in observations if kind != "completion"
                         and any("legacy output ***" in line for line in payload["value"])]
        assert marker_frames == [channel], "console delivery duplicated a successful batch"
        assert (workspace(server.root) / "legacy-job-ran").is_file()
    finally:
        for marker in ("legacy-job-ran", "legacy-live-seen", "legacy-rest-seen"):
            (workspace(server.root) / marker).unlink(missing_ok=True)
        for name, value in previous.items():
            if value is missing:
                if hasattr(server, name):
                    delattr(server, name)
            else:
                setattr(server, name, value)


def proc_identity(pid):
    raw = Path(f"/proc/{pid}/stat").read_text()
    fields = raw[raw.rfind(")") + 2:].split()
    return {"parent": int(fields[1]), "session": int(fields[3]), "start": int(fields[19])}


def proc_running(pid, start):
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
        fields = raw[raw.rfind(")") + 2:].split()
        return fields[0] != "Z" and int(fields[19]) == start
    except (OSError, ValueError, IndexError):
        return False


def proc_cmdline(pid):
    return [part.decode(errors="replace") for part in Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0") if part]


def recovery_checkpoint(listener_pid):
    directory = Path(f"/proc/{listener_pid}/fd")
    try:
        entries = list(directory.iterdir())
    except FileNotFoundError:
        return None
    matches = []
    for entry in entries:
        try:
            if os.readlink(entry).endswith("/report.json.recover (deleted)"):
                matches.append(entry)
        except FileNotFoundError:
            continue
    if not matches:
        return None
    assert len(matches) == 1, f"expected one test-owned recovery checkpoint, found {matches!r}"
    path = matches[0]
    metadata = os.stat(path)
    assert metadata.st_nlink == 0 and metadata.st_size <= 32 * 1024 * 1024
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        data = os.read(descriptor, 32 * 1024 * 1024 + 1)
    finally:
        os.close(descriptor)
    assert len(data) <= 32 * 1024 * 1024
    return data


def verify_completion_retries(server, run):
    server.delivery = "direct"
    server.retried = server.expired = True
    server.expected_orchestration = None
    retired = {"typeName": distributed_task_type_name("TaskAgentJobTokenExpiredException", True)}
    denied = {"typeName": distributed_task_type_name("TaskOrchestrationPlanSecurityException", True)}
    # A type key alone is not an SDK exception. An actual missing job is
    # terminal only on FinishAgentRequest, even under the same HTTP status.
    for version, replies, expected in [
        (7, [{"typeKey": "TaskAgentJobTokenExpiredException"}, retired], 100),
        (8, [retired, None], 100),
        (8, [denied], 102),
    ]:
        server.plan_version = version
        server.completion_replies = replies.copy()
        server.completion_attempts = []
        before = len(server.calls)
        uploads = server.log_uploads
        result = run("run", hosted="true", expected=expected)
        assert ("Job failed." if expected == 102 else "Job succeeded.") in result
        assert not server.completion_replies and len(server.completion_attempts) == len(replies)
        calls = server.calls[before:]
        assert calls.count(("PATCH", f"{POOL}/jobrequests/11")) == 1 + (len(replies) if version == 7 else 0)
        assert calls.count(("POST", f"{PLAN}/events")) == (len(replies) if version == 8 else 0)
        assert server.log_uploads == uploads + 1
        assert calls.count(("PATCH", f"{PLAN}/timelines/{TIMELINE_ID}/records")) == 1
        (workspace(server.root) / "legacy-job-ran").unlink()


def verify_renewal_retries(server, run):
    original = {
        "delivery": server.delivery,
        "plan_version": getattr(server, "plan_version", 7),
        "job_token": server.job_token,
        "expected_orchestration": server.expected_orchestration,
        "retried": server.retried,
        "expired": server.expired,
        "hosted_shutdown": server.hosted_shutdown,
        "renewed": list(server.renewed),
        "reserved_name": getattr(server, "reserved_name", None),
        "had_reserved_name": hasattr(server, "reserved_name"),
    }
    settings_path = server.root / ".runner-rattle/settings.json"
    original_name = json.loads(settings_path.read_text())["name"]
    claims = {"orchid": "alternate-claim", "OrCh_Id": "renewal-claim", "orch_id": "ignored"}
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    server.delivery = "direct"
    server.plan_version = 7
    server.job_token = f"e30.{payload}.fixture"
    server.expected_orchestration = "renewal-claim"
    server.retried = server.expired = True
    server.hosted_shutdown = False
    server.reserved_name = original_name
    server.renewal_original_name = original_name
    server.renewal_probe = True
    server.renewal_mode = "retry"
    server.renewal_attempts = []
    server.renewal_trace = []
    server.renewal_events_before = len(server.events)
    server.renewal_finished_before = server.finished
    marker = workspace(server.root) / "legacy-job-ran"
    marker.unlink(missing_ok=True)
    before_calls = len(server.calls)
    before_timelines = len(server.timelines)
    before_uploads = server.log_uploads
    try:
        output = run("run", "--once")
        assert "Job succeeded." in output
        attempts = list(server.renewal_attempts)
        assert len(attempts) == 3, f"expected generic failure, missing LockedUntil, then grant: {attempts!r}"
        assert all(attempt["body"] == {"requestId": 11, "data": {}} for attempt in attempts)
        assert all(attempt["orchestration"] == "renewal-claim" for attempt in attempts)
        assert all(attempt["auth"] == "Bearer fixture-access-token" for attempt in attempts)
        option_events = [event for event in server.renewal_trace if event["kind"] == "options"]
        assert all(event["auth"] == "Bearer fixture-access-token"
                   and event["host"] == urlsplit(server.origin).netloc for event in option_events), \
            f"split advertisement OPTIONS used a different tenant or credential: {option_events!r}"
        for previous, current in zip(attempts, attempts[1:]):
            delay = current["at"] - previous["at"]
            assert 0.75 <= delay <= 15, f"renewal retry delay outside loose 1–10s bounds: {delay:.3f}s"
            refreshes = [event for event in server.renewal_trace
                         if event["kind"] == "connectionData" and previous["at"] < event["at"] < current["at"]]
            assert refreshes, f"renewal retry skipped connection refresh: {server.renewal_trace!r}"
            assert all(event["auth"] == "Bearer fixture-access-token"
                       and event["host"] == urlsplit(server.origin).netloc for event in refreshes), \
                f"renewal connection refresh left the listener tenant or credentials: {refreshes!r}"
            options = [event for event in server.renewal_trace
                       if event["kind"] == "options" and previous["at"] < event["at"] < current["at"]]
            assert all(event["auth"] == "Bearer fixture-access-token"
                       and event["host"] == urlsplit(server.origin).netloc for event in options), \
                f"renewal OPTIONS used a different tenant or credential: {options!r}"
        assert marker.is_file(), "worker action did not start after the valid lease grant"
        assert json.loads(settings_path.read_text())["name"] == original_name, \
            "the response without LockedUntil changed the runner name"
        calls = server.calls[before_calls:]
        assert calls.count(("PATCH", f"{POOL}/jobrequests/11")) == 4
        assert server.finished == server.renewal_finished_before + 1
        assert len(server.timelines) == before_timelines + 1
        assert server.log_uploads == before_uploads + 1

        marker.unlink()
        server.renewal_mode = "terminal"
        server.renewal_attempts = []
        server.renewal_trace = []
        server.renewal_events_before = len(server.events)
        server.renewal_finished_before = server.finished
        before_calls = len(server.calls)
        before_timelines = len(server.timelines)
        before_uploads = server.log_uploads
        output = run("run", "--once", hosted="true", expected=105)
        assert "Job " not in output
        assert len(server.renewal_attempts) == 1, \
            f"typed expired-token error retried before a first grant: {server.renewal_attempts!r}"
        terminal_attempt = server.renewal_attempts[0]
        assert terminal_attempt["orchestration"] == "renewal-claim"
        assert terminal_attempt["body"] == {"requestId": 11, "data": {}}
        assert not [event for event in server.renewal_trace
                    if event["kind"] in {"connectionData", "options"} and event["at"] > terminal_attempt["at"]], \
            f"typed expired-token error refreshed the connection: {server.renewal_trace!r}"
        calls = server.calls[before_calls:]
        assert calls.count(("PATCH", f"{POOL}/jobrequests/11")) == 1
        assert not any(method == "POST" and path == f"{PLAN}/events" for method, path in calls)
        assert not any(method == "PATCH" and path == f"{PLAN}/timelines/{TIMELINE_ID}/records"
                       for method, path in calls)
        assert server.finished == server.renewal_finished_before
        assert len(server.events) == server.renewal_events_before
        assert len(server.timelines) == before_timelines and server.log_uploads == before_uploads
        assert not marker.exists(), "worker action started after a terminal pre-grant renewal error"
    finally:
        server.renewal_probe = False
        server.renewal_mode = None
        for name in ("renewal_original_name", "renewal_events_before", "renewal_finished_before"):
            if hasattr(server, name):
                delattr(server, name)
        server.delivery = original["delivery"]
        server.plan_version = original["plan_version"]
        server.job_token = original["job_token"]
        server.expected_orchestration = original["expected_orchestration"]
        server.retried = original["retried"]
        server.expired = original["expired"]
        server.hosted_shutdown = original["hosted_shutdown"]
        server.renewed = original["renewed"]
        if original["had_reserved_name"]:
            server.reserved_name = original["reserved_name"]
        elif hasattr(server, "reserved_name"):
            del server.reserved_name


def verify_midjob_renewal_loss(server, runner, environment):
    settings_path = server.root / ".runner-rattle/settings.json"
    original_name = json.loads(settings_path.read_text())["name"]
    claims = {"orchid": "alternate-claim", "OrCh_Id": "renewal-loss-claim", "orch_id": "ignored"}
    payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    server.delivery = "direct"
    server.plan_version = 7
    server.job_token = f"e30.{payload}.fixture"
    server.expected_orchestration = "renewal-loss-claim"
    server.retried = server.expired = True
    server.hosted_shutdown = False
    server.reserved_name = original_name
    server.renewal_loss_active = True
    marker = workspace(server.root) / "legacy-job-ran"
    pid_file = workspace(server.root) / "legacy-renewal-loss-worker-pid"

    try:
        for mode in ("typed-expired", "null-locked-until"):
            server.renewal_loss_mode = mode
            server.renewal_loss_attempts = []
            server.renewal_loss_active_checks = []
            server.renewal_loss_finish_results = []
            server.renewal_loss_plan_events = []
            server.renewal_loss_timeline_patches = []
            server.renewal_loss_log_uploads = []
            marker.unlink(missing_ok=True)
            pid_file.unlink(missing_ok=True)
            before_calls = len(server.calls)
            before_finished = server.finished
            before_events = len(server.events)
            before_timelines = len(server.timelines)
            before_uploads = server.log_uploads
            run_environment = {**environment,
                               "ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED": "true",
                               "ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE": ""}
            process = subprocess.Popen([runner, "run", "--once"], cwd=server.root, env=run_environment,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
            listener_identity = proc_identity(process.pid)
            assert listener_identity["session"] == process.pid
            worker_pid = shell_pid = worker_start = shell_start = worker_session = None
            try:
                start_deadline = time.monotonic() + 25
                while (not pid_file.is_file() or not marker.is_file()) and process.poll() is None \
                        and time.monotonic() < start_deadline:
                    time.sleep(0.05)
                assert pid_file.is_file(), (f"{mode} job did not publish its active process ids; "
                                            f"returncode={process.poll()}, calls={server.calls[before_calls:]!r}, "
                                            f"errors={server.errors!r}")
                assert marker.read_text() == "lease-loss-active\n"
                worker_pid, shell_pid = (int(value) for value in pid_file.read_text().split())
                worker = proc_identity(worker_pid)
                shell = proc_identity(shell_pid)
                assert shell["parent"] == worker_pid, "recorded shell is not a child of the job worker"
                assert worker["parent"] == process.pid, "job worker did not start under this listener"
                assert worker["session"] in {process.pid, worker_pid}
                assert proc_identity(process.pid)["session"] == process.pid
                worker_args = proc_cmdline(worker_pid)
                expected_worker = runner.with_name("Runner.Worker") if runner.name == "Runner.Listener" else runner
                assert worker_args and Path(worker_args[0]).resolve() == expected_worker \
                    and worker_args[1:2] == ["worker"], f"unexpected active job child: {worker_args!r}"
                worker_start = worker["start"]
                shell_start = shell["start"]
                worker_session = worker["session"]

                try:
                    process.wait(timeout=140)
                except subprocess.TimeoutExpired as error:
                    raise AssertionError(f"{mode} listener did not stop after periodic lease loss; "
                                         f"attempts={server.renewal_loss_attempts!r}") from error
                stdout, stderr = process.communicate(timeout=5)
                if server.errors:
                    raise server.errors[0]
                assert VSS_MESSAGE_SENTINEL.encode() not in (stdout or b"") + (stderr or b"")
                assert process.returncode == 105, (mode, process.returncode,
                                                   (stdout or b"")[-4000:], (stderr or b"")[-4000:])
                attempts = list(server.renewal_loss_attempts)
                expected_renewals = 3 if mode == "typed-expired" else 2
                assert len(attempts) == expected_renewals, f"unexpected {mode} attempts: {attempts!r}"
                assert all(attempt["body"] == {"requestId": 11, "data": {}} for attempt in attempts)
                assert all(attempt["orchestration"] == "renewal-loss-claim" for attempt in attempts)
                assert all(attempt["auth"] == "Bearer fixture-access-token" for attempt in attempts)
                interval = attempts[1]["at"] - attempts[0]["at"]
                assert 55 <= interval <= 90, \
                    f"post-grant renewal did not use the real periodic 60-second wait: {interval:.2f}s"
                if mode == "typed-expired":
                    retry_interval = attempts[2]["at"] - attempts[1]["at"]
                    assert 4.9 <= retry_interval <= 35, f"post-grant retry delay {retry_interval:.2f}s"
                assert len(server.renewal_loss_active_checks) == expected_renewals - 1
                for active, attempt in zip(server.renewal_loss_active_checks, attempts[1:], strict=True):
                    assert (active["worker"], active["shell"]) == (worker_pid, shell_pid)
                    assert active["at"] == attempt["at"]
                assert len(server.renewal_loss_plan_events) == 0, \
                    f"unexpected plan completion event after {mode}: {server.renewal_loss_plan_events!r}"
                assert len(server.events) == before_events
                assert len(server.timelines) >= before_timelines
                assert server.log_uploads >= before_uploads
                calls = server.calls[before_calls:]
                assert calls.count(("PATCH", f"{POOL}/jobrequests/11")) == expected_renewals + len(server.renewal_loss_finish_results)
                if mode == "null-locked-until":
                    # A successful response with no lease time faults the renewal task
                    # while it computes retry budget; do not submit a finish PATCH.
                    assert server.renewal_loss_finish_results == [], \
                        f"missing LockedUntil falsely finished the old request: {server.renewal_loss_finish_results!r}"
                    assert server.finished == before_finished
                else:
                    # A typed expiration exits RenewJobRequestAsync normally, so the
                    # old queue request is finished as abandoned after child shutdown.
                    assert server.renewal_loss_finish_results == ["abandoned"], \
                        (f"typed lease expiry did not finish the old request as abandoned: "
                         f"{server.renewal_loss_finish_results!r}")
                    assert server.finished == before_finished + 1

                stop_deadline = time.monotonic() + 5
                while (proc_running(worker_pid, worker_start) or proc_running(shell_pid, shell_start)) \
                        and time.monotonic() < stop_deadline:
                    time.sleep(0.05)
                alive = [pid for pid, start in ((worker_pid, worker_start), (shell_pid, shell_start))
                         if proc_running(pid, start)]
                assert not alive, f"job processes remained after {mode} lease loss: {alive!r}"
            finally:
                if process.poll() is None:
                    try:
                        if proc_running(process.pid, listener_identity["start"]):
                            os.killpg(process.pid, signal.SIGKILL)
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass
                if worker_pid and worker_start is not None and proc_running(worker_pid, worker_start):
                    try:
                        if worker_session == worker_pid:
                            os.killpg(worker_pid, signal.SIGKILL)
                        else:
                            os.kill(worker_pid, signal.SIGKILL)
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                if shell_pid and shell_start is not None and proc_running(shell_pid, shell_start):
                    try:
                        os.kill(shell_pid, signal.SIGKILL)
                    except (FileNotFoundError, ProcessLookupError):
                        pass
                for stream in (process.stdout, process.stderr):
                    if stream is not None:
                        stream.close()
                marker.unlink(missing_ok=True)
                pid_file.unlink(missing_ok=True)
    finally:
        server.renewal_loss_active = False
        server.renewal_loss_mode = None


def verify_recovery_watchdog(server, runner, environment):
    server.delivery = "forced-termination"
    server.plan_version = 8
    server.retried = True
    server.expired = True
    server.expected_orchestration = None
    server.recovery_cancel_ready = False
    server.recovery_cancel_sent = False
    server.recovery_cancel_acked = 0
    server.recovery_timeline_reads = 0
    server.recovery_options = 0
    server.recovery_connection_ids = []
    server.recovery_option_ids = set()
    server.recovery_log_creates = 0
    server.recovery_patches = []
    server.recovery_completion_events = []
    server.recovery_appends = set()
    before_calls = len(server.calls)
    before_events = len(server.events)
    before_renewals = len(server.renewed)
    before_finished = server.finished
    before_uploads = server.log_uploads
    pid_file = workspace(server.root) / "legacy-recovery-worker-pid"
    pid_file.unlink(missing_ok=True)

    run_environment = {**environment, "ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED": "",
                       "ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE": ""}
    process = subprocess.Popen([runner, "run", "--once"], cwd=server.root, env=run_environment,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    listener_identity = proc_identity(process.pid)
    assert listener_identity["session"] == process.pid
    output = bytearray()
    output_lock = threading.Lock()

    def collect(stream):
        for line in stream:
            with output_lock:
                output.extend(line)

    readers = [threading.Thread(target=collect, args=(stream,), daemon=True)
               for stream in (process.stdout, process.stderr)]
    for reader in readers:
        reader.start()

    worker_pid = None
    worker_start = None
    worker_session = None
    paused = False
    try:
        deadline = time.monotonic() + 15
        while not pid_file.exists() and process.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert pid_file.is_file(), ("hanging recovery step did not publish its worker identity; "
                                    f"listener returncode={process.poll()}, output={bytes(output[-4000:])!r}, "
                                    f"calls={server.calls[before_calls:]!r}, errors={server.errors!r}")
        worker_pid, shell_pid = (int(value) for value in pid_file.read_text().split())
        assert 1 < worker_pid and 1 < shell_pid
        worker = proc_identity(worker_pid)
        shell = proc_identity(shell_pid)
        assert shell["parent"] == worker_pid, "recorded worker is not the hanging step's direct parent"
        assert worker["parent"] == process.pid, "worker is not this test's listener child"
        assert worker["session"] in {process.pid, worker_pid}
        assert proc_identity(process.pid)["session"] == process.pid
        worker_args = proc_cmdline(worker_pid)
        assert worker_args, "worker exited before it could be verified"
        expected_worker = runner.with_name("Runner.Worker") if runner.name == "Runner.Listener" else runner
        assert Path(worker_args[0]).resolve() == expected_worker and worker_args[1:2] == ["worker"]
        assert Path(f"/proc/{worker_pid}/exe").resolve() == expected_worker
        listener_args = proc_cmdline(process.pid)
        assert Path(listener_args[0]).resolve() == runner and listener_args[1:] == ["run", "--once"], \
            f"worker did not descend from the exact fixture run request: {listener_args!r}"
        worker_start = worker["start"]
        worker_session = worker["session"]

        required_checkpoint = (HANG_TASK_ID.lower().encode() + b" hang safe marker\n",
                              HANG_TASK_ID.lower().encode() + b" masked ***\n")
        checkpoint = None
        checkpoint_deadline = time.monotonic() + 10
        while process.poll() is None and time.monotonic() < checkpoint_deadline:
            checkpoint = recovery_checkpoint(process.pid)
            if checkpoint is not None and all(marker in checkpoint for marker in required_checkpoint):
                break
            time.sleep(0.1)
        assert checkpoint is not None and all(marker in checkpoint for marker in required_checkpoint), \
            ("test-owned worker checkpoint did not contain the second step's masked output before cancellation; "
             f"checkpoint_bytes={len(checkpoint) if checkpoint is not None else None}, "
             f"listener_output={bytes(output[-4000:])!r}")
        assert HANG_TASK_ID.lower().encode() + b" partial trailing line" not in checkpoint

        assert proc_identity(worker_pid)["start"] == worker_start and proc_identity(worker_pid)["session"] == worker_session
        os.kill(worker_pid, signal.SIGSTOP)
        paused = True
        server.recovery_cancel_ready = True
        process.wait(timeout=90)
        for reader in readers:
            reader.join(timeout=2)

        captured = bytes(output)
        assert b"fixture-log-secret" not in captured and b"hang-log-secret" not in captured
        assert process.returncode == 0, f"unexpected watchdog listener exit {process.returncode}"
        assert server.recovery_cancel_sent and server.recovery_cancel_acked == 1
        if server.errors:
            raise server.errors[0]
        assert server.recovery_timeline_reads == 1
        assert server.recovery_options >= 1
        assert server.recovery_option_ids == {TIMELINE_RECORDS_LOCATION_ID}
        assert server.recovery_connection_ids
        assert all(TIMELINE_LOCATION_ID in ids and LOGS_LOCATION_ID in ids
                   and TIMELINE_RECORDS_LOCATION_ID not in ids for ids in server.recovery_connection_ids)
        assert server.recovery_log_creates == 1
        assert server.log_uploads == before_uploads + 2
        assert server.recovery_appends == {21, 22}
        assert len(server.recovery_patches) == 1, (
            f"expected one recovery-only TimelineRecords PATCH; got "
            f"{[[record.get('id', record.get('Id')) for record in patch['value']] for patch in server.recovery_patches]!r}; "
            f"normal completion events={server.recovery_completion_events!r}")
        records = server.recovery_patches[0]["value"]
        assert len(records) == 1 and records[0].get("id", records[0].get("Id")) == HANG_TASK_ID, \
            f"unexpected records in recovery PATCH: {records!r}"
        log = records[0].get("log", records[0].get("Log"))
        assert log and log.get("id", log.get("Id")) == 22
        assert not server.recovery_completion_events, \
            f"normal completion event followed watchdog recovery: {server.recovery_completion_events!r}"
        assert server.finished == before_finished and len(server.events) == before_events
        calls = server.calls[before_calls:]
        assert not any(method == "POST" and path == f"{PLAN}/events" for method, path in calls)
        # Lease renewals and FinishAgentRequest both PATCH this URL. The legacy
        # listener needs its first renewal before it can even start the worker.
        renewals = len(server.renewed) - before_renewals
        assert renewals >= 1 and calls.count(("PATCH", f"{POOL}/jobrequests/11")) == renewals
    finally:
        server.recovery_cancel_ready = True
        if paused and worker_pid and worker_start is not None:
            try:
                if proc_identity(worker_pid)["start"] == worker_start:
                    os.kill(worker_pid, signal.SIGCONT)
            except (FileNotFoundError, ProcessLookupError):
                pass
        if process.poll() is None:
            try:
                process.wait(timeout=55)
            except subprocess.TimeoutExpired:
                try:
                    if proc_identity(process.pid)["start"] == listener_identity["start"]:
                        os.killpg(process.pid, signal.SIGKILL)
                except (FileNotFoundError, ProcessLookupError):
                    pass
                process.wait(timeout=5)
        if worker_pid and worker_start is not None and worker_session == worker_pid:
            try:
                if proc_identity(worker_pid)["start"] == worker_start:
                    os.killpg(worker_pid, signal.SIGKILL)
            except (FileNotFoundError, ProcessLookupError):
                pass
        for stream in (process.stdout, process.stderr):
            if stream is not None:
                stream.close()


def main():
    runner = Path(sys.argv[1]).resolve(strict=True)
    registration_only = sys.argv[2:] == ["--registration-only"]
    feed_only = sys.argv[2:] == ["--feed-only"]
    renewal_only = sys.argv[2:] == ["--renewal-only"]
    renewal_loss_only = sys.argv[2:] == ["--renewal-loss-only"]
    recovery_only = sys.argv[2:] == ["--recovery-only"]
    with tempfile.TemporaryDirectory() as temporary, ProtocolServer(temporary, LegacyFixture) as server:
        server.assertion_algorithm = "RS256"
        bundled_node = runner.parent.parent / "externals/node24/bin/node"
        server.node = bundled_node if bundled_node.is_file() else "node"
        server.events = []
        server.timelines = []
        server.completion_replies = []
        server.finished = 0
        server.renewed = []
        server.session_names = []
        server.job_token = "fixture-job-token"
        server.expected_orchestration = None
        server.log_uploads = 0
        server.delivery = "direct"
        server.legacy_existing_agents = []
        server.legacy_response_name = None
        server.legacy_name_lookups = []
        server.legacy_registration_mutations = []
        server.hosted_shutdown = False
        server.refresh_messages = []
        server.refresh_modes = []
        server.refresh_requests = 0
        server.redirect_hits = 0
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        environment = os.environ.copy()
        environment.pop("ACTIONS_RUNNER_INPUT_TOKEN", None)

        def run(*arguments, hosted="", version="", expected=0, refresh_errors=None):
            env = {**environment, "ACTIONS_RUNNER_RETURN_JOB_RESULT_FOR_HOSTED": hosted,
                   "ACTIONS_RUNNER_RETURN_VERSION_DEPRECATED_EXIT_CODE": version}
            result = subprocess.run([runner, *arguments], cwd=server.root, env=env,
                                    capture_output=True, text=True, timeout=55)
            if server.errors:
                raise server.errors[0]
            assert result.returncode == expected, (result.returncode, result.stdout, result.stderr)
            assert VSS_MESSAGE_SENTINEL not in result.stdout + result.stderr
            if refresh_errors is not None:
                assert result.stderr.count("runner: rejected configuration refresh:") == refresh_errors
            return result.stdout

        try:
            settings_path = check_legacy_registration(server, run)
            if registration_only:
                print("Rattle legacy registration smoke tests passed.")
                return
            if feed_only:
                verify_legacy_console_feed(server, run)
                print("Rattle authenticated legacy console and REST fallback smoke tests passed.")
                return
            if renewal_only:
                verify_renewal_retries(server, run)
                print("Rattle legacy lease renewal retry smoke tests passed.")
                return
            if renewal_loss_only:
                verify_midjob_renewal_loss(server, runner, environment)
                print("Rattle legacy mid-job lease loss smoke tests passed.")
                return
            if sys.argv[2:] == ["--completion-only"]:
                verify_completion_retries(server, run)
                print("Rattle legacy completion retry smoke tests passed.")
                return
            if recovery_only:
                verify_recovery_watchdog(server, runner, environment)
                print("Rattle legacy forced-termination log recovery smoke test passed.")
                return
            for version, primary, expected in [(7, "preferred", "preferred"), (8, "", "alternate")]:
                server.plan_version = version
                server.reserved_name = "Legacy-fixture" if version == 7 else "legacy-fixture"
                claims = {"orchid": "alternate", "OrCh_Id": primary, "orch_id": "ignored"}
                payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
                server.job_token = f"e30.{payload}.fixture"
                server.expected_orchestration = expected
                output = run("run", "--once")
                assert "Job succeeded." in output
                assert VSS_MESSAGE_SENTINEL not in output
                (workspace(server.root) / "legacy-job-ran").unlink()
                assert json.loads(settings_path.read_text())["name"] == server.reserved_name
                assert (workspace(server.root) / "legacy-agent-name").read_text() == server.reserved_name
            del server.reserved_name
            assert server.renewed == ["preferred", "alternate"]
            server.job_token = "fixture-job-token"
            server.expected_orchestration = None
            assert server.finished == 1
            assert len(server.events) == 1
            assert len(server.timelines) >= 2
            assert server.log_uploads == 2
            assert any(record.get("log") == {"id": 21} for timeline in server.timelines
                       for record in timeline["value"] if record.get("id") == TASK_ID)
            assert len(server.assertions) == 2
            assert server.calls.count(("POST", f"{POOL}/sessions")) == 3
            assert server.calls.count(("DELETE", f"{POOL}/sessions/{RECOVERED_SESSION_ID}")) == 2
            for delivery in ["legacy-reference", "run-service", "broker-reference", "migration"]:
                server.delivery = delivery
                assert "Job succeeded." in run("run", "--once")
                (workspace(server.root) / "legacy-job-ran").unlink()
            sessions_before_refresh = server.calls.count(("POST", f"{POOL}/sessions"))
            server.refresh_messages = [
                ("runner", "no-content"), ("runner", "missing"), ("credentials", "null"),
                ("runner", "bare"), ("runner", "success"), ("credentials", "success"), ("credentials", "redirect"),
            ]
            assert "Job succeeded." in run("run", "--once", refresh_errors=2)
            (workspace(server.root) / "legacy-job-ran").unlink()
            assert server.calls.count(("POST", f"{POOL}/sessions")) == sessions_before_refresh + 2
            assert json.loads(settings_path.read_text())["skip_session_recover"] is False
            assert server.refresh_requests == 7 and not server.refresh_modes and server.redirect_hits == 0
            assert server.calls.count(("DELETE", f"{POOL}/messages/18")) == 4
            assert server.calls.count(("DELETE", f"{POOL}/messages/19")) == 3
            assert not any(path in {"/refresh-redirect", "/redirect-target"} for _, path in server.calls)
            assert len(server.events) == 3
            assert server.calls.count(("POST", "/oauth-v2")) == 4
            assert server.calls.count(("GET", "/vss/_apis/distributedtask/jobmessages/legacy-ref")) == 2
            assert server.calls.count(("POST", "/vss/completejob")) == 3
            assert server.calls.count(("POST", "/broker/acknowledge")) == 3
            for marker in ("legacy-downloaded-action-ran", "legacy-inner-ran", "legacy-post-ran"):
                assert (workspace(server.root) / marker).is_file()
            # Envelope delivery and the job's lease/completion type are independent.
            for delivery in ["acquire-legacy", "inline-run", "get-run", "broker-inline-run"]:
                server.delivery = delivery
                before = len(server.calls)
                assert "Job succeeded." in run("run", hosted="True", expected=100)
                (workspace(server.root) / "legacy-job-ran").unlink()
                calls = server.calls[before:]
                legacy = delivery == "acquire-legacy"
                assert calls.count(("POST", "/run/acquirejob")) == int(legacy)
                assert calls.count(("GET", "/vss/_apis/distributedtask/jobmessages/legacy-ref")) == int(delivery == "get-run")
                assert ("POST", "/broker/acknowledge") not in calls
                assert calls.count(("PATCH", f"{POOL}/jobrequests/11")) == int(legacy)
                assert calls.count(("POST", f"{PLAN}/events")) == int(legacy)
                assert calls.count(("POST", f"{PLAN}/logs/21")) == int(legacy)
                assert calls.count(("POST", "/vss/renewjob")) == int(not legacy)
                assert calls.count(("POST", "/vss/completejob")) == int(not legacy)
            verify_completion_retries(server, run)
            # The original listener keeps the rename in memory even when
            # SaveSettings fails. The new worker still reads the on-disk name.
            server.delivery = "direct"
            previous = settings_path.read_bytes()
            pending = settings_path.with_name("settings.new")
            pending.write_bytes(b"existing temporary file")
            server.reserved_name = "renamed-in-memory"
            server.recover_after_renewal = True
            count = len(server.session_names)
            assert "Job succeeded." in run("run")
            assert server.session_names[count:] == ["legacy-fixture", "renamed-in-memory"]
            assert not server.hosted_shutdown and not server.recover_after_renewal
            assert pending.read_bytes() == b"existing temporary file"
            assert settings_path.read_bytes() == previous
            assert (workspace(server.root) / "legacy-agent-name").read_text() == "legacy-fixture"
            (workspace(server.root) / "legacy-job-ran").unlink()
            pending.unlink()
            del server.reserved_name
            before = len(server.calls)
            server.poll_failure = {"typeName": distributed_task_type_name("TaskAgentAccessTokenExpiredException")}
            assert "Job " not in run("run", "--once", expected=1)
            assert server.poll_failure is None
            assert not any(method == "DELETE" for method, _ in server.calls[before:])
            for key, type_name, code, version, expected in [
                ("AccessDeniedException", distributed_task_type_name("AccessDeniedException", version14=True), 1, "true", 7),
                # An unknown key still reaches the C# TypeName fallback and constructs AccessDeniedException.
                ("FutureAccessKey", distributed_task_type_name("AccessDeniedException"), 1, "true", 7),
                ("FutureAccessKey", "Microsoft.TeamFoundation.DistributedTask.WebApi.AccessDeniedException, legacy", 1, "true", 7),
                ("FutureAccessKey", distributed_task_type_name("AccessDeniedException").lower(), 1, "true", 7),
                ("AccessDeniedException", distributed_task_type_name("AccessDeniedException"), 1, "0", 1),
                ("AccessDeniedException", distributed_task_type_name("AccessDeniedException"), 2, "true", 1),
                ("TaskAgentPoolNotFoundException", distributed_task_type_name("TaskAgentPoolNotFoundException"), 1, "true", 1),
            ]:
                server.poll_failure = {"typeKey": key, "typeName": type_name, "errorCode": code,
                                       "message": VSS_MESSAGE_SENTINEL}
                output = run("run", "--once", version=version, expected=expected)
                assert "Job " not in output
                assert VSS_MESSAGE_SENTINEL not in output
                assert server.poll_failure is None
            for status in (302, 401):
                for bearer, count, exit_code in [(True, 2, 1), (False, 1, 7)]:
                    server.auth_challenges = [(status, bearer)] * count
                    before = len(server.calls)
                    output = run("run", "--once", version="true", expected=exit_code)
                    assert "Job " not in output
                    assert VSS_MESSAGE_SENTINEL not in output
                    assert not server.auth_challenges
                    assert server.calls[before:].count(("GET", f"{POOL}/messages")) == count
            server.hosted_shutdown = True
            before = len(server.calls)
            assert "Job " not in run("run", "--once")
            assert not server.hosted_shutdown
            assert not any(method == "DELETE" for method, _ in server.calls[before:])
            # These exceptions are terminal when the broker throws them
            # directly. The legacy SDK wraps both into a generic response.
            for name in ("RunnerNotFoundException", "HostedRunnerDeprovisionedException"):
                server.poll_failure = {"typeName": f"GitHub.Services.WebApi.{name}, Sdk",
                                       "message": VSS_MESSAGE_SENTINEL}
                server.hosted_shutdown = True
                before = len(server.calls)
                output = run("run", "--once")
                assert "Job " not in output and VSS_MESSAGE_SENTINEL not in output
                assert server.poll_failure is None and not server.hosted_shutdown
                assert server.calls[before:].count(("GET", f"{POOL}/messages")) == 2
                assert not any(method == "DELETE" for method, _ in server.calls[before:])
            settings = json.loads(settings_path.read_text())
            settings["skip_session_recover"] = True
            settings_path.write_text(json.dumps(settings))
            before = len(server.calls)
            server.expired = False
            assert "Job " not in run("run", "--once", expected=1)
            calls = server.calls[before:]
            assert server.expired and calls.count(("POST", f"{POOL}/sessions")) == 1
            assert calls.count(("GET", f"{POOL}/messages")) == 1
            assert not (workspace(server.root) / "legacy-job-ran").exists()
            server.expired = False
            settings = json.loads(settings_path.read_text())
            settings["skip_session_recover"] = False
            settings_path.write_text(json.dumps(settings))
            verify_recovery_watchdog(server, runner, environment)
            verify_renewal_retries(server, run)
            verify_legacy_console_feed(server, run)
            server.delivery = "direct"
            run("remove", "--pat", "fixture-pat")
            assert not (server.root / ".runner-rattle").exists()
        finally:
            server.shutdown()
            thread.join()
    print("Rattle legacy registration, encrypted sessions, and job completion smoke tests passed.")


if __name__ == "__main__":
    main()
