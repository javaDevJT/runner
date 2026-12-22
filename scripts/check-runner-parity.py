#!/usr/bin/env python3
"""Compare packaged listeners on identical offline JIT jobs and side effects."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import uuid

from runner_fixture import Server, jit_config, link_or_copy


def mapping(**values):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in values.items()]}


def expression(text):
    return {"type": 3, "expr": text}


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


def cases():
    setup = r"""set -eu
test "$GITHUB_ACTIONS" = true
test "$GITHUB_WORKSPACE" = "$PWD"
mkdir -p 'bin with spaces'
printf '#!/bin/sh\nprintf "found\\n"\n' > 'bin with spaces/parity-tool'
chmod +x 'bin with spaces/parity-tool'
echo "$PWD/bin with spaces" >> "$GITHUB_PATH"
printf 'MULTI<<END\nfirst\nsecond\nEND\n' >> "$GITHUB_ENV"
printf 'answer=42\n' >> "$GITHUB_OUTPUT"
printf 'start\n' > parity.txt
"""
    check = r"""set -eu
test "$MULTI" = "$(printf 'first\nsecond')"
test "$FROM_STEP" = 42
parity-tool >> parity.txt
printf '%s\n' "$FROM_STEP" >> parity.txt
"""
    yield ("files-and-outputs", [
        step(1, "setup", setup),
        step(2, "verify", check, shell="sh", env={"FROM_STEP": expression("steps.setup.outputs.answer")}),
    ], {"jobOutputs": mapping(answer=expression("steps.setup.outputs.answer"))},
        "succeeded", "start\nfound\n42\n")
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
    yield ("expressions", [
        step(1, "values", """printf '%s\\n' "$CASE" "$NUMBER" "$ITEMS" > parity.txt""", env={
            "CASE": expression("contains('CAFÉ', 'fé') && startsWith('Ångström', 'å') && 'Σ' == 'σ'"),
            "NUMBER": expression("format('{0}', fromJSON('1.0'))"),
            "ITEMS": expression("""join(fromJSON('[{"x":"a"},{"x":"b"}]')[*].x, ':')"""),
        }),
    ], {}, "succeeded", "true\n1\na:b\n")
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
    yield ("local-node-action", [
        step(1, "setup", node), action(2, "node", "./.parity-node"),
        step(3, "read", "echo \"$ANSWER\" >> parity.txt", env={"ANSWER": expression("steps.node.outputs.answer")}),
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


def step_records(result, steps):
    records = result["stepResults"]
    expected_ids = [step["id"] for step in steps]
    actual_ids = [record["external_id"] for record in records]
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
                           ("number", "type", "name", "conclusion", "action_name", "ref") if key in record}
                          | {"annotations": annotations(record["annotations"])})
    return normalized


def run_listener(label, listener, job, timeout):
    name, steps, options, expected, trace = job
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-parity-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        server.reset(steps, **options)
        env = {key: os.environ[key] for key in ("PATH", "LD_LIBRARY_PATH", "LANG", "LC_ALL", "USER") if key in os.environ}
        env.update(HOME=temporary, RUNNER_ALLOW_RUNASROOT="1", NO_PROXY="localhost,127.0.0.1",
                   no_proxy="localhost,127.0.0.1", GIT_CONFIG_NOSYSTEM="1")
        config = jit_config(server.origin)
        with subprocess.Popen([root / "bin/Runner.Listener", "run", "--once", "--jitconfig", config],
                              cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, start_new_session=True) as child:
            try:
                output, _ = child.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                raise RuntimeError(f"{name}/{label} timed out, service calls {server.calls[-12:]}") from None
        if server.errors:
            raise RuntimeError(f"{name}/{label} fixture failed") from server.errors[0]
        if child.returncode or not server.complete:
            raise RuntimeError(f"{name}/{label} exit {child.returncode}, missing completion. "
                               f"Service calls {server.calls[-12:]}, output {output[-1400:].replace(config, '[redacted]')}")
        for required in [("POST", "/broker/session"), ("POST", "/broker/acknowledge"),
                         ("POST", "/run/acquirejob"), ("POST", "/run/completejob"), ("DELETE", "/broker/session")]:
            if server.calls.count(required) != 1:
                raise RuntimeError(f"{name}/{label} expected one {required}, calls {server.calls[-15:]}")
        result = server.complete
        workspace = root / "_work/demo/demo"
        report = workspace / "parity.txt"
        contents = report.read_text() if report.exists() else None
        observed = {
            "conclusion": result["conclusion"],
            "outputs": {k: v["value"] for k, v in (result.get("outputs") or {}).items()},
            "trace": contents,
            "environment_url": result.get("environmentUrl"),
            "annotations": annotations(result.get("annotations", [])),
            "steps": step_records(result, steps),
        }
        if name == "files-and-outputs" and observed["outputs"] != {"answer": "42"}:
            raise AssertionError(f"{name}/{label} missing expected job output")
        if name == "annotations-and-environment-url" and observed["environment_url"] != "https://example.test/deployed":
            raise AssertionError(f"{name}/{label} missing deployment environment URL")
        if observed["conclusion"] != expected or contents != trace:
            raise AssertionError(f"{name}/{label} expected {expected!r}, {trace!r}, observed {observed!r}")
        return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=[case[0] for case in cases()])
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    for executable in [args.baseline, args.rattle]:
        if not executable.is_file() or executable.parts[-2:] != ("bin", "Runner.Listener"):
            parser.error("pass the bin/Runner.Listener of each extracted package")
        root = executable.resolve().parent.parent
        if any((root / entry).exists() for entry in (
            ".runner", ".credentials", ".credentials_rsaparams", ".runner-rattle", "_diag", "_work",
        )):
            parser.error("use fresh packages without configuration, work or diagnostic files")
    if args.baseline.samefile(args.rattle):
        parser.error("the baseline and candidate must be different executables")
    failed = []
    for case in cases():
        if args.case and case[0] not in args.case:
            continue
        try:
            expected = run_listener("original", args.baseline.resolve(), case, args.timeout)
            actual = run_listener("rattle", args.rattle.resolve(), case, args.timeout)
            for key, value in expected.items():
                if actual[key] != value:
                    raise AssertionError(f"{key} expected {value!r}, observed {actual[key]!r}")
            print(json.dumps({"case": case[0], "matched": True, **actual}), flush=True)
        except (RuntimeError, AssertionError) as error:
            failed.append(case[0])
            print(f"{case[0]} failed: {error}", flush=True)
    if failed:
        raise SystemExit(f"Parity failures: {', '.join(failed)}")


if __name__ == "__main__":
    main()
