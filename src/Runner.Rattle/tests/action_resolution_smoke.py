#!/usr/bin/env python3
"""Exercise action preparation and JobTelemetry over a loopback Run Service job."""

from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tarfile
from urllib.parse import urlsplit

from action_manifest_smoke import action_step, archive, runner_home
from runner_fixture import LaunchFixture, PinnedAction, RESOLVE_PATH, Server, expression, mapping, run_fixture_job


FIRST = PinnedAction("acme/directory", "1" * 40, "fixture")
SECOND = PinnedAction("acme/other", "2" * 40, "fixture")
MANIFEST = "name: prepared\ndescription: fixture\nruns:\n  using: node24\n  main: main.js\n"
PRIVATE_DETAIL = "private-service-diagnostic"


class Resolver(LaunchFixture):
    def end_headers(self):
        # Suppress the independent HTTP transport retries when exercising
        # the outer ActionManager decisions.
        if self.server.fault == "rate-limit":
            self.send_header("X-VSS-HostOfflineError", "fixture")
        super().end_headers()

    def route(self):
        server = self.server
        path = urlsplit(self.path).path
        if self.command == "POST" and path == RESOLVE_PATH and server.fault:
            server.calls.append(("POST", path))
            assert self.headers.get("Authorization") == f"Bearer {server.access_token()}"
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            assert body["actions"] == [{"action": SECOND.repository, "version": SECOND.commit, "path": ""}]
            if server.fault == "missing":
                self.reply(200, {"actions": {}})
            elif server.fault == "no-list":
                self.reply(200, {})
            elif server.fault == "unresolvable":
                self.reply(422, {"errors": {"key": {"message": PRIVATE_DETAIL}}})
            elif server.fault == "malformed":
                self.reply(422, {"errors": {"key": None}})
            elif server.fault == "rate-limit":
                self.reply(429, {"message": PRIVATE_DETAIL})
            else:
                raise AssertionError("unexpected service response case")
        elif self.command == "GET" and path.startswith("/archives/") and server.archive_status:
            server.calls.append(("GET", path))
            self.reply(server.archive_status, {"message": PRIVATE_DETAIL})
        else:
            super().route()


def entry(index, ref, condition="success()"):
    result = action_step({})
    label = f"prepared_{index}"
    result.update(id=label, contextName=label, name=label, displayName=label, reference=ref, condition=condition)
    return result


def script(marker):
    return f"require('node:fs').appendFileSync('executed.txt', '{marker}');\n"


def context_data(job=None):
    contexts = {
        "github": {"t": 2, "d": [
            {"k": "repository", "v": "acme/demo"},
            {"k": "sha", "v": "9" * 40},
        ]},
        **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
    }
    if job is not None:
        contexts["job"] = {"t": 2, "d": [{"k": key, "v": value} for key, value in job.items()]}
    return contexts


def operation(download=False, result="succeeded"):
    payload = {"operation": "download_action" if download else "resolve_actions", "result": result}
    message = "resolve_download_actions_telemetry:" + json.dumps(payload, separators=(",", ":"))
    return {"type": "General", "message": message}


def check(listener, node, server, name, steps, archives, expected, *, fault="", archive_status=0, category=None,
          variable="false", switch="", conclusion="succeeded", executions="", retries=0,
          extra_variables=None, contexts=None, resolution_plan=None):
    variables = {
        "actions_batch_action_resolution": {"value": variable},
        "actions_display_helpful_actions_download_errors": {"value": "true"},
    }
    variables.update(extra_variables or {})
    server.reset(steps, archives=archives, variables=variables,
                 **({"contextData": contexts} if contexts is not None else {}))
    server.fault = fault
    server.archive_status = archive_status
    # GetDownloadInfoAsync groups on name@ref, retaining the first path.
    server.action_paths.discard((FIRST.repository, FIRST.commit, "two"))
    with runner_home(listener, node) as (root, environment):
        environment["ACTIONS_BATCH_ACTION_RESOLUTION"] = switch
        environment["_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF"] = "true"
        run_fixture_job(root, server, 90, name, environment=environment, github_url="https://github.com/acme/demo",
                        resolution_plan=resolution_plan)
        marker = root / "_work/demo/demo/executed.txt"
        recorded = marker.read_text() if marker.is_file() else ""
        assert recorded == executions, (name, recorded)
    complete = server.complete
    expected_calls = len(resolution_plan) if resolution_plan is not None else int(bool(archives)) + retries
    assert server.calls.count(("POST", RESOLVE_PATH)) == expected_calls, name
    assert complete["conclusion"] == conclusion, (name, complete["conclusion"])
    assert PRIVATE_DETAIL not in json.dumps(complete)
    assert "jobTelemetry" not in complete
    assert_infrastructure(complete, category, owner="setup_job")
    if expected:
        assert complete.get("telemetry") == expected, (name, complete.get("telemetry"))
    else:
        assert "telemetry" not in complete, name
    if fault or resolution_plan == []:
        assert not any(path.startswith("/archives/") for _, path in server.calls), name
    if conclusion == "failed":
        setup = complete["stepResults"][0]
        assert setup["action_name"] == "setup_job" and setup["conclusion"] == "failed", name


def assert_infrastructure(complete, category, *, owner=None):
    """Check the completion field, emitting record and omission of false DTO members."""
    tagged = []
    for record in [*complete["stepResults"], complete]:
        for issue in record.get("annotations", []):
            assert "category" not in issue and "infrastructureFailureCategory" not in issue
            if "isInfrastructureIssue" in issue:
                assert issue["isInfrastructureIssue"] is True and issue["level"] == "failure"
                assert issue["message"].strip() and PRIVATE_DETAIL not in issue["message"]
                tagged.append(record)
    if category is None:
        assert "infrastructureFailureCategory" not in complete and not tagged
        return
    assert complete.get("infrastructureFailureCategory") == category, category
    assert len(tagged) == 1
    if owner is None:
        assert tagged[0] is complete
    else:
        assert tagged[0] is not complete and tagged[0].get("action_name") == owner


def check_preparation_routes(listener, node, server):
    # PrepareActionsAsync receives the setup or local action's task context.
    # A deeper local action can instead defer its issue to the job.
    for nested, fix, send, target in [
        (False, False, False, "task"),
        (True, False, False, "hidden"),
        (True, False, True, "job"),
        (True, True, False, "task"),
        (True, True, True, "task"),
    ]:
        local = entry(0, {"type": 1, "repositoryType": "self", "path": "./outer"})
        variables = {"actions_batch_action_resolution": {"value": "true"},
                     "actions_display_helpful_actions_download_errors": {"value": "true"},
                     "RunService.FixEmbeddedIssues": {"value": str(fix).lower()},
                     "actions_send_job_level_annotations": {"value": str(send).lower()}}
        server.reset([local], archives={SECOND: b"not requested"}, variables=variables)
        server.fault = "rate-limit"
        server.archive_status = 0
        with runner_home(listener, node) as (root, environment):
            environment["_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF"] = "true"
            work = root / "_work/demo/demo"
            remote = f"{SECOND.repository}@{SECOND.commit}"
            actions = [("outer", "./inner"), ("inner", remote)] if nested else [("outer", remote)]
            for name, uses in actions:
                directory = work / name
                directory.mkdir(parents=True)
                (directory / "action.yml").write_text(
                    f"name: {name}\ndescription: offline\nruns:\n  using: composite\n  steps:\n    - uses: {uses}\n")
            run_fixture_job(root, server, 90, f"preparation-{nested}-{fix}-{send}",
                            environment=environment, github_url="https://github.com/acme/demo")
        complete = server.complete
        assert complete["conclusion"] == "failed" and PRIVATE_DETAIL not in json.dumps(complete)
        assert server.calls.count(("POST", RESOLVE_PATH)) == 1
        setup, task = complete["stepResults"][:2]
        assert setup["conclusion"] == "succeeded" and task["conclusion"] == "failed"
        assert task["action_name"] == "./outer"
        assert_infrastructure(complete, None if target == "hidden" else "resolve_action",
                              owner="./outer" if target == "task" else None)
        if target == "job":
            assert complete["annotations"][0]["stepNumber"] == task["number"]
        else:
            assert complete["annotations"] == []


def check_issue_replay(listener, node, server):
    # Command output reaches the embedded context. A blank retained warning
    # consumes a slot even though IssueExtensions later suppresses it.
    commands = ["::warning:: "]
    for index in range(1, 12):
        commands += [f"::warning::warning-{index}", f"::error::error-{index}"]
    commands += ["::notice::" + "p" * 4095 + "🚀tail",
                 "::notice isInfrastructureIssue=true::notice-after-limit"]
    script = "printf '%s\\n' " + " ".join(f"'{line}'" for line in commands)
    manifest = {"name": "emit", "description": "offline", "runs": {
        "using": "composite", "steps": [{"shell": "bash", "run": script}]}}
    for fix, send in [(False, False), (False, True), (True, False), (True, True)]:
        local = entry(0, {"type": 1, "repositoryType": "self", "path": "./emit"})
        variables = {"actions_batch_action_resolution": {"value": "true"},
                     "DistributedTask.EnhancedAnnotations": {"value": "true"},
                     "RunService.FixEmbeddedIssues": {"value": str(fix).lower()},
                     "actions_send_job_level_annotations": {"value": str(send).lower()}}
        server.reset([local], archives={}, variables=variables)
        server.fault = ""
        server.archive_status = 0
        with runner_home(listener, node) as (root, environment):
            path = root / "_work/demo/demo/emit/action.yml"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            run_fixture_job(root, server, 90, f"embedded-issues-{fix}-{send}",
                            environment=environment, github_url="https://github.com/acme/demo")
        result = server.complete
        assert result["conclusion"] == "succeeded" and "infrastructureFailureCategory" not in result
        task = result["stepResults"][1]
        assert task["action_name"] == "./emit"
        job_rows, task_rows = result["annotations"], task["annotations"]
        assert bool(task_rows) == fix and bool(job_rows) == (send and not fix)
        if not (fix or send):
            continue
        rows = task_rows if fix else job_rows
        assert all(row["stepNumber"] == task["number"] and "isInfrastructureIssue" not in row for row in rows)
        expected = []
        for index in range(1, 11):
            if index < 10:
                expected.append(("warning", f"warning-{index}"))
            expected.append(("failure", f"error-{index}"))
        expected += [("notice", "p" * 4095 + "\ufffd"), ("notice", "notice-after-limit")]
        assert [(row["level"], row["message"]) for row in rows] == expected


def check_job_hooks(listener, node, server, case):
    # Operators may use these hooks to grant and revoke access. A failed
    # resolution must not let either script observe a partially prepared job.
    failed_resolution = case == "unresolvable"
    failed_setup = failed_resolution or case == "invalid-workflow-inputs"
    failed_start = case == "start-failure"
    contexts = context_data()
    variables = {"actions_display_helpful_actions_download_errors": {"value": "true"}}
    # JobExtension reads message.ContextData only for a present workflow
    # path variable. An empty value still requires a regular dictionary.
    if case in ("invalid-workflow-inputs", "success"):
        variables["system.workflowFileFullPath"] = {"value": ""}
    if case in ("invalid-workflow-inputs", "no-workflow-path"):
        contexts["inputs"] = {"t": 5, "d": [{"k": "arg", "v": PRIVATE_DETAIL}]}
    contexts["github"]["d"].append({"k": "event", "v": "from-server"})
    action = entry(0, SECOND.reference())
    recovery = entry(1, {"type": 3}, "failure()")
    recovery["inputs"] = mapping(script='printf recovery >> executed.txt\n', shell="bash")
    # Each stage can edit the event. Require the next stage to see the
    # server's copy before it records that it ran.
    check = """
const fs = require('node:fs');
const file = process.env.GITHUB_EVENT_PATH;
if (fs.readFileSync(file, 'utf8') !== 'from-server') process.exit(3);
fs.writeFileSync(file, 'from-action');
"""
    manifest = MANIFEST + "  pre: pre.js\n  post: post.js\n"
    scripts = {f"{stage}.js": check + script(stage) for stage in ("pre", "main", "post")}
    server.reset([action, recovery], archives={SECOND: archive(manifest, scripts)},
                 variables=variables,
                 contextData=contexts)
    server.fault = "unresolvable" if failed_resolution else ""
    server.archive_status = 0
    with runner_home(listener, node) as (root, environment):
        environment["_GITHUB_ACTION_DOWNLOAD_NO_BACKOFF"] = "true"
        for stage, marker in (("STARTED", "start"), ("COMPLETED", "end")):
            path = root / f"{marker}.sh"
            body = f'printf {marker} >> "$GITHUB_WORKSPACE/executed.txt"\n'
            body += 'test "$(cat "$GITHUB_EVENT_PATH")" = from-server || exit 3\n'
            body += 'printf from-hook > "$GITHUB_EVENT_PATH"\n'
            if failed_start and stage == "STARTED":
                body += "exit 1\n"
            path.write_text(body)
            environment[f"ACTIONS_RUNNER_HOOK_JOB_{stage}"] = str(path)
        output = run_fixture_job(root, server, 90, f"job-hook-{case}", environment=environment,
                                 github_url="https://github.com/acme/demo")
        assert PRIVATE_DETAIL not in output, case
        marker = root / "_work/demo/demo/executed.txt"
        actual = marker.read_text() if marker.is_file() else ""
        expected = "" if failed_setup else ("startrecoveryend" if failed_start else "startpremainpostend")
        assert actual == expected, (case, actual)
    complete = server.complete
    assert complete["conclusion"] == ("failed" if failed_setup or failed_start else "succeeded"), case
    assert server.calls.count(("POST", RESOLVE_PATH)) == 1, case
    assert sum(path.startswith("/archives/") for _, path in server.calls) == (0 if failed_resolution else 1), case
    reports = complete["stepResults"]
    assert reports[0]["conclusion"] == ("failed" if failed_setup else "succeeded"), case
    assert reports[-1]["action_name"] == "complete_job"
    if failed_setup:
        assert len(reports) == 2 and PRIVATE_DETAIL not in json.dumps(complete)
    else:
        assert reports[1]["action_name"] == "Pre Job Hook" and reports[-2]["action_name"] == "Post Job Hook"
        assert reports[1]["conclusion"] == ("failed" if failed_start else "succeeded")
        assert reports[-2]["conclusion"] == "succeeded"


def check_container_webhook(listener, node, server):
    # Exercise the actual Docker lifecycle through a local container hook.
    # No daemon, pulled image or credentials are needed.
    contexts = context_data()
    contexts["github"]["d"].append({"k": "event", "v": "original"})
    manifest = """name: event reader
description: fixture
runs:
  using: docker
  image: docker://fixture.example/reader:v1
  pre-entrypoint: pre
  entrypoint: main
  post-entrypoint: post
"""
    server.reset([entry(0, SECOND.reference())], archives={SECOND: archive(manifest, {})},
                 variables={"DistributedTask.AllowRunnerContainerHooks": {"value": "true"}},
                 contextData=contexts)
    server.fault = ""
    server.archive_status = 0
    with runner_home(listener, node) as (root, environment):
        hook = root / "container.js"
        hook.write_text("""
const fs = require('node:fs');
const path = require('node:path');
const {command, args, responseFile} = JSON.parse(fs.readFileSync(0, 'utf8'));
if (command !== 'run_container_step') process.exit(1);
const source = dest => args.systemMountVolumes.find(v => v.targetVolumePath === dest).sourceVolumePath;
const event = path.join(source('/github/workflow'), 'event.json');
if (args.environmentVariables.GITHUB_EVENT_PATH !== '/github/workflow/event.json') process.exit(2);
if (fs.readFileSync(event, 'utf8') !== 'original') process.exit(3);
fs.appendFileSync(path.join(source('/github/workspace'), 'stages'), args.entryPoint);
fs.writeFileSync(event, args.entryPoint);
fs.writeFileSync(responseFile, JSON.stringify({state:{}}));
""")
        environment["ACTIONS_RUNNER_CONTAINER_HOOKS"] = str(hook)
        run_fixture_job(root, server, 90, "container-webhook", environment=environment,
                        github_url="https://github.com/acme/demo")
        stages = root / "_work/demo/demo/stages"
        actual = stages.read_text()
        assert actual == "premainpost", actual
        assert server.complete["conclusion"] == "succeeded"


def check_blocked_event(listener, node, server):
    # A pre script replaces the payload directory with a symlink. Neither
    # main nor post may write through it. The post must still be attempted.
    contexts = context_data()
    contexts["github"]["d"].append({"k": "event", "v": "original"})
    manifest = MANIFEST + "  pre: pre.js\n  post: post.js\n"
    pre = script("pre") + """
const fs = require('node:fs');
const dir = require('node:path').dirname(process.env.GITHUB_EVENT_PATH);
fs.renameSync(dir, dir + '-original');
fs.writeFileSync('event.json', 'untouched');
fs.symlinkSync(process.cwd(), dir);
"""
    files = {"pre.js": pre, "main.js": script("main"), "post.js": script("post")}
    action = entry(0, SECOND.reference())
    action["id"] = "26f4d5b1-4102-4cd7-b656-724e3d52d00c"
    server.reset([action], archives={SECOND: archive(manifest, files)},
                 contextData=contexts)
    server.fault = ""
    server.archive_status = 0
    with runner_home(listener, node) as (root, environment):
        run_fixture_job(root, server, 90, "blocked-event", environment=environment,
                        github_url="https://github.com/acme/demo")
        workspace = root / "_work/demo/demo"
        assert (workspace / "executed.txt").read_text() == "pre"
        assert (workspace / "event.json").read_text() == "untouched"
        assert server.complete["conclusion"] == "failed"
        setup, main, post, final = server.complete["stepResults"]
        assert setup["action_name"] == "setup_job" and final["action_name"] == "complete_job"
        assert main["conclusion"] == post["conclusion"] == "failed"
        assert main["external_id"] == action["id"]
        assert post["external_id"] != action["id"]
        for report in (main, post):
            assert any("scratch subdirectory" in item["message"] for item in report["annotations"])


def check_webhook_payload(listener, node, server):
    # Compare bytes to catch a BOM, a trailing LF or a string serialized twice.
    data = {"t": 2, "d": [{"k": "a", "v": {"t": 1, "a": [True, "π", None]}}]}
    large = "x" * (1024 * 1024)
    for name, event, expected in (
        ("object", data, '{\n  "a": [\n    true,\n    "π",\n    null\n  ]\n}'.encode()),
        ("large", {"t": 2, "d": [{"k": "a", "v": large}]}, ('{\n  "a": "' + large + '"\n}').encode()),
        ("empty", "", b""),
        ("string", ' { "test" : true }\r\n', b' { "test" : true }\r\n'),
        ("missing", None, b"preserved"),
        ("null", None, None),
    ):
        contexts = context_data()
        github = contexts["github"]["d"]
        if name == "missing":
            github.append({"k": "event_path", "v": "preserved"})
            body = ('test -d "$RUNNER_TEMP/_github_workflow"\n'
                    'test ! -e "$RUNNER_TEMP/_github_workflow/event.json"\n'
                    'printf %s "$GITHUB_EVENT_PATH" > observed')
        else:
            github.append({"k": "event", "v": event})
            body = 'cat "$GITHUB_EVENT_PATH" > observed'
        run = entry(0, {"type": 3})
        run["inputs"] = mapping(script=f"set -eu\n{body}\n", shell="bash")
        steps = [run]
        if name in ("object", "large", "empty", "string"):
            # Both the retained and oversized JSON paths must replace the
            # directory entry without writing through a workflow's symlink.
            swap = entry(1, {"type": 3})
            swap["inputs"] = mapping(script="""set -eu
printf untouched > sentinel
rm "$GITHUB_EVENT_PATH"
ln -s "$PWD/sentinel" "$GITHUB_EVENT_PATH"
""", shell="bash")
            replay = entry(2, {"type": 3})
            replay["inputs"] = mapping(script="""set -eu
test ! -L "$GITHUB_EVENT_PATH"
cmp "$GITHUB_EVENT_PATH" observed
test "$(cat sentinel)" = untouched
""", shell="bash")
            steps.extend([swap, replay])
        server.reset(steps, variables={"actions_batch_action_resolution": {"value": "true"}},
                     contextData=contexts)
        server.fault = ""
        server.archive_status = 0
        with runner_home(listener, node) as (root, environment):
            run_fixture_job(root, server, 90, f"webhook-{name}", environment=environment,
                            github_url="https://github.com/acme/demo")
            observed = root / "_work/demo/demo/observed"
            if expected is None:
                assert server.complete["conclusion"] == "failed" and not observed.exists(), name
                assert server.complete["stepResults"][0]["conclusion"] == "succeeded", name
            else:
                assert server.complete["conclusion"] == "succeeded", name
                assert observed.read_bytes() == expected, name


def check_action_identity(listener, node, server):
    # Conditions and step env see the previous action. With-inputs, defaults
    # and process exports see the selected repository or two empty strings.
    contexts = context_data()
    contexts["github"]["d"].extend([
        {"k": "action_repository", "v": "seed"},
        {"k": "action_ref", "v": "old"},
    ])
    pair = "format('{0}@{1}', github.action_repository, github.action_ref)"
    remote = entry(1, SECOND.reference(), "github.action_ref == 'old'")
    remote["environment"] = mapping(PREVIOUS=expression(pair))
    remote["inputs"] = mapping(current=expression(pair))
    skipped = entry(2, {"type": 3}, "false")
    # A background script clears its copy of both fields. The wait must
    # leave the foreground pair intact for the next step's environment.
    background = entry(5, {"type": 3})
    background.update(id="00000000-0000-0000-0000-000000000005", background=True)
    background["inputs"] = mapping(script=(
        'set -eu\n'
        'test -z "$GITHUB_ACTION_REPOSITORY$GITHUB_ACTION_REF"\n'
        'printf background >> executed.txt\n'
    ), shell="bash")
    wait = {"type": 5, "id": "00000000-0000-0000-0000-000000000006", "name": "wait", "controlType": "wait-all"}
    shell = entry(3, {"type": 3})
    shell["environment"] = mapping(PREVIOUS=expression(pair))
    shell["inputs"] = mapping(script=(
        'set -eu\n'
        f'test "$PREVIOUS" = "{SECOND.repository}@{SECOND.commit}"\n'
        'test -z "$GITHUB_ACTION_REPOSITORY$GITHUB_ACTION_REF"\n'
        'printf script >> executed.txt\n'
    ), shell="bash")
    local = entry(4, {"type": 1, "repositoryType": "SeLf", "name": "ignore", "ref": "ignore", "path": "./local"})
    local["environment"] = mapping(PREVIOUS=expression(pair))
    local["inputs"] = mapping(current=expression(pair))
    manifest = MANIFEST.replace("runs:", """inputs:
  current:
    description: resolved step inputs
  revision:
    default: "${{ github.action_ref }}"
runs:""")
    body = """
const assert = require('node:assert/strict');
const fs = require('node:fs');
const env = process.env;
const local = __dirname.endsWith('/local');
assert.equal(env.PREVIOUS, local ? '@' : 'seed@old');
assert.equal(env.GITHUB_ACTION_REPOSITORY, local ? '' : 'acme/other');
assert.equal(env.GITHUB_ACTION_REF, local ? '' : '2'.repeat(40));
assert.equal(env.INPUT_CURRENT, env.GITHUB_ACTION_REPOSITORY + '@' + env.GITHUB_ACTION_REF);
assert.equal(env.INPUT_REVISION, env.GITHUB_ACTION_REF);
if (!local) fs.cpSync(__dirname, 'local', {recursive: true});
fs.appendFileSync('executed.txt', local ? 'local' : 'remote');
"""
    check(listener, node, server, "action-identity", [remote, skipped, background, wait, shell, local],
          {SECOND: archive(manifest, {"main.js": body})}, [operation(), operation(True)],
          contexts=contexts, executions="remotebackgroundscriptlocal")


def check_post_identity(listener, node, server):
    # Post conditions run in reverse order. After the script clears the
    # pair, the first post to run must update it before the earlier post.
    def with_post(action, condition, marker):
        manifest = MANIFEST + f"  post: post.js\n  post-if: {condition}\n"
        post = f"""
const assert = require('node:assert/strict');
assert.equal(process.env.GITHUB_ACTION_REPOSITORY, '{action.repository}');
assert.equal(process.env.GITHUB_ACTION_REF, '{action.commit}');
"""
        return archive(manifest, {"main.js": script(marker), "post.js": post + script(marker.upper())})

    pair = f"github.action_repository == '{SECOND.repository}' && github.action_ref == '{SECOND.commit}'"
    archives = {
        FIRST: with_post(FIRST, pair, "a"),
        SECOND: with_post(SECOND, "github.action_repository == '' && github.action_ref == ''", "b"),
    }
    last = entry(3, {"type": 3})
    last["inputs"] = mapping(script="printf x >> executed.txt", shell="bash")
    check(listener, node, server, "post-identity-order",
          [entry(1, FIRST.reference()), entry(2, SECOND.reference()), last], archives,
          [operation(), operation(True), operation(True)], executions="abxBA")


def check_nested_identity(listener, node, server):
    # The compatibility switch selects where the innermost embedded
    # action copies GitHub context from, before it runs as a script.
    outer = f"""name: outer
description: nested identity
runs:
  using: composite
  steps:
    - uses: {SECOND.repository}@{SECOND.commit}
"""
    inner = """name: inner
description: nested identity
runs:
  using: composite
  steps:
    - run: |
        set -eu
        test -z "$GITHUB_ACTION_REPOSITORY$GITHUB_ACTION_REF"
        printf '%s@%s' "$SEEN" "$REVISION" >> executed.txt
      shell: bash
      env:
        SEEN: "${{ github.action_repository }}"
        REVISION: "${{ github.action_ref }}"
"""
    for fixed, origin in (("false", FIRST), ("true", SECOND)):
        check(listener, node, server, "nested-identity-" + fixed, [entry(0, FIRST.reference())],
              {FIRST: archive(outer, {}), SECOND: archive(inner, {})},
              [operation(), operation(True), operation(), operation(True)], variable="true",
              executions=f"{origin.repository}@{origin.commit}",
              extra_variables={"actions_fix_embedded_github_context": {"value": fixed}},
              resolution_plan=[[(FIRST.repository, FIRST.commit, "")], [(SECOND.repository, SECOND.commit, "")]])


def root_archive(directories, *, standalone=False):
    """A valid tar stream that does not have exactly one top-level directory and nothing else."""
    output = BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as bundle:
        for index in range(directories):
            member = tarfile.TarInfo(f"root-{index}")
            member.type = tarfile.DIRTYPE
            member.mode = 0o755
            bundle.addfile(member)
        if standalone:
            bundle.addfile(tarfile.TarInfo("file.txt"))
    return output.getvalue()


def main():
    listener = Path(sys.argv[1]).resolve(strict=True)
    node = listener.parent.parent / "externals/node24/bin/node"
    os.environ["NODE"] = str(node)
    first = archive(MANIFEST, {
        "one/action.yml": MANIFEST, "one/main.js": script("1"),
        "two/action.yml": MANIFEST, "two/main.js": script("2"),
    })
    second = archive(MANIFEST, {"main.js": script("b")})
    workflow = PinnedAction("acme/workflows", "8" * 40, "fixture")
    workflow_archive = archive(MANIFEST, {"main.js": script("w")})
    parent = PinnedAction("acme/composite", "3" * 40, "fixture")
    nested = PinnedAction("acme/other", "4" * 40, "fixture")
    # Both failing posts check their parent's identity before execution
    # and their own identity when handling the failure.
    child_manifest = MANIFEST + """  post: post.js
  post-if: github.action_repository == 'acme/composite'
"""
    composite_manifest = f"""name: nested resolution
description: synthetic composite fixture
runs:
  using: composite
  steps:
    - uses: $/inside
      continue-on-error: "${{{{ github.action_repository == 'acme/composite' && github.action_ref == '{parent.commit}' }}}}"
    - uses: acme//other\\\\deeper///multiple/action@{nested.commit}
      continue-on-error: "${{{{ github.action_repository == 'acme/other' && github.action_ref == '{nested.commit}' }}}}"
      env:
        PARENT: "${{{{ github.action_repository }}}}"
      with:
        repository: "${{{{ github.action_repository }}}}"
        revision: "${{{{ github.action_ref }}}}"
    - run: |
        set -eu
        test "$PARENT" = acme/composite
        test -z "$GITHUB_ACTION_REPOSITORY$GITHUB_ACTION_REF"
        printf child >> executed.txt
      env:
        PARENT: "${{{{ github.action_repository }}}}"
      shell: bash
"""
    nested_js = """
const assert = require('node:assert/strict');
const env = process.env;
assert.equal(env.PARENT, 'acme/composite');
assert.equal(env.INPUT_REPOSITORY, 'acme/other');
assert.equal(env.INPUT_REVISION, '4'.repeat(40));
assert.equal(env.GITHUB_ACTION_REPOSITORY, env.INPUT_REPOSITORY);
assert.equal(env.GITHUB_ACTION_REF, env.INPUT_REVISION);
"""
    inherited_js = """
const assert = require('node:assert/strict');
assert.equal(process.env.GITHUB_ACTION_REPOSITORY, 'acme/composite');
assert.equal(process.env.GITHUB_ACTION_REF, '3'.repeat(40));
"""
    parent_archive = archive(composite_manifest, {
        "inside/action.yml": child_manifest,
        "inside/main.js": inherited_js + script("nested"),
        "inside/post.js": inherited_js + script("post-self") + "process.exitCode = 17;\n",
    })
    nested_archive = archive(MANIFEST, {
        "deeper/multiple/action/action.yml": child_manifest,
        "deeper/multiple/action/main.js": nested_js + script("external"),
        "deeper/multiple/action/post.js": nested_js + script("post-external") + "process.exitCode = 17;\n",
    })
    with Server(Resolver) as server:
        check_action_identity(listener, node, server)
        check_post_identity(listener, node, server)
        check_nested_identity(listener, node, server)
        check_preparation_routes(listener, node, server)
        check_issue_replay(listener, node, server)
        for case in ("unresolvable", "invalid-workflow-inputs", "no-workflow-path", "start-failure", "success"):
            check_job_hooks(listener, node, server, case)
        check_container_webhook(listener, node, server)
        check_blocked_event(listener, node, server)
        check_webhook_payload(listener, node, server)
        refs = [FIRST.reference("one"), SECOND.reference(), FIRST.reference("two")]
        group = [entry(i, ref) for i, ref in enumerate(refs)]
        for flag in ("true", "false"):
            check(listener, node, server, "group-" + flag, group, {FIRST: first, SECOND: second},
                  [operation(), operation(True), operation(True), operation(True)], variable=flag, executions="1b2")
            assert server.resolutions == [(FIRST.repository, FIRST.commit), (SECOND.repository, SECOND.commit)]
        local = [entry(0, {"type": 1, "repositoryType": "self", "path": "./missing"}, "false")]
        for variable, switch, batch in [("1", "", False), ("true", "", True), ("false", "$TrUe", True)]:
            check(listener, node, server, "self-only", local, {}, [] if batch else [operation()],
                  variable=variable, switch=switch)
        workflow_context = context_data({"workflow_repository": workflow.repository, "workflow_sha": workflow.commit})
        self_repository = [entry(0, {"type": 1, "repositoryType": "selfRepository", "path": ""})]
        check(listener, node, server, "self-repository-workflow-origin", self_repository,
              {workflow: workflow_archive}, [operation(), operation(True)], executions="w",
              extra_variables={"actions_self_repository": {"value": "true"}}, contexts=workflow_context,
              resolution_plan=[[(workflow.repository, workflow.commit, "")]])
        loopback = {"system.github.launch_endpoint": {"value": server.origin}}
        check(listener, node, server, "self-repository-disabled-fails-closed", self_repository, {}, [],
              conclusion="failed", extra_variables=loopback, contexts=workflow_context,
              resolution_plan=[])
        check(listener, node, server, "self-repository-missing-origin-fails-closed", self_repository, {}, [],
              conclusion="failed", extra_variables={**loopback, "actions_self_repository": {"value": "true"}},
              contexts=context_data({"workflow_repository": workflow.repository}),
              resolution_plan=[])
        # Collect every reference before contacting Launch. A valid earlier
        # entry must not cause a partial lookup for an invalid group.
        mixed = [entry(0, SECOND.reference()), entry(1, self_repository[0]["reference"])]
        check(listener, node, server, "self-repository-no-partial-group", mixed, {SECOND: second}, [],
              conclusion="failed", extra_variables={"actions_self_repository": {"value": "true"}},
              contexts=context_data({}), resolution_plan=[])

        after = entry(1, {"type": 3})
        after["environment"] = mapping(PREVIOUS=expression("github.action_repository"))
        after["inputs"] = mapping(script='set -eu\ntest "$PREVIOUS" = acme/composite\nprintf parent >> executed.txt',
                                  shell="bash")
        composite_step = [entry(0, parent.reference()), after]
        # Legacy preparation resolves the parent again with the child path.
        # Batch preparation uses the cached parent. Both download it only once.
        for batch in ("false", "true"):
            children = [(nested.repository, nested.commit, "deeper/multiple/action")]
            if batch == "false":
                children.insert(0, (parent.repository, parent.commit, "inside"))
            check(listener, node, server, "composite-self-and-multi-segment-uses-" + batch, composite_step,
                  {parent: parent_archive, nested: nested_archive},
                  [operation(), operation(True), operation(), operation(True), operation(True)],
                  variable=batch, executions="nestedexternalchildparentpost-externalpost-self",
                  extra_variables={"actions_self_repository": {"value": "true"}}, contexts=workflow_context,
                  resolution_plan=[[(parent.repository, parent.commit, "")], children])
        for fault, result in [
            ("missing", "succeeded"),
            ("no-list", "ArgumentNullException"),
            ("unresolvable", "UnresolvableActionDownloadInfoException"),
            ("rate-limit", "FailedToResolveActionDownloadInfoException"),
        ]:
            check(listener, node, server, fault, [group[1]], {SECOND: second}, [operation(result=result)],
                  fault=fault, conclusion="failed", category="resolve_action" if fault == "rate-limit" else None)
        check(listener, node, server, "malformed", [group[1]], {SECOND: second},
              [operation(result="FailedToResolveActionDownloadInfoException")],
              fault="malformed", conclusion="failed", retries=2, category="resolve_action")
        for archive_status, result, category in [
            (403, "AccessDeniedException", None),
            (404, "FailedToDownloadActionException", "error_download_action"),
            (0, "InvalidActionArchiveException", "invalid_action_download"),
        ]:
            check(listener, node, server, result, [group[1]], {SECOND: b"not a gzip archive"},
                  [operation(), operation(True, result)], archive_status=archive_status,
                  conclusion="failed", category=category)
        for name, contents in [("empty", root_archive(0)), ("two-roots", root_archive(2)),
                               ("file-only", root_archive(0, standalone=True)),
                               ("extra-file", root_archive(1, standalone=True))]:
            check(listener, node, server, name, [group[1]], {SECOND: contents},
                  [operation(), operation(True, "InvalidOperationException")], conclusion="failed")
    print("Action preparation, workflow origins, scoped downloads and telemetry passed.")


if __name__ == "__main__":
    main()
