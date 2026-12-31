#!/usr/bin/env python3
"""Check packaged Rattle against offline workflow jobs and expected side effects."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
import uuid

from runner_fixture import (
    FIXTURE_TOKEN, ResultsFixture, Server, checked_candidate, expression, link_or_copy, mapping, mounted_jit_files, run_fixture_job,
)


def step(index, name, script, *, condition="success()", shell="bash", env=None, **options):
    result = {
        "type": 4, "id": f"00000000-0000-0000-0000-{index:012d}",
        "contextName": name, "displayName": name, "condition": condition,
        "reference": {"type": 3}, "inputs": mapping(script=script, shell=shell), **options,
    }
    if env:
        result["environment"] = mapping(**env)
    return result


def action(index, name, path):
    result = step(index, name, "")
    result["reference"] = {"type": 1, "repositoryType": "self", "path": path}
    result["inputs"] = mapping(greeting="hello")
    return result


def control(index, name, kind, targets=None):
    result = {"type": 5, "id": f"00000000-0000-0000-0000-{index:012d}",
              "name": name, "displayName": name, "controlType": kind}
    if targets is not None:
        result["stepIds"] = targets
    return result


def background_cases():
    # A blocked background step must run concurrently with the foreground.
    # Wait for a sentinel, not a lucky scheduling interval, and bound failure.
    wait = r"""wait_for() {
  for i in {1..500}; do test -f "$1" && return 0; sleep 0.01; done
  exit 7
}
"""
    service = wait + r"""touch started
wait_for release
echo "ready=available" >> "$GITHUB_OUTPUT"
echo "LATER=flushed" >> "$GITHUB_ENV"
echo done > service-result
"""
    # Generated contexts stay hidden, except for the outputs dictionary that
    # a background wait flushes directly. The two dictionaries fold names at
    # different times, so the last exact spelling can lose at the second pass.
    writes = "echo '::set-output name=A::one'\nprintf 'a=two\\nA=three\\n' >> \"$GITHUB_OUTPUT\""
    yield ("steps-context", [
        step(1, "__internal", writes),
        step(2, "__skipped", "exit 1", condition="false"),
        step(3, "_Visible", writes),
        step(4, "__pending", writes, background=True),
        control(5, "__flush", "wait-all"),
        step(6, "observe", """python3 - <<'PY'
import json
import os
steps = json.loads(os.environ["OBSERVED_STEPS"])
assert list(steps) == ["_Visible", "__pending"]
assert list(steps["_Visible"]) == ["outputs", "outcome", "conclusion"]
assert steps["_Visible"] == {"outputs": {"A": "three"}, "outcome": "success", "conclusion": "success"}
assert steps["__pending"] == {"outputs": {"A": "two"}}
PY
printf '%s/%s\\n' "$DIRECT" "$DEFERRED" > parity.txt
""", env={"OBSERVED_STEPS": expression("toJSON(steps)"),
          "DIRECT": expression("steps._visible.outputs.a"), "DEFERRED": expression("steps.__pending.outputs.a")}),
    ], {}, "succeeded", "three/two\n")
    yield ("background-wait", [
        step(1, "service", service, background=True),
        step(2, "release", wait + 'wait_for started\ntest ! -e service-result\ntest -z "${LATER-}"\ntouch release'),
        control(3, "join", "wait", ["service"]),
        step(4, "after", 'printf "%s/%s/%s\\n" "$(cat service-result)" "$READY" "$LATER" > parity.txt',
             env={"READY": expression("steps.service.outputs.ready")}),
    ], {}, "succeeded", "done/available/flushed\n")
    yield ("background-case-sensitive-wait", [
        step(1, "service", 'echo "ready=yes" >> "$GITHUB_OUTPUT"\ntouch done',
             background=True, parallelGroupId="workers"),
        step(2, "barrier", wait + "wait_for done"),
        {**control(3, "early", "wait", ["SERVICE"]), "parallelGroupId": "workers",
         "displayNameToken": {"type": 0, "lit": "Wait by exact name"}},
        step(4, "pending", 'test -z "$EARLY"\necho pending > parity.txt',
             env={"EARLY": expression("steps.service.outputs.ready")}),
        control(5, "unknown", "wait", ["missing"]),
        control(6, "empty", "wait", []),
        control(7, "flush", "wait-all"),
        step(8, "after", 'echo "$READY" >> parity.txt', env={"READY": expression("steps.service.outputs.ready")}),
    ], {}, "succeeded", "pending\nyes\n")
    yield ("background-safety-flush", [
        step(1, "service", 'echo "ready=yes" >> "$GITHUB_OUTPUT"', background=True),
        control(2, "unmatched", "wait", ["Service"]),
        step(3, "after", 'printf "before:%s\\n" "$READY" > parity.txt',
             env={"READY": expression("steps.service.outputs.ready")}),
    ], {"jobOutputs": mapping(answer=expression("steps.service.outputs.ready"))}, "succeeded", "before:\n")
    yield ("background-cancel-failure", [
        step(1, "service", 'echo "ready=yes" >> "$GITHUB_OUTPUT"\necho "LATER=flushed" >> "$GITHUB_ENV"\n'
             'touch done\nexit 7', background=True),
        step(2, "barrier", wait + "wait_for done\nsleep 0.2"),
        control(3, "stop", "cancel", ["service"]),
        step(4, "after", 'printf "%s/%s/%s/%s\\n" "$READY" "$LATER" "$CHILD" "$STOP" > parity.txt', env={
            "READY": expression("steps.service.outputs.ready"), "CHILD": expression("steps.service.conclusion"),
            "STOP": expression("steps.stop.conclusion")}),
    ], {}, "failed", "yes/flushed/failure/success\n")
    yield ("background-repeat-wait", [
        step(1, "service", "exit 7", background=True),
        control(2, "first", "wait", ["service"]),
        control(3, "second", "wait", ["service"]),
        step(4, "after", 'echo "$FIRST/$SECOND" > parity.txt', condition="failure()", env={
            "FIRST": expression("steps.first.conclusion"), "SECOND": expression("steps.second.conclusion")}),
    ], {}, "failed", "failure/failure\n")
    yield ("background-wait-all", [
        step(1, "database", wait + "touch first\nwait_for release\necho a > database-result", background=True),
        step(2, "server", wait + "touch second\nwait_for release\necho b > server-result", background=True),
        step(3, "release", wait + "wait_for first\nwait_for second\ntouch release"),
        control(4, "join", "wait-all"),
        step(5, "after", "cat database-result server-result > parity.txt"),
    ], {}, "succeeded", "a\nb\n")
    yield ("background-implicit", [
        step(1, "service", wait + "touch started\nwait_for release\necho complete > parity.txt", background=True),
        step(2, "release", wait + "wait_for started\ntouch release"),
    ], {}, "succeeded", "complete\n")
    yield ("background-failure", [
        step(1, "service", "exit 7", background=True),
        control(2, "join", "wait", ["service"]),
        step(3, "after", "echo failed > parity.txt", condition="failure()"),
    ], {}, "failed", "failed\n")

    yield ("background-cancel-handled", [
        step(1, "service", """trap 'exit 0' INT TERM
touch started
while :; do sleep 0.2; done""", background=True),
        step(2, "running", wait + "wait_for started"),
        control(3, "stop", "cancel", ["service"]),
        step(4, "after", "echo stopped > parity.txt"),
    ], {}, "succeeded", "stopped\n")
    for name, options in [
        ("background-continue-on-error", {"continueOnError": True}),
        ("background-continue-expression", {"env": {"BG_PASS": "yes"},
                                            "continueOnError": expression("env.BG_PASS == 'yes'")}),
    ]:
        yield (name, [
            step(1, "service", "exit 7", background=True, **options),
            control(2, "join", "wait", ["service"]),
            step(3, "after", 'printf "%s/%s\\n" "$OUTCOME" "$CONCLUSION" > parity.txt', env={
                "OUTCOME": expression("steps.service.outcome"), "CONCLUSION": expression("steps.service.conclusion")}),
        ], {}, "succeeded", "failure/success\n")
    yield ("background-skipped", [
        step(1, "service", "exit 7", background=True, condition="false"),
        control(2, "join", "wait", ["service"]),
        step(3, "after", 'echo "$OUTCOME" > parity.txt', env={"OUTCOME": expression("steps.service.outcome")}),
    ], {}, "succeeded", "\n")
    yield ("background-cancel-finished", [
        step(1, "service", "echo complete > done", background=True),
        step(2, "running", wait + "wait_for done\nsleep 0.2"),
        control(3, "stop", "cancel", ["service"]),
        step(4, "after", "echo stopped > parity.txt"),
    ], {}, "succeeded", "stopped\n")

    yield ("background-cancel-queued", [
        step(1, "first", """trap 'exit 0' INT TERM
touch started
while :; do sleep 0.2; done""", background=True),
        step(2, "queued", "touch should-not-start", background=True),
        step(3, "foreground", wait + "wait_for started"),
        control(4, "stop", "cancel", ["first", "queued"]),
        step(5, "after", "test ! -e should-not-start\necho stopped > parity.txt"),
    ], {"variables": {"system.runner.maxbackgroundsteps": {"value": "1"}}}, "succeeded", "stopped\n")
    yield ("background-limited", [
        step(1, "first", wait + "touch first\nwait_for release\ntouch finished", background=True),
        step(2, "second", 'test -e finished\nprintf "%s\\n" "${LATE-unset}" > parity.txt', background=True),
        step(3, "foreground", wait + 'wait_for first\necho "LATE=changed" >> "$GITHUB_ENV"'),
        step(4, "release", 'test "$LATE" = changed\ntest ! -e parity.txt\ntouch release'),
        control(5, "join", "wait-all"),
    ], {"variables": {"system.runner.maxbackgroundsteps": {"value": "1"}}}, "succeeded", "unset\n")
    yield ("background-partial", [
        step(1, "first", "echo first > part", background=True),
        step(2, "second", wait + "wait_for release\ncat part > parity.txt", background=True),
        control(3, "join", "wait", ["first"]),
        step(4, "after", "test -s part\ntouch release"),
    ], {}, "succeeded", "first\n")


def pilot_routing():
    """Run the workflow's actual selectors through the packaged expression engine."""
    workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/build.yml").read_text()
    route = workflow.split("\n  hash-files:\n", 1)[1].split("runs-on: >-", 1)[1].split("timeout-minutes:", 1)[0]
    stage = workflow.split("Authorize a non-publishing pilot build", 1)[1].split("APPROVED: >-", 1)[1].split("run: |", 1)[0]
    github = {
        "repository": "javaDevJT/runner", "repository_id": "1505061180",
        "ref": "refs/heads/main", "event_name": "schedule", "run_attempt": "1",
        "workflow_ref": "javaDevJT/runner/.github/workflows/build.yml@refs/heads/main",
        "run_number": "421", "sha": "a" * 40, "actor_id": "123842956", "triggering_actor": "javaDevJT",
    }
    approval = {"RATTLE_PILOT": f"{github['sha']}:421"}
    stock = "truenas-runner-rattle-storage-8g"
    env, expected = {}, []

    def add(selector, result, *, changes=None, variables=None, publish=False):
        contexts = {"github": github | (changes or {}), "vars": variables or {}, "inputs": {"publish": publish}}
        # Replace only context roots. Keep literals, comparisons, short circuits,
        # parameter order, and the two actual runner labels under test.
        body = " ".join(selector.strip().removeprefix("${{").removesuffix("}}").split())
        def lookup(match):
            data = json.dumps(contexts[match.group()], separators=(",", ":")).replace("'", "''")
            return f"fromJSON('{data}')"
        env[f"CASE_{len(expected)}"] = expression(re.sub(r"\b(github|vars|inputs)(?=\.)", lookup, body))
        expected.append(result)

    add(route, "truenas-runner-rattle-pilot-storage-8g", variables=approval)
    for variables in ({}, {"RATTLE_PILOT": ""}, {"RATTLE_PILOT": "true"}, {"RATTLE_PILOT": stock}):
        add(route, stock, variables=variables)
    for key, value in [("repository_id", "1"), ("workflow_ref", "other"), ("event_name", "pull_request"),
                       ("event_name", "workflow_dispatch"), ("event_name", "push"), ("ref", "refs/heads/topic"),
                       ("run_attempt", "2"), ("run_number", "422"), ("sha", "b" * 40)]:
        add(route, stock, variables=approval, changes={key: value})
    manual = {"event_name": "workflow_dispatch"}
    add(stage, "true", changes=manual)
    add(stage, "false", changes=manual, publish=True)
    for key, value in [("actor_id", "123"), ("triggering_actor", "other"), ("run_attempt", "2"),
                       ("repository_id", "1"), ("repository", "other/runner"), ("ref", "refs/heads/topic")]:
        add(stage, "false", changes=manual | {key: value})
    script = "printf '%s\\n' " + " ".join(f'"${key}"' for key in env) + " > parity.txt"
    return ("pilot-routing", [step(1, "route", script, env=env)], {}, "succeeded", "\n".join(expected) + "\n")


def cases():
    setup = r"""set -eu
test "$GITHUB_ACTIONS" = true
test "$GITHUB_WORKSPACE" = "$PWD"
mkdir -p 'bin with spaces'
printf '#!/bin/sh\nprintf "found\\n"\n' > 'bin with spaces/parity-tool'
chmod +x 'bin with spaces/parity-tool'
echo "$PWD/bin with spaces" >> "$GITHUB_PATH"
printf 'MULTI<<END\nfirst\nsecond\nEND\n' >> "$GITHUB_ENV"
printf 'GITHUB_PARITY_PROBE=gh-value\nRUNNER_PARITY_PROBE=runner-value\n' >> "$GITHUB_ENV"
printf 'answer=42\n' >> "$GITHUB_OUTPUT"
printf 'start\n' > parity.txt
"""
    check = r"""set -eu
test "$MULTI" = "$(printf 'first\nsecond')"
test "$GITHUB_PARITY_PROBE" = gh-value
test "$RUNNER_PARITY_PROBE" = runner-value
test "$CONTEXT_PAIR" = gh-value/runner-value
test "$FROM_STEP" = 42
parity-tool >> parity.txt
printf '%s\n' "$FROM_STEP" >> parity.txt
"""
    yield ("files-and-outputs", [
        step(1, "setup", setup),
        step(2, "verify", check, shell="sh", env={
            "FROM_STEP": expression("steps.setup.outputs.answer"),
            "CONTEXT_PAIR": expression("format('{0}/{1}', env.GITHUB_PARITY_PROBE, env.RUNNER_PARITY_PROBE)"),
        }),
    ], {"jobOutputs": mapping(answer=expression("steps.setup.outputs.answer"))},
        "succeeded", "start\nfound\n42\n")
    yield ("linux-env-case", [
        step(1, "write", r"""printf 'MiXeD=one\nmixed=two\nMiXeD=three\n' >> "$GITHUB_ENV" """),
        step(2, "read", r"""set -eu
test "$MiXeD:$mixed:$CHECK" = 'three:two:three/two/true'
echo first > parity.txt""", env={"CHECK": expression(
            "format('{0}/{1}/{2}', env.MiXeD, (false || env)['mixed'], env.MIXED == null)")}),
        step(3, "shadow", r"""set -eu
test "$MiXeD:$mixed" = 'step:two'
echo second >> parity.txt""", condition="success() && case(true, env, github).MiXeD == 'step' && env.mixed == 'two'",
             env={"MiXeD": "step"}),
        step(4, "restore", "echo third >> parity.txt",
             condition="success() && env.MiXeD == 'three' && env.mixed == 'two'"),
        # Background keys coalesce in a separate case-insensitive dictionary.
        # At the join only the first spelling may change the Linux environment.
        step(5, "defer", r"""printf 'MiXeD=early\nmixed=middle\nMIXED=last\n' >> "$GITHUB_ENV" """,
             background=True),
        control(6, "flush", "wait", ["defer"]),
        step(7, "joined", r"""set -eu
test "$MiXeD:$mixed:$CHECK" = 'last:two:last/two/true'
test -z "${MIXED+x}"
echo fourth >> parity.txt""", env={"CHECK": expression(
            "format('{0}/{1}/{2}', env.MiXeD, env.mixed, env.MIXED == null)")}),
    ], {}, "succeeded", "first\nsecond\nthird\nfourth\n")
    # The comparer belongs to each dictionary. A projection can select
    # both kinds in a single array, including after a lazy branch.
    exact = {"t": 5, "d": [{"k": "Foo", "v": "first"}, {"k": "foo", "v": "last"}]}
    folded = {"t": 2, "d": [{"k": "foo", "v": "folded"}]}
    matrix = {"t": 2, "d": [{"k": "child", "v": exact},
                            {"k": "items", "v": {"t": 1, "a": [exact, folded]}}]}
    yield ("typed-dictionary", [
        step(1, "read", r"""set -eu
test "$BRANCH" = first
test "$KEYS" = 'first/last/true'
test "$PROJECTION" = 'first,folded'
test "$UPPER" = folded
test "$ROUNDTRIP" = '{
  "Foo": "first",
  "foo": "last"
}'
printf '%s\n' "$PROJECTION" > parity.txt""", env={
            "BRANCH": expression("case(true, (matrix.child || vars), vars).Foo"),
            "KEYS": expression("format('{0}/{1}/{2}', matrix.CHILD.Foo, matrix.child.foo, matrix.child.FOO == null)"),
            "PROJECTION": expression("join(matrix.items.*.Foo, ',')"),
            "UPPER": expression("join(matrix.items.*.FOO, ',')"),
            "ROUNDTRIP": expression("toJSON(matrix.child)"),
        }),
    ], {"contextData": {
        "github": {"t": 2, "d": [{"k": "repository", "v": "acme/demo"}]},
        "matrix": matrix,
        "vars": {"t": 2, "d": []},
    }}, "succeeded", "first,folded\n")
    command_files = ["env", "path", "output", "state", "step_summary", "artifacts", "artifacts_list"]
    checks = [f'test "$GITHUB_{key.upper()}" = "{{{index}}}" && test -f "{{{index}}}" || exit 3'
              for index, key in enumerate(command_files)]
    checks.extend(['test ! -e last-path || test "$GITHUB_OUTPUT" != "$(cat last-path)"',
                   'echo "$GITHUB_OUTPUT" > last-path', 'echo current >> parity.txt'])
    script = expression("format('" + "\n".join(checks) + "', " +
                        ", ".join(f"github.{key}" for key in command_files) + ")")
    yield ("file-command-context", [step(1, "first", script), step(2, "again", script)],
           {}, "succeeded", "current\ncurrent\n")
    yield ("runner-context", [
        step(1, "runner", r"""set -eu
test "$RUNNER_TEMP" = "$TEMP_FROM_CONTEXT" && test -d "$RUNNER_TEMP"
test "$RUNNER_WORKSPACE" = "$WORK_FROM_CONTEXT"
test "$RUNNER_WORKSPACE" = "$(dirname "$GITHUB_WORKSPACE")"
test "$RUNNER_TOOL_CACHE" = "$TOOLS_FROM_CONTEXT"
test "$RUNNER_TOOL_CACHE" = "$(dirname "$RUNNER_WORKSPACE")/_tool"
test -d "$RUNNER_TOOL_CACHE"
test "$RUNNER_ENVIRONMENT" = "$ENVIRONMENT_FROM_CONTEXT"
test -z "${ACTIONS_RUNTIME_TOKEN-}${ACTIONS_CACHE_SERVICE_V2-}"
printf '%s/%s/%s\n' "$RUNNER_OS" "$RUNNER_ARCH" "$RUNNER_ENVIRONMENT" > parity.txt
""", env={"TEMP_FROM_CONTEXT": expression("runner.temp"), "WORK_FROM_CONTEXT": expression("runner.workspace"),
          "TOOLS_FROM_CONTEXT": expression("runner.tool_cache"), "ENVIRONMENT_FROM_CONTEXT": expression("runner.environment")}),
    ], {"variables": {"system.runnerEnvironment": {"value": "self-hosted"}}}, "succeeded", "Linux/X64/self-hosted\n")
    yield ("github-context", [
        step(1, "metadata", r"""set -eu
test "$GITHUB_ACTION" = "__run_2"
test "$GITHUB_ACTION" = "$ACTION_FROM_CONTEXT"
test "$GITHUB_JOB" = "$JOB_FROM_CONTEXT"
test "$GITHUB_SERVER_URL" = "$EXPECTED_SERVER"
test "$GITHUB_API_URL" = "$GITHUB_SERVER_URL/api/v3"
test "$GITHUB_GRAPHQL_URL" = "$GITHUB_SERVER_URL/api/graphql"
test "$API_FROM_CONTEXT" = "$GITHUB_API_URL"
printf '%s/%s\n' "$GITHUB_JOB" "$GITHUB_REPOSITORY" > parity.txt
""", env={"JOB_FROM_CONTEXT": expression("github.job"), "API_FROM_CONTEXT": expression("github.api_url"),
          "ACTION_FROM_CONTEXT": expression("github.action")}) | {"name": "__run_2"},
    ], {"variables": {"system.github.job": {"value": "private-build"}}}, "succeeded", "private-build/acme/demo\n")
    yield ("supplied-github-context", [
        step(1, "metadata", r"""set -eu
test "$GITHUB_JOB" = "$JOB_FROM_CONTEXT"
test "$GITHUB_SERVER_URL" = "https://github.com"
test "$GITHUB_API_URL" = "https://api.github.com"
test "$GITHUB_GRAPHQL_URL" = "https://api.github.com/graphql"
test -f "$GITHUB_EVENT_PATH"
test -z "$EVENT_PATH"
python3 -c 'import json, os; assert json.load(open(os.environ["GITHUB_EVENT_PATH"]))["action"] == "opened"'
printf '%s/%s\n' "$GITHUB_JOB" "$GITHUB_REPOSITORY" > parity.txt
echo changed > "$GITHUB_EVENT_PATH"
""", env={"JOB_FROM_CONTEXT": expression("github.job"), "EVENT_PATH": expression("github.event_path")}),
        step(2, "read-event", r"""set -eu
python3 -c 'import json, os; assert json.load(open(os.environ["GITHUB_EVENT_PATH"]))["action"] == "opened"'
"""),
    ], {"variables": {"system.github.job": {"value": "fallback"}},
        "contextData": {"github": {"t": 2, "d": [
            {"k": "repository", "v": "acme/demo"}, {"k": "job", "v": "supplied"},
            {"k": "server_url", "v": "https://github.com"}, {"k": "api_url", "v": "https://api.github.com"},
            {"k": "graphql_url", "v": "https://api.github.com/graphql"},
            {"k": "event", "v": {"t": 2, "d": [{"k": "action", "v": "opened"}]}},
        ]}}}, "succeeded", "supplied/acme/demo\n")
    yield ("github-credential-output", [
        step(1, "encoded", r"""set -eu
test -n "$SYNTHETIC_TOKEN"
test -z "${GITHUB_TOKEN-}"
printf 'credential=%s\n' "$(printf 'x-access-token:%s' "$SYNTHETIC_TOKEN" | base64 -w0)" >> "$GITHUB_OUTPUT"
echo masked > parity.txt
""", env={"SYNTHETIC_TOKEN": expression("github.token")}),
    ], {"variables": {"system.github.token": {"value": "local-fixture-only", "isSecret": True}},
        "jobOutputs": mapping(credential=expression("steps.encoded.outputs.credential"))}, "succeeded", "masked\n")
    yield ("masked-deployment", [
        step(1, "url", r"""set -eu
echo "endpoint=https://example.test/$PRIVATE_PATH" >> "$GITHUB_OUTPUT"
echo done > parity.txt
""", env={"PRIVATE_PATH": expression("secrets.DEPLOYMENT_PATH")}),
    ], {"variables": {"DEPLOYMENT_PATH": {"value": "local-only-private-subpath", "isSecret": True}},
        "actionsEnvironment": {"name": "preview", "url": expression("steps.url.outputs.endpoint")}},
        "succeeded", "done\n")
    yield ("failure-and-cleanup", [
        step(1, "bad", "exit 19"),
        step(2, "skipped", "echo unexpected >> parity.txt"),
        step(3, "handler", "echo failed >> parity.txt", condition="failure()"),
        step(4, "cleanup", "echo cleanup >> parity.txt", condition="always()"),
    ], {}, "failed", "failed\ncleanup\n")
    yield ("continue-on-error", [
        step(1, "soft", "exit 23", continueOnError=True),
        step(2, "after", "echo \"$OUTCOME/$CONCLUSION\" >> parity.txt", env={
            "OUTCOME": expression("steps.soft.outcome"), "CONCLUSION": expression("steps.soft.conclusion"),
        }),
    ], {}, "succeeded", "failure/success\n")
    yield pilot_routing()
    yield ("expressions", [
        step(1, "values", """printf '%s\\n' "$CASE" "$NUMBER" "$ITEMS" "$LEXER" "$FIELDS" "$IDENTITY" "$LAZY" "$ESCAPES" "$EXPONENT" "$PRECISE" > parity.txt""", env={
            "CASE": expression("contains('CAFÉ', 'fé') && startsWith('Ångström', 'å') && 'Σ' == 'σ'"),
            "NUMBER": expression("format('{0}', fromJSON('1.0'))"),
            "ITEMS": expression("""join(fromJSON('[{"x":"a"},{"x":"b"}]')[*].x, ':')"""),
            "LEXER": expression("+1\u00a0== 01 && (true).missing == null && '0x+1' != 1"),
            # The last exact Key replaces the first in place. The surviving
            # lowercase key then wins when populating the expression context.
            "FIELDS": expression("""join(fromJSON('[{"Key":1,"end":3,"key":2,"Key":4}]')[0].*, ',')"""),
            "IDENTITY": expression("(true && github) == github && fromJSON('{}') != fromJSON('{}')"),
            "LAZY": expression("github.absent[fromJSON('bad')] == null"),
            "ESCAPES": expression(r"""toJSON(fromJSON('{"\u0085":"\u2028\u2029"}'))"""),
            "EXPONENT": expression("1e-5"),
            "PRECISE": expression("toJSON(1.2345678901234567)"),
        }),
    ], {}, "succeeded", 'true\n1\na:b\ntrue\n2,3\ntrue\ntrue\n{\n  "\\u0085": "\\u2028\\u2029"\n}\n1E-05\n1.23456789012346\n')
    yield ("expression-functions", [
        # Invalid JSON makes accidental evaluation of any unused argument observable.
        step(1, "branches", """printf '%s\\n' "$PICKED" "$FALLBACK" "$BOOL" "$FIELD" "$TAIL" > parity.txt""", env={
            "PICKED": expression("case(false, fromJSON('bad'), 2 > 1, 'first', true, 'second', fromJSON('bad'))"),
            "FALLBACK": expression("case(false, 'first', false, 'second', 'last')"),
            "BOOL": expression("CaSe(true, false, true)"),
            "FIELD": expression("""case(true, fromJSON('{"answer":42}'), null).answer"""),
            "TAIL": expression("case(true, 'done', fromJSON('bad'), 'unreachable', 'default')"),
        }),
        step(2, "arguments", """printf '%s\\n' "$FORMAT" "$JOIN" "$EMPTY" "$JSON" >> parity.txt""", env={
            "FORMAT": expression("format('{1} {1}', fromJSON('bad'), 42, fromJSON('bad'))"),
            "JOIN": expression("join(fromJSON('[1]'), fromJSON('bad'))"),
            "EMPTY": expression("contains(fromJSON('[]'), fromJSON('bad')) || "
                                "startsWith(fromJSON('{}'), fromJSON('bad')) || endsWith(fromJSON('[]'), fromJSON('bad'))"),
            "JSON": expression("""toJSON(fromJSON('{"k":[1.00,"x",false,null,{},[]],"ok":true}'))"""),
        }),
    ], {}, "succeeded", "first\nlast\nfalse\n42\ndone\n42 42\n1\nfalse\n"
        '{\n  "k": [\n    1,\n    "x",\n    false,\n    null,\n    {},\n    []\n  ],\n  "ok": true\n}\n')
    node = """mkdir -p .parity-node
cat >.parity-node/action.yml <<'YAML'
name: lifecycle
description: Purpose-built local action
inputs:
  greeting:
    description: Message
runs:
  using: node24
  main: main.js
  post: post.js
YAML
cat >.parity-node/main.js <<'JS'
const fs = require('node:fs')
fs.appendFileSync('parity.txt', process.env.INPUT_GREETING + '\\n')
fs.appendFileSync(process.env.GITHUB_OUTPUT, 'answer=ok\\n')
fs.appendFileSync(process.env.GITHUB_STATE, 'answer=post\\n')
JS
cat >.parity-node/post.js <<'JS'
require('node:fs').appendFileSync('parity.txt', process.env.STATE_answer + '\\n')
JS
"""
    yield from flow_cases()
    yield from post_cases(node)
    # A successful script never evaluates continue-on-error. A bad environment
    # or condition fails only that step, preserving later cleanup and post state.
    yield ("expression-failure-cleanup", [
        step(1, "setup", node, continueOnError=expression("case('invalid', true, false)")),
        action(2, "node", "./.parity-node"),
        step(3, "bad_env", "echo unexpected >> parity.txt", continueOnError=True,
             env={"INVALID": expression("case(1, 'true', 'false')")}),
        step(4, "bad_condition", "echo unexpected >> parity.txt",
             condition="always() && case('true', true, false)"),
        step(5, "failed", 'echo "$FIRST/$SECOND" >> parity.txt', condition="failure()", env={
            "FIRST": expression("steps.bad_env.conclusion"), "SECOND": expression("steps.bad_condition.outcome")}),
        step(6, "finally", "echo cleanup >> parity.txt", condition="always()"),
    ], {}, "failed", "hello\nfailure/failure\ncleanup\npost\n")
    yield ("local-node-action", [
        step(1, "setup", node), action(2, "node", "./.parity-node"),
        step(3, "read", "echo \"$ANSWER\" >> parity.txt", env={"ANSWER": expression("steps.node.outputs.answer")}),
    ], {}, "succeeded", "hello\nok\npost\n")


    nested = node + """
mkdir .parity-node/nested
sed 's#main: main.js#main: ../main.js#; s#post: post.js#post: ../post.js#' .parity-node/action.yml > .parity-node/nested/action.yml
"""
    yield ("nested-node-action", [
        step(1, "setup", nested), action(2, "nested", "./.parity-node/nested"),
    ], {}, "succeeded", "hello\npost\n")

    background_node = node.replace("const fs = require('node:fs')", """const fs = require('node:fs')
fs.writeFileSync('started', '')
for (let i = 0; i < 500 && !fs.existsSync('release'); i++) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10)
}
if (!fs.existsSync('release')) process.exit(7)""")
    yield ("background-node-action", [
        step(1, "setup", background_node),
        {**action(2, "node", "./.parity-node"), "background": True},
        step(3, "release", 'for i in {1..500}; do test -f started && break; sleep 0.01; done\ntest -f started\ntouch release'),
        control(4, "join", "wait", ["node"]),
        step(5, "read", 'echo "$ANSWER" >> parity.txt', env={"ANSWER": expression("steps.node.outputs.answer")}),
    ], {}, "succeeded", "hello\nok\npost\n")

    cache = node.replace("const fs = require('node:fs')", """const fs = require('node:fs')
fs.writeFileSync('parity.txt', [process.env.ACTIONS_CACHE_SERVICE_V2, process.env.ACTIONS_CACHE_MODE,
    process.env.ACTIONS_ORCHESTRATION_ID, process.env.RUNNER_DEBUG].join('/') + '\\n')""")
    yield ("action-service-flags", [
        step(1, "setup", cache), action(2, "node", "./.parity-node"),
        step(3, "check", 'test -z "${ACTIONS_CACHE_MODE-}${ACTIONS_CACHE_SERVICE_V2-}" && test "$ACTIONS_ORCHESTRATION_ID" = fixture-run'),
    ], {"variables": {
        "actions_uses_cache_service_v2": {"value": "true"},
        "actions_cache_mode": {"value": "readonly"},
        "actions_set_orchestration_id_env_for_actions": {"value": "true"},
        "system.orchestrationId": {"value": "fixture-run"},
        "ACTIONS_STEP_DEBUG": {"value": "true"},
    }}, "succeeded", "True/readonly/fixture-run/1\nhello\npost\n")
    yield ("action-service-boolean-types", [
        step(1, "setup", cache), action(2, "node", "./.parity-node"),
        step(3, "check", 'test -z "${ACTIONS_ORCHESTRATION_ID-}${RUNNER_DEBUG-}"'),
    ], {"variables": {
        "actions_uses_cache_service_v2": {"value": "1"},
        "actions_set_orchestration_id_env_for_actions": {"value": "$true"},
        "system.orchestrationId": {"value": "fixture-run"},
        "ACTIONS_STEP_DEBUG": {"value": "1"},
    }}, "succeeded", "///\nhello\npost\n")
    yield ("hash-files", [
        step(1, "fixtures", "mkdir -p fixtures; printf 'hello' > fixtures/data.txt; echo skip > fixtures/skip.txt"),
        step(2, "digest", "printf '%s\\n%s\\n' \"$HASH\" \"$EMPTY\" > parity.txt", env={
            "HASH": expression("hashFiles('fixtures/*.txt', '!fixtures/skip.txt')"),
            "EMPTY": expression("hashFiles('missing/**')"),
        }),
    ], {}, "succeeded", hashlib.sha256(hashlib.sha256(b"hello").digest()).hexdigest() + "\n\n")
    defaults = step(2, "defaults", "printf '%s\\n' \"$VALUE\" > ../parity.txt")
    defaults["inputs"]["map"] = [field for field in defaults["inputs"]["map"] if field["key"] != "shell"]
    yield ("defaults-and-environment", [
        {**step(1, "prepare", "mkdir -p work"), "inputs": mapping(script="mkdir -p work", shell="bash", workingDirectory=".")},
        defaults,
    ], {"defaults": [mapping(run=mapping(shell="sh", **{"working-directory": "work"}))],
        "environmentVariables": [mapping(VALUE="from job")]},
        "succeeded", "from job\n")
    # Handler.cs:205-232 consults Variables only when the path list is nonempty.
    # Shell lookup follows WhichUtil and the runner process PATH independently.
    additions = r"""test "$PATH" = /bin:/usr/bin
mkdir -p "$PWD/tools"
printf '#!/bin/sh\nexec /bin/sh "$1"\n' > tools/job-shell
chmod +x tools/job-shell
printf '%s\n' "$PWD/tools" >> "$GITHUB_PATH"
echo 'PATH=/file-path' >> "$GITHUB_ENV"
"""
    for name, base, expected in [
        ("job-path-priority", "/job-path", "tools:/job-path"),
        ("empty-job-path", "", "tools"),
    ]:
        yield (name, [
            step(1, "prepare", additions, env={"PATH": "/bin:/usr/bin"}),
            step(2, "custom", 'printf "%s\\n" "${PATH#"$PWD"/}" > parity.txt',
                 env={"PATH": "/step-path"}, shell="job-shell {0}"),
            step(3, "process", 'printf "%s\\n" "${PATH#"$PWD"/}" >> parity.txt'),
        ], {"variables": {"PaTh": {"value": base}}}, "succeeded", (expected + "\n") * 2)

    yield ("path-prefix-boundaries", [
        step(1, "prepare", "printf '/one\\n/Two\\n' >> \"$GITHUB_PATH\""),
        *[step(i, f"probe{i}", 'echo "$PATH" >> parity.txt', env={"PATH": base})
          for i, base in enumerate(("/Two:/one:/tail", "/Two:/one", "/two:/one:/tail",
                                    "/Two:/one-more", ""), start=2)],
    ], {}, "succeeded", "/Two:/one:/tail\n/Two:/one:/Two:/one\n/Two:/one:/two:/one:/tail\n"
        "/Two:/one:/Two:/one-more\n/Two:/one\n")

    yield ("shell-environment-precedence", [
        step(1, "publish", """printf '%s/%s\\n' "$VALUE" "$KEEP" > parity.txt
echo 'VALUE=file' >> "$GITHUB_ENV"
echo 'answer=from-step' >> "$GITHUB_OUTPUT"
""", env={"VALUE": "step"}),
        step(2, "read", 'echo "$VALUE/$KEEP/$ANSWER" >> parity.txt',
             env={"ANSWER": expression("steps.publish.outputs.answer")}),
    ], {"environmentVariables": [mapping(VALUE="job", KEEP="job")],
        "jobOutputs": mapping(answer=expression("steps.publish.outputs.answer"))},
        "succeeded", "step/job\nfile/job/from-step\n")

    setup = """mkdir -p .env-node
cat > .env-node/action.yml <<'YAML'
name: environment
description: Pass outputs and updates to the next step
runs:
  using: node24
  main: main.js
YAML
cat > .env-node/main.js <<'JS'
const fs = require('node:fs')
const {VALUE, GITHUB_ENV, GITHUB_OUTPUT} = process.env
fs.writeFileSync('parity.txt', VALUE + '\\n')
fs.appendFileSync(GITHUB_ENV, 'VALUE=' + VALUE + '-file\\n')
fs.appendFileSync(GITHUB_OUTPUT, 'answer=' + VALUE + '\\n')
JS
"""
    yield ("node-environment-precedence", [
        step(1, "setup", setup),
        {**action(2, "node", "./.env-node"), "environment": mapping(VALUE="node-step"), "inputs": mapping()},
        step(3, "read", 'echo "$VALUE/$ANSWER" >> parity.txt',
             env={"ANSWER": expression("steps.node.outputs.answer")}),
    ], {"environmentVariables": [mapping(VALUE="job")],
        "jobOutputs": mapping(answer=expression("steps.node.outputs.answer"))},
        "succeeded", "node-step\nnode-step-file/node-step\n")

    inherited = 'test -z "$BASH_VERSION" && echo inherited > ../parity.txt'
    overridden = 'test -n "$BASH_VERSION" && echo override >> ../parity.txt'
    yield ("shell-and-directory-overrides", [
        {**step(1, "prepare", ""), "inputs": mapping(
            script="mkdir default-dir explicit-dir", workingDirectory=".", shell="bash")},
        {**step(2, "inherit", ""), "inputs": mapping(
            script='test "$PWD" = "$GITHUB_WORKSPACE/default-dir" && ' + inherited)},
        {**step(3, "override", ""), "inputs": mapping(
            script='test "$PWD" = "$GITHUB_WORKSPACE/explicit-dir" && ' + overridden,
            workingDirectory="explicit-dir", shell="bash")},
    ], {"defaults": [mapping(run=mapping(shell="sh", **{"working-directory": "default-dir"}))]},
        "succeeded", "inherited\noverride\n")
    yield ("annotations-and-environment-url", [
        step(1, "annotate", """echo '::warning file=tool.py,line=21,col=4,title=Review::one%0Atwo'
echo 'url=https://example.test/deployed' >> "$GITHUB_OUTPUT"
echo annotated > parity.txt"""),
    ], {"actionsEnvironment": {"name": "parity", "url": expression("steps.annotate.outputs.url")}},
        "succeeded", "annotated\n")
    composite = """mkdir -p .parity-composite
cat >.parity-composite/action.yml <<'YAML'
name: Test composite
description: Check nested steps and the output contract
inputs:
  greeting:
    description: Test message
outputs:
  answer:
    description: Nested output
    value: ${{ steps.emit.outputs.answer }}
runs:
  using: composite
  steps:
    - id: emit
      shell: bash
      env:
        MESSAGE: ${{ inputs.greeting }}
      run: |
        echo "answer=$MESSAGE" >> "$GITHUB_OUTPUT"
YAML
"""
    yield ("composite-outputs", [
        step(1, "setup", composite), action(2, "nested", "./.parity-composite"),
        step(3, "read", "echo \"$VALUE\" > parity.txt", env={"VALUE": expression("steps.nested.outputs.answer")}),
    ], {}, "succeeded", "hello\n")
    folded = """mkdir -p .parity-folded
cat >.parity-folded/action.yml <<'YAML'
---
name: Folded strings
description: Read a folded default, environment and output
inputs:
  greeting:
    description: Greeting
  subject:
    description: Subject
    default: >-
      wide
      world
outputs:
  answer:
    description: Nested output
    value: >-
      ${{ steps.emit.outputs.answer }}
runs:
  using: composite
  steps:
    - id: emit
      shell: bash
      env:
        MESSAGE: >-
          ${{ inputs.greeting }}
          ${{ inputs.subject }}
      run: >-
        echo "answer=$MESSAGE"
        >> "$GITHUB_OUTPUT"
...
YAML
"""
    yield ("folded-composite", [
        step(1, "setup", folded), action(2, "nested", "./.parity-folded"),
        step(3, "read", "echo \"$VALUE\" > parity.txt", env={"VALUE": expression("steps.nested.outputs.answer")}),
    ], {}, "succeeded", "hello wide world\n")


    yield ("identity-disabled", [
        step(1, "no_token", 'test -z "${ACTIONS_ID_TOKEN_REQUEST_URL-}"\n'
             'test -z "${ACTIONS_ID_TOKEN_REQUEST_TOKEN-}"\necho private > parity.txt'),
    ], {}, "succeeded", "private\n")

    ranged = """echo '::notice file=src/test.py,line=3,endLine=5,col=2,endColumn=6,title=Info::range'
echo '::warning file=src/test.py,endLine=7,endColumn=20::end only'
echo '::warning file=src/test.py,line=5,endLine=4::reverse lines'
echo '::warning file=src/test.py,line=1,col=8,endColumn=5::reverse columns'
echo '::warning file=src/test.py,col=3::no line'
echo '::warning file=src/test.py,line=1,col=2,endColumn=4::one line'
echo '::warning file=src/test.py,line=01,endLine=1,col=7::different spelling'
echo '::notice file=src/test.py,line=-2,endLine=-1::signed lines'
echo '::warning file=src/test.py,line=2147483648,col=7::outside Int32'
echo '::notice file= ,message=from properties::'
echo '::warning file=src/test.py::'
echo "ranges" > parity.txt"""
    yield ("annotation-ranges", [
        step(1, "ranges", ranged),
    ], {"variables": {"DistributedTask.EnhancedAnnotations": {"value": "true"}}}, "succeeded", "ranges\n")

    identity = r"""set -eu
test -z "${ACTIONS_RUNTIME_TOKEN-}"
python3 - <<'PY'
import json
import os
import urllib.request

url = os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"] + "&audience=fixture-shell"
headers = {"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]}
with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=5) as response:
    assert json.load(response)["value"] == "issued-for-fixture-shell"
PY
echo shell > parity.txt
mkdir .parity-identity
cat >.parity-identity/action.yml <<'YAML'
name: Identity check
description: Request a synthetic job identity from the loopback provider
runs:
  using: node24
  main: main.js
YAML
cat >.parity-identity/main.js <<'JS'
const fs = require("node:fs")
const url = process.env.ACTIONS_ID_TOKEN_REQUEST_URL + "&audience=fixture-action"
const token = process.env.ACTIONS_ID_TOKEN_REQUEST_TOKEN
fetch(url, {headers: {Authorization: "Bearer " + token}, signal: AbortSignal.timeout(5000)})
    .then(response => response.json())
    .then(({value}) => {
        if (value !== "issued-for-fixture-action") process.exit(2)
        console.log("::add-mask::" + value)
        console.log("::notice::identity " + value)
        fs.appendFileSync("parity.txt", "action\n")
    })
    .catch(() => process.exit(1))
JS
"""
    yield ("identity-request", [
        step(1, "prepare", identity),
        {**action(2, "identity", "./.parity-identity"), "inputs": mapping()},
    ], {}, "succeeded", "shell\naction\n")

    mounted_steps = [
        step(1, "mounted", """
test "${ACTIONS_RUNNER_INPUT_JITCONFIG+set}" != set
test "$RUNNER_NAME" = offline-benchmark
test "$FROM_START_HOOK" = ready
printf 'step\\n' >> parity.txt
"""),
    ]
    yield ("mounted-jit-hooks", mounted_steps, {}, "succeeded", "start\nstep\ncomplete\n")
    yield ("mounted-jit-mixed-settings", mounted_steps, {}, "succeeded", "start\nstep\ncomplete\n")
    yield ("mounted-jit-string-settings", mounted_steps, {}, "succeeded", "start\nstep\ncomplete\n")
    yield ("encoded-jit-string-settings", [
        step(1, "string-settings", "test \"$RUNNER_NAME\" = offline-benchmark && echo jit > parity.txt"),
    ], {}, "succeeded", "jit\n")
    yield ("mounted-jit-start-failure", mounted_steps, {}, "failed", "complete\n")
    yield ("mounted-jit-complete-failure", mounted_steps, {}, "failed", "start\nstep\n")
    yield from matcher_cases()
    yield from command_cases()
    yield from background_cases()


def flow_cases():
    node = r"""mkdir -p .flow
cat >.flow/main.js <<'JS'
require('node:fs').appendFileSync('parity.txt', process.env.INPUT_GREETING + '\n')
require('node:fs').appendFileSync(process.env.GITHUB_OUTPUT, 'answer=' + process.env.INPUT_GREETING + '\n')
JS
"""
    def install(manifest):
        return node + "cat >.flow/action.yml <<'YAML'\nname: flow\n" + manifest + "\nYAML\n"

    # A block scalar can be the first property of a compact sequence mapping.
    # The following shell and env keys are siblings, outside the script.
    first_run = r"""runs:
  using: composite
  steps:
    - run: |
        set -euo pipefail
        echo "$MESSAGE" >> parity.txt
      shell: bash
      env:
        MESSAGE: first
    -  run: >2-
         echo second
         >> parity.txt
       shell: bash"""
    yield ("composite-first-run", [
        step(1, "setup", install(first_run)),
        action(2, "nested", "./.flow") | {"inputs": mapping()},
    ], {}, "succeeded", "first\nsecond\n")
    yield ("node-null-default", [
        step(1, "setup", install("""inputs:
  greeting:
    description: Message
    default: null
runs:
  using: node24
  main: main.js""")),
        action(2, "node", "./.flow") | {"inputs": mapping()},
    ], {}, "succeeded", "\n")
    yield ("flow-node", [
        step(1, "setup", install("""inputs:
  greeting:
    description: Message
runs: { using: NoDe20, main: main.js }""")),
        action(2, "node", "./.flow"),
    ], {}, "succeeded", "hello\n")
    yield ("flow-default", [
        step(1, "setup", install("""inputs: { greeting: { description: "word: colon, comma", required: false, default: "default: a,b" } }
runs:
  using: node24
  main: main.js""")),
        action(2, "node", "./.flow") | {"inputs": mapping()},
    ], {}, "succeeded", "default: a,b\n")
    child = """mkdir .child
cp .flow/main.js .child/
cat >.child/action.yml <<'YAML'
name: child
inputs:
  greeting:
    description: Message
runs:
  using: node24
  main: main.js
YAML
"""
    nested = r"""inputs:
  greeting:
    description: Greeting
runs:
  using: composite
  steps: [
    { id: relay, uses: ./.child, with: { greeting: '${{ inputs.greeting }}: hello, there' } },
    { shell: bash, env: { MESSAGE: '${{ steps.relay.outputs.answer }}' }, run: 'echo "$MESSAGE" >> parity.txt' }
  ]"""
    yield ("flow-composite", [
        step(1, "setup", install(nested) + child),
        action(2, "nested", "./.flow"),
    ], {}, "succeeded", "hello: hello, there\nhello: hello, there\n")
    outputs = r"""outputs: { answer: { description: "answer: 1, 2", value: '${{ steps.emit.outputs.answer }}' } }
runs:
  using: composite
  steps:
    - id: emit
      shell: bash
      run: 'echo "answer=1, 2" >> "$GITHUB_OUTPUT"'"""
    yield ("flow-outputs", [
        step(1, "setup", install(outputs)),
        action(2, "nested", "./.flow") | {"inputs": mapping()},
        step(3, "check", 'echo "$ANSWER" > parity.txt', env={"ANSWER": expression("steps.nested.outputs.answer")}),
    ], {"jobOutputs": mapping(answer=expression("steps.nested.outputs.answer"))}, "succeeded", "1, 2\n")


def post_cases(node):
    # The listener registers the cleanup during the main step, then evaluates
    # its condition after the rest of the job, including continue-on-error.
    failing = node + "\necho 'process.exit(7)' >>.parity-node/post.js\n"
    skipped = node + "\necho '  post-if: failure()' >>.parity-node/action.yml\n"
    wrapper = """
mkdir .post-wrapper
cat > .post-wrapper/action.yml <<'YAML'
name: post wrapper
inputs:
  greeting:
    description: message
runs:
  using: composite
  steps:
    - uses: ./.parity-node
      with:
        greeting: hello
YAML
"""
    for name, prepare, path, allow_error, expected, trace in [
            ("failed-post", failing, "./.parity-node", False, "failed", "hello\nafter\npost\n"),
            ("continued-post", failing, "./.parity-node", True, "succeeded", "hello\nafter\npost\n"),
            ("deferred-post", failing, "./.parity-node", expression("steps.after.conclusion == 'success'"),
             "succeeded", "hello\nafter\npost\n"),
            ("skipped-post", skipped, "./.parity-node", False, "succeeded", "hello\nafter\n"),
            ("continued-composite-post", failing + wrapper, "./.post-wrapper", True,
             "succeeded", "hello\nafter\npost\n")]:
        yield (name, [
            step(1, "setup", prepare),
            {**action(2, "with-post", path), "continueOnError": allow_error},
            step(3, "after", "echo after >> parity.txt"),
        ], {}, expected, trace)

    invalid_post = node + """
cp -R .parity-node .bad-if
echo "  post-if: case(1, true, false)" >> .bad-if/action.yml
"""
    yield ("post-condition", [
        step(1, "setup", invalid_post),
        action(2, "first", "./.parity-node"),
        action(3, "bad", "./.bad-if"),
    ], {}, "failed", "hello\nhello\npost\n")

    two = wrapper.replace("YAML\n", """    - uses: ./.parity-node
      with:
        greeting: second
YAML
""")
    repeated = node.replace("'answer=post\\n'", "'answer=' + process.env.INPUT_GREETING + '\\n'")
    yield ("multiple-composite-posts", [
        step(1, "setup", repeated + two),
        action(2, "with-post", "./.post-wrapper"),
        step(3, "after", "echo after >> parity.txt"),
    ], {}, "succeeded", "hello\nsecond\nafter\nsecond\nhello\n")
    yield ("continued-embedded-post", [
        step(1, "setup", failing + wrapper.replace("      with:", "      continue-on-error: true\n      with:")),
        action(2, "with-post", "./.post-wrapper"),
        step(3, "after", "echo after >> parity.txt"),
    ], {}, "succeeded", "hello\nafter\npost\n")
    # Post actions evaluate continuation in the sibling main scope. This
    # condition cannot succeed at the time the post is registered.
    late_rule = wrapper.replace("      with:", """      continue-on-error: ${{ steps.later.conclusion == 'success' }}
      with:""").replace("\nYAML\n", """
    - id: later
      shell: bash
      run: echo later >> parity.txt
YAML
""")
    yield ("deferred-embedded-post", [
        step(1, "setup", failing + late_rule),
        action(2, "with-post", "./.post-wrapper"),
        step(3, "after", "echo after >> parity.txt"),
    ], {}, "succeeded", "hello\nlater\nafter\npost\n")
    # Loading a composite reserves its local post even if the embedded
    # step is skipped. The next top-level script must not inherit it.
    yield ("skipped-local-composite", [
        step(1, "setup", node + wrapper.replace("      with:", "      if: 'false'\n      with:")),
        action(2, "parent", "./.post-wrapper"),
        step(3, "after", "echo after >> parity.txt"),
    ], {}, "succeeded", "after\n")
    yield ("failed-node-with-post", [
        step(1, "setup", node + "\necho 'process.exit(8)' >>.parity-node/main.js\n"),
        action(2, "with-post", "./.parity-node"),
        step(3, "after", "echo unexpected >> parity.txt"),
    ], {}, "failed", "hello\npost\n")


def matcher_cases():
    matcher = {
        "problemMatcher": [{
            "owner": "runner-fixture-matcher",
            "pattern": [{
                "regexp": r"^(.+):(\d+):(\d+): (warning|error) ([A-Z][0-9]+): (.*)$",
                "file": 1,
                "line": 2,
                "column": 3,
                "severity": 4,
                "code": 5,
                "message": 6,
            }],
        }],
    }
    matcher_json = json.dumps(matcher, indent=2)
    prepare = f'''set -eu
mkdir -p "$GITHUB_WORKSPACE/src"
mkdir -p "$GITHUB_WORKSPACE/.git"
cat > "$GITHUB_WORKSPACE/.git/config" <<'GIT_CONFIG'
[remote "origin"]
    url = https://github.com/acme/demo
GIT_CONFIG
for name in warning error removed; do
  printf 'fixture\\n%.0s' {{1..40}} > "$GITHUB_WORKSPACE/src/$name.py"
done
'''
    setup = prepare + f'''cat > "$GITHUB_WORKSPACE/matcher.json" <<'MATCHER_JSON'
{matcher_json}
MATCHER_JSON
echo "::add-matcher::$GITHUB_WORKSPACE/matcher.json"
echo '::add-mask::fixture-secret'
echo "$GITHUB_WORKSPACE/src/warning.py:17:8: warning W123: warning fixture-secret"
echo 'this line is just noise and has no source location'
'''
    persistent_and_remove = '''set -eu
echo "$GITHUB_WORKSPACE/src/error.py:23:5: error E456: error fixture-secret"
echo '::remove-matcher owner=runner-fixture-matcher::'
'''
    removed = "echo 'src/removed.py:31:2: error X999: matcher was removed'\n"
    steps = [
        step(1, "matcher-setup", setup),
        step(2, "matcher-persistence-and-remove", persistent_and_remove),
        step(3, "matcher-removed", removed),
    ]
    context = {"github": {"t": 2, "d": [
        {"k": "repository", "v": "acme/demo"},
        {"k": "server_url", "v": "https://github.com"},
    ]}}
    yield "problem-matchers", steps, {"contextData": context}, "succeeded", None
    multiline = {"problemMatcher": [{
        "owner": "compiler",
        "severity": "warning",
        "pattern": [{"regexp": r"^unit (.+)$", "file": 1},
                    {"regexp": r"^row (\d+) (.+)$", "line": 1, "message": 2, "loop": True}],
    }]}
    # The current OutputManager sees two successive prepend events.
    # The next one loads this group in the original file order.
    group = {"problemMatcher": [
        {"owner": owner, "severity": severity,
         "pattern": [{"regexp": r"^same (.+):([^:]+):([^:]+):(.+)$",
                      "file": 1, "line": 2, "column": 3, "message": 4}]}
        for owner, severity in (("first", "warning"), ("second", "notice"))
    ]}
    second = f"""cat > multiline.json <<'MATCHER'
{json.dumps(multiline)}
MATCHER
echo '::add-matcher::multiline.json'
echo 'unit src/error.py'
echo 'a non-matching line breaks a partial match'
echo 'row 3 ignored'
echo 'unit src/warning.py'
echo 'row 9 first'
echo 'row 10 second'
printf '\\033[34mrow 11 colored\\033[0m\\n'
echo 'row 12 outside'
cat > group.json <<'MATCHER'
{json.dumps(group)}
MATCHER
echo 'unit src/warning.py'
echo '::add-matcher::group.json'
echo 'row 14 retained'
echo 'miss'
echo '::remove-matcher owner=absent::'
echo 'row 15 trailing miss'
echo 'same src/error.py:+1:17:live'
echo 'unit src/warning.py'
echo '::remove-matcher owner=first::'
echo 'row 16 retained after remove'
echo 'unit src/warning.py'
echo '::add-matcher::group.json'
echo 'row 17 retained after replace'
echo 'unit src/warning.py'
"""
    third = """echo 'row 18 new handler'
echo 'same src/error.py:2147483647:2147483648:fresh'
echo 'same src/error.py:2147483648:+1:invalid'
echo '::remove-matcher::multiline.json'
echo 'unit src/removed.py'
echo 'row 5 removed'
"""
    yield "multiline-matcher", [
        step(1, "prepare-multiline", prepare),
        step(2, "matcher-multiline", second),
        step(3, "matcher-restart", third),
        step(4, "enable-stream-matcher", "echo '::add-matcher::multiline.json'\necho '::add-mask::masked-row'\n"),
        step(5, "matcher-cross-stream", "echo 'unit src/error.py'\necho 'row 21 spurious' >&2\n"),
        step(6, "matcher-independent-streams", """echo 'unit src/warning.py'
echo 'unit src/error.py' >&2
echo 'row 22 stdout masked-row'
echo 'row 23 stderr masked-row' >&2
"""),
    ], {"contextData": context}, "succeeded", None


def check_command_annotations(observed):
    # ActionCommandManager.ValidateLinesAndColumns edits raw spelling before
    # IssueExtensions applies defaults and selects the nonblank issue message.
    step, = [record for record in observed["steps"] if record["name"] == "ranges"]
    common = {"level": "warning", "path": "src/test.py", "stepNumber": 2}
    expected = [
        common | {"message": "range", "level": "notice", "startLine": 3, "endLine": 5, "title": "Info"},
        common | {"message": "end only", "startLine": 7, "endLine": 7, "startColumn": 20, "endColumn": 20},
        common | {"message": "reverse lines"},
        common | {"message": "reverse columns", "startLine": 1, "endLine": 1},
        common | {"message": "no line"},
        common | {"message": "one line", "startLine": 1, "endLine": 1, "startColumn": 2, "endColumn": 4},
        common | {"message": "different spelling", "startLine": 1, "endLine": 1},
        common | {"message": "signed lines", "level": "notice", "startLine": -2, "endLine": -1},
        common | {"message": "outside Int32"},
        {"level": "notice", "message": "from properties", "stepNumber": 2},
    ]
    if step["annotations"] != expected:
        raise AssertionError(f"unexpected command annotations: {step['annotations']!r}")


def check_matcher_annotations(case, observed):
    steps = {record["name"]: record["annotations"] for record in observed["steps"]
             if record["name"].startswith("matcher-")}
    # The matcher consumes code captures, but the official runner drops them
    # when it converts matched issues into workflow annotations.
    expected = {
        "matcher-setup": [{"level": "warning", "message": "warning ***",
                           "path": "src/warning.py", "startLine": 17, "endLine": 17,
                           "startColumn": 8, "endColumn": 8, "stepNumber": 2}],
        "matcher-persistence-and-remove": [{"level": "failure", "message": "error ***",
                                             "path": "src/error.py", "startLine": 23, "endLine": 23,
                                             "startColumn": 5, "endColumn": 5, "stepNumber": 3}],
        "matcher-removed": [],
    }
    if case == "multiline-matcher":
        expected = {"matcher-multiline": [
            {"level": "warning", "message": message, "path": "src/warning.py",
             "startLine": number, "endLine": number, "stepNumber": 3}
            for number, message in [(9, "first"), (10, "second"), (14, "retained")]
        ] + [
            {"level": "notice", "message": "live", "path": "src/error.py", "startColumn": 17,
             "endColumn": 17, "stepNumber": 3},
        ] + [
            {"level": "warning", "message": message, "path": "src/warning.py",
             "startLine": number, "endLine": number, "stepNumber": 3}
            for number, message in [(16, "retained after remove"), (17, "retained after replace")]
        ], "matcher-restart": [
            {"level": "warning", "message": "fresh", "path": "src/error.py",
             "startLine": 2147483647, "endLine": 2147483647, "stepNumber": 4},
            {"level": "warning", "message": "invalid", "path": "src/error.py", "stepNumber": 4},
        ], "matcher-cross-stream": [], "matcher-independent-streams": [
            {"level": "warning", "message": "stdout ***", "path": "src/warning.py",
             "startLine": 22, "endLine": 22, "stepNumber": 7},
            {"level": "warning", "message": "stderr ***", "path": "src/error.py",
             "startLine": 23, "endLine": 23, "stepNumber": 7},
        ]}
        # Two independent output managers can see the writes in either order.
        steps.get("matcher-independent-streams", []).sort(key=lambda issue: issue.get("startLine", 0))
    if steps != expected:
        raise AssertionError(f"matcher annotations differ from expected shape: {steps!r}")


def command_cases():
    yield ("overlapping-masks", [
        step(1, "overlap", """echo '::add-mask::first-mask'
echo '::add-mask::mask-last'
echo '::add-mask::écume'
echo '::warning::got first-mask-last / écumeécume.'
echo done > parity.txt"""),
    ], {}, "succeeded", "done\n")
    yield ("legacy-commands", [
        step(1, "legacy", """echo '##[add-mask]hide%3Bthis%5D'
echo 'prefix ##[set-output name=value;]before%3Bafter%5D'
echo '##[warning file=tool.py;line=17;col=4;title=Review%3Btitle;]hide%3Bthis%5D%0Avisible'
echo '##[stop-commands]hold_token_214'
echo '##[set-output name=value;]ignored'
echo '##[hold_token_214]'"""),
        step(2, "after", 'echo "$VALUE" > parity.txt', env={"VALUE": expression("steps.legacy.outputs.value")}),
    ], {}, "succeeded", "before;after]\n")
    for name, command in [
        ("disabled-set-env", "::set-env name=DISABLED::forbidden"),
        ("disabled-add-path", "::add-path::/disabled"),
        ("invalid-stop-token", "::stop-commands::set-output"),
        ("missing-command-name", "::set-output::ignored"),
        ("legacy-property-space", "##[set-output  name=ignored;]value"),
        ("missing-state-name", "::save-state::ignored"),
        ("invalid-echo", "::echo::neither"),
    ]:
        yield (name, [
            step(1, "command", f"echo '{command}'"),
            step(2, "failure", "echo rejected > parity.txt", condition="failure()"),
        ], {}, "failed", "rejected\n")
    yield ("command-property-boundaries", [
        step(1, "write", """echo '::set-output   =name===modern   ::one'
echo '##[set-output ==name==key=part;]two'
echo '##[set-output name=trailing ]three'"""),
        step(2, "read", 'echo "$FIRST/$SECOND/$THIRD" > parity.txt', env={
            "FIRST": expression("steps.write.outputs.modern"),
            "SECOND": expression("steps.write.outputs['key=part']"),
            "THIRD": expression("steps.write.outputs['trailing ']"),
        }),
    ], {}, "succeeded", "one/two/three\n")
    yield ("command-duplicate-properties", [
        step(1, "using", """echo '::set-output name=previous,NAME=last::updated'
echo '::warning file=test.py,line=3,line=25::duplicate'"""),
        step(2, "read", 'echo "$VALUE" > parity.txt', env={"VALUE": expression("steps.using.outputs.last")}),
    ], {}, "succeeded", "updated\n")
    yield ("blocked-node-options", [
        step(1, "write", """echo 'NODE_OPTIONS=--title=disallowed' >> "$GITHUB_ENV"
echo 'ALLOWED=yes' >> "$GITHUB_ENV"
"""),
        step(2, "verify", 'test -z "$NODE_OPTIONS" && echo "$ALLOWED" > parity.txt'),
    ], {}, "succeeded", "yes\n")
    yield ("deprecated-step-commands", [
        step(1, "issue", """echo '::add-mask::'
echo '::set-output name=result::done'
echo '::save-state name=source::saved'"""),
        step(2, "after", 'echo "$VALUE" > parity.txt', env={"VALUE": expression("steps.issue.outputs.result")}),
    ], {"variables": {"DistributedTask.DeprecateStepOutputCommands": {"value": "true"}}}, "succeeded", "done\n")


def annotations(issues):
    normalized = []
    for issue in issues:
        item = dict(issue)
        # Process failures point at a log line, whose offset depends on log decoration.
        # Source positions on file annotations must match exactly.
        if not item.get("path"):
            item.pop("startLine", None)
            item.pop("endLine", None)
        normalized.append(item)
    return normalized


def step_records(result, steps, case):
    records = result.get("stepResults")
    if not isinstance(records, list):
        raise AssertionError(f"{case} completed without a stepResults list")
    if any(step.get("background") for step in steps):
        # A concurrent step can report completion before or after a later step.
        # Timeline numbers and the association between step IDs must still match.
        if len({record["number"] for record in records}) != len(records):
            raise AssertionError("Duplicate background timeline number")
        records = sorted(records, key=lambda record: record["number"])
    expected_ids = [step["id"] for step in steps]
    actual_ids = [record["external_id"] for record in records]
    if case in ("background-case-sensitive-wait", "background-safety-flush"):
        if len(records) != len(steps) + 2:
            raise AssertionError("A covered name must not add a visible implicit wait")
        if any("parallel_group_id" in record for record in records):
            raise AssertionError("Parallel group leaked into Run Service step results")
        control_records = [record for record in records if "background_control_type" in record]
        target = [uuid.UUID(expected_ids[0]).hex]
        expected_targets = [target, [], None, target] if case == "background-case-sensitive-wait" else [target]
        if [r.get("background_control_step_ids") for r in control_records] != expected_targets:
            raise AssertionError("Background reporting dropped target identity or presence")
        if case == "background-case-sensitive-wait" and control_records[0]["name"] != "Wait by exact name":
            raise AssertionError("The literal control display token must take precedence")
    if case == "background-cancel-queued":
        # A canceled task that never acquired a slot has no upstream timeline record.
        queued = expected_ids.pop(1)
        if queued in actual_ids:
            raise AssertionError("The queued step was reported as started")
    if [value for value in actual_ids if value in expected_ids] != expected_ids:
        raise AssertionError("Submitted workflow step IDs missing or out of order")
    if len(set(actual_ids)) != len(records) or any(not uuid.UUID(value).int for value in actual_ids):
        raise AssertionError("Step IDs must be distinct, nonempty GUIDs")
    if records[0].get("action_name") != "setup_job" or records[-1].get("action_name") != "complete_job":
        raise AssertionError("Missing setup or completion record")
    normalized = []
    for record in records:
        if record["status"] != "completed" or not record.get("completed_at"):
            raise AssertionError(f"Incomplete step record for {record['name']}")
        if record.get("conclusion") != "skipped" and not record.get("started_at"):
            raise AssertionError(f"Missing step start for {record['name']}")
        normalized.append({key: record[key] for key in
                           ("number", "type", "name", "conclusion", "action_name", "ref", "is_background",
                            "background_control_type", "background_control_step_ids") if key in record}
                          | {"annotations": annotations(record["annotations"])})
    expected_errors = {"expression-failure-cleanup": (4, 5), "post-condition": (7,)}
    if case in expected_errors:
        # Compare the exact diagnostic and its location, excluding .NET stack frames.
        message = "case predicate must evaluate to a boolean value"
        by_number = {record["number"]: record for record in normalized}
        for number in expected_errors[case]:
            record = by_number[number]
            problems = record["annotations"]
            if record["conclusion"] != "failed" or len(problems) != 1:
                raise AssertionError(f"Expected one expression error on step {number}")
            reason, *frames = problems[0]["message"].splitlines()
            reason = reason.removeprefix("The template is not valid. System.InvalidOperationException: ")
            if any(not frame.startswith("   at GitHub.DistributedTask.") for frame in frames):
                raise AssertionError(f"Unexpected extra diagnostic on step {number}")
            if reason != message or problems[0]["level"] != "failure" or problems[0]["stepNumber"] != number:
                raise AssertionError(f"Incorrect expression error on step {number}")
            problems[0]["message"] = reason
    return normalized


def mount_jit(root, env, origin, case):
    # TrueNAS workers mount the three classic JIT files plus writable _work and _diag.
    files = mounted_jit_files(origin, string_settings=case in ("mounted-jit-string-settings", "mounted-jit-mixed-settings"),
                              native_flags=case != "mounted-jit-string-settings")
    for name, contents in files.items():
        (root / name).write_bytes(contents)
        (root / name).chmod(0o400)
    for directory in ("_work", "_diag"):
        (root / directory).mkdir()
    env["ACTIONS_RUNNER_FORCED_INTERNAL_NODE_VERSION"] = "node24"
    for stage, variable in [("start", "STARTED"), ("complete", "COMPLETED")]:
        hook = root / f"job-{stage}.js"
        hook.write_text(f"""
const fs = require("node:fs");
const path = require("node:path");
fs.appendFileSync(path.join(process.env.GITHUB_WORKSPACE, "parity.txt"), "{stage}\\n");
if ("{stage}" === "start") fs.appendFileSync(process.env.GITHUB_ENV, "FROM_START_HOOK=ready\\n");
""")
        if case == f"mounted-jit-{stage}-failure":
            hook.write_text("process.exit(13)\n")
        env[f"ACTIONS_RUNNER_HOOK_JOB_{variable}"] = str(hook)
    return files


def run_listener(label, listener, job, timeout):
    name, steps, options, expected, trace = job
    source = listener.parent.parent
    groups = name == "background-case-sensitive-wait"
    with tempfile.TemporaryDirectory(prefix="runner-parity-") as temporary, (Server(ResultsFixture) if groups else Server()) as server:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        if name == "identity-request":
            options = {"resources": {"endpoints": [{
                "name": "SystemVssConnection", "url": f"{server.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                "data": {"GenerateIdTokenUrl": f"{server.origin}/oidc/token?api-version=2.0"},
            }]}}
        if groups:
            options = {"variables": {"system.github.results_endpoint": {"value": f"{server.origin}/"}}}
        server.reset(steps, **options)
        env = {"EXPECTED_SERVER": server.origin} if name == "github-context" else {}
        if name == "flow-node":
            # A prior runner installation can leave an obsolete interpreter.
            # The pinned HandlerFactory always executes JavaScript on Node 24.
            obsolete = root / "externals/node20/bin/node"
            obsolete.parent.mkdir(parents=True, exist_ok=True)
            obsolete.unlink(missing_ok=True)
            obsolete.write_text("#!/bin/sh\nexit 39\n")
            obsolete.chmod(0o755)
            env["ACTIONS_RUNNER_FORCE_ACTIONS_NODE_VERSION"] = "node20"
            env["ACTIONS_RUNNER_FORCED_INTERNAL_NODE_VERSION"] = "node20"
        mounted = None
        if name.startswith("mounted-jit-"):
            mounted = mount_jit(root, env, server.origin, name)
        # Upstream unlinks its disposable files after a job. Only the candidate
        # must support the controller owning the files and a read-only install.
        immutable = mounted is not None and label == "rattle"
        if immutable:
            root.chmod(0o555)
        try:
            run_fixture_job(root, server, timeout, f"{name}/{label}", environment=env, mounted=mounted is not None,
                            string_settings=name == "encoded-jit-string-settings")
        finally:
            if immutable:
                root.chmod(0o755)
        if immutable and ((root / ".runner-rattle").exists() or any(
            not (root / path).is_file() or (root / path).read_bytes() != data for path, data in mounted.items()
        )):
            raise AssertionError("Mounted JIT files changed or listener state leaked into the installation")
        result = server.complete
        if groups:
            for index in (0, 2):
                updates = [u for u in server.step_updates if u["external_id"] == steps[index]["id"]]
                if {u.get("status") for u in updates} != {3, 6} or any(
                        u.get("parallel_group_id") != "workers" for u in updates):
                    raise AssertionError("Results lost parallel group at step start or completion")
                if index == 2 and any(u.get("background_control_step_ids") != [uuid.UUID(steps[0]["id"]).hex]
                                      for u in updates):
                    raise AssertionError("Results lost the background target in a control update")
        if name == "identity-request":
            if server.calls.count(("GET", "/oidc/token")) != 2 or "issued-for-fixture-" in json.dumps(result):
                raise AssertionError(f"{name}/{label} unexpected identity requests or unmasked endpoint response")
        workspace = root / "_work/demo/demo"
        report = workspace / "parity.txt"
        contents = report.read_text() if report.exists() else None
        observed = {
            "conclusion": result["conclusion"],
            "outputs": {k: v["value"] for k, v in (result.get("outputs") or {}).items()},
            "trace": contents,
            "environment_url": result.get("environmentUrl"),
            "annotations": annotations(result.get("annotations", [])),
            "steps": step_records(result, steps, name),
        }
        if name == "annotation-ranges":
            check_command_annotations(observed)
        if name in ("problem-matchers", "multiline-matcher"):
            check_matcher_annotations(name, observed)
        if name == "masked-deployment" and observed["environment_url"]:
            raise AssertionError(f"{name}/{label} reported a URL containing a synthetic credential")
        if name == "github-credential-output" and observed["outputs"]:
            raise AssertionError(f"{name}/{label} returned a job output containing a synthetic credential")
        answers = {"files-and-outputs": "42", "background-safety-flush": "yes", "shell-environment-precedence": "from-step",
                   "node-environment-precedence": "node-step"}
        if name in answers and observed["outputs"] != {"answer": answers[name]}:
            raise AssertionError(f"{name}/{label} missing expected job output")
        if name == "annotations-and-environment-url" and observed["environment_url"] != "https://example.test/deployed":
            raise AssertionError(f"{name}/{label} missing deployment environment URL")
        if observed["conclusion"] != expected or contents != trace:
            raise AssertionError(f"{name}/{label} expected {expected!r}, {trace!r}, observed {observed!r}")
        return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=[case[0] for case in cases()])
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    candidate = checked_candidate(parser, args)
    failed = []
    for case in cases():
        if args.case and case[0] not in args.case:
            continue
        try:
            actual = run_listener("rattle", candidate, case, args.timeout)
            print(json.dumps({"case": case[0], "passed": True, **actual}), flush=True)
        except (RuntimeError, AssertionError):
            failed.append(case[0])
    if failed:
        raise SystemExit(f"Workflow cases failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
