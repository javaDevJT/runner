#!/usr/bin/env python3
"""Check action.yml scalar behavior through an offline listener/worker job."""

from contextlib import contextmanager
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile


REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from runner_fixture import PinnedAction, ResultsFixture, Server, expression, link_or_copy, mapping, run_fixture_job


# Only the synthetic ref and repository name are used; no archive is fetched.
ACTION = PinnedAction("acme/manifest-smoke", "1" * 40, "local-fixture")
STEP_ID = "manifest_smoke"


def archive(manifest, files):
    """Build a local GitHub-style archive without fetching any action content."""
    output = BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as bundle:
        directory = tarfile.TarInfo("manifest-smoke")
        directory.type = tarfile.DIRTYPE
        directory.mode = 0o755
        bundle.addfile(directory)
        sources = {"action.yml": manifest, **files}
        for name, source in sources.items():
            data = source.encode("utf-8")
            member = tarfile.TarInfo(f"manifest-smoke/{name}")
            member.mode = 0o644
            member.size = len(data)
            bundle.addfile(member, BytesIO(data))
    return output.getvalue()


def action_step(supplied, environment=None):
    result = {
        "type": 4,
        "id": STEP_ID,
        "name": "manifest smoke action",
        "contextName": STEP_ID,
        "displayName": "manifest smoke action",
        "condition": "success()",
        "reference": ACTION.reference(),
        "inputs": mapping(**supplied),
    }
    if environment:
        result["environment"] = mapping(**environment)
    return result


def script_step(identifier, script, *, condition="success()", environment=None):
    result = {
        "type": 4,
        "id": identifier,
        "name": identifier,
        "contextName": identifier,
        "displayName": identifier,
        "condition": condition,
        "reference": {"type": 3},
        "inputs": mapping(script=script, shell="bash"),
    }
    if environment:
        result["environment"] = mapping(**environment)
    return result


def entrypoint(marker):
    return (
        "const fs = require('node:fs');\n"
        "const path = require('node:path');\n"
        f"fs.writeFileSync(path.join(process.env.GITHUB_WORKSPACE, {json.dumps(marker)}), 'ran');\n"
    )


@contextmanager
def runner_home(listener, node):
    with tempfile.TemporaryDirectory(prefix="rattle-action-") as temporary:
        root = Path(temporary) / "runner"
        # Copy only the executables needed by the local job. A package supplied
        # by an operator may also contain credentials, diagnostics and worktrees.
        (root / "bin").mkdir(parents=True)
        for role in ("Listener", "Worker"):
            link_or_copy(listener.parent / f"Runner.{role}", root / f"bin/Runner.{role}")
        (root / "externals/node24/bin").mkdir(parents=True)
        link_or_copy(node, root / "externals/node24/bin/node")
        environment = {
            "NODE": str(node),
            "PATH": str(node.parent) + os.pathsep + os.environ.get("PATH", ""),
        }
        yield root, environment


def run_case(listener, server, node, label, manifest, files, expected):
    steps = expected.get("steps") or [action_step(expected.get("supplied", {}), expected.get("environment"))]
    server.reset(steps, archives={ACTION: archive(manifest, files)})
    with runner_home(listener, node) as (root, environment):
        output = run_fixture_job(root, server, 90, label, environment=environment,
                                 github_url="https://github.com/acme/demo")
        outputs = None
        if expected.get("outputs") is not None:
            value_files = list(root.rglob("manifest-inputs.json"))
            if len(value_files) == 1:
                outputs = json.loads(value_files[0].read_text(encoding="utf-8"))
        executed = None
        if expected.get("marker") is not None:
            marker = root / "_work/demo/demo" / expected["marker"]
            executed = marker.exists()
        markers = None
        if expected.get("markers") is not None:
            markers = {name: (root / "_work/demo/demo" / name).exists() for name in expected["markers"]}

    complete = server.complete
    assert complete is not None, f"{label}: listener did not submit job completion"
    results = complete.get("stepResults", [])
    assert len(results) >= 3, f"{label}: missing worker results: {complete}; listener output: {output}"
    matches = [item for item in results
               if item.get("name") == "manifest smoke action" or item.get("action_name") == ACTION.repository]
    assert len(matches) == 1, (label, results)
    action_result = matches[0]
    followup_result = None
    if expected.get("followup"):
        followups = [item for item in results if item.get("name") == expected["followup"]]
        assert len(followups) == 1, (label, results)
        followup_result = followups[0].get("conclusion")
    annotation = action_result.get("annotations", [])
    if "masked" in expected:
        assert expected["masked"] not in output + json.dumps(complete), f"{label}: input warning leaked a mask"
    if "warnings" in expected:
        actual = [row.get("message") for row in annotation if row.get("level") == "warning"]
        assert actual == expected["warnings"], (label, actual)
    return {
        "case": label,
        "job": complete.get("conclusion"),
        "step": action_result.get("conclusion"),
        "message": annotation[0].get("message") if annotation else None,
        "expected_job": expected["job"],
        "expected_step": expected["step"],
        "outputs": outputs,
        "expected_outputs": expected.get("outputs"),
        "executed": executed,
        "expected_executed": expected.get("executed"),
        "markers": markers,
        "expected_markers": expected.get("markers"),
        "followup": followup_result,
        "expected_followup": expected.get("followup_conclusion"),
    }


def check_composite_markers(listener, node):
    # The same parent task carries the four marker pairs, including a
    # generated collision, skip, continued failure and failed condition.
    identifier = "2e08ac9d-8b71-46b4-b7bd-50f8f7ea7840"
    secret = "marker-private%]data"
    manifest = json.dumps({"name": "offline markers", "runs": {"using": "composite", "steps": [
        {"name": "  \t%3B]; " + secret + "\r\nignored", "shell": "bash", "run": "echo visible-body"},
        {"name": "should skip", "if": "false", "shell": "bash", "run": "echo must-not-run"},
        {"id": "__Run", "continue-on-error": True, "shell": "bash", "run": "exit 7"},
        {"id": "bad_if", "name": "condition error", "if": "${{ fromJSON('bad') }}", "shell": "bash", "run": "echo must-not-run"},
    ]}})
    step = action_step({})
    step["id"] = identifier
    enabled = "ACTIONS_RUNNER_EMIT_COMPOSITE_MARKERS"
    with Server(ResultsFixture) as server:
        for mode in ("off", "variable", "environment"):
            variables = {"system.github.results_endpoint": {"value": f"{server.origin}/"},
                         "secret": {"isSecret": True, "value": secret}}
            if mode == "variable":
                variables[enabled.lower()] = {"value": "true"}
            server.reset([step], archives={ACTION: archive(manifest, {})}, variables=variables)
            with runner_home(listener, node) as (root, environment):
                environment[enabled] = "$true" if mode == "environment" else "false"
                output = run_fixture_job(root, server, 90, f"markers-{mode}", environment=environment,
                                         github_url="https://github.com/acme/demo")
            assert server.complete and server.complete["conclusion"] == "failed"
            assert "marker-private" not in output + json.dumps(server.complete)
            for key in (identifier, None):
                body = server.log_blobs[key].decode()
                assert "marker-private" not in body and "must-not-run" not in body
                assert "visible-body" in body
                lines = [row[row.index("##["):] for row in body.splitlines()
                         if "##[start-action " in row or "##[end-action " in row]
                if mode == "off":
                    assert not lines
                    continue
                assert len(lines) == 8, (mode, key, lines)
                assert body.index("##[start-action ") < body.index("visible-body") < body.index("##[end-action ")
                for index, (child, name, outcome, conclusion) in enumerate([
                    ("__run_2", "%253B%5D%3B ***", "success", "success"),
                    ("__run_3", "should skip", "skipped", "skipped"),
                    ("__Run", "Run exit 7", "failure", "success"),
                    ("bad_if", "condition error", "failure", "failure"),
                ]):
                    scope = f"{STEP_ID}.{child}"
                    assert lines[index * 2] == f"##[start-action display={name};id={scope}]", lines
                    prefix = f"##[end-action id={scope};outcome={outcome};conclusion={conclusion};duration_ms="
                    end = lines[index * 2 + 1]
                    assert end.startswith(prefix) and end.endswith("]") and end[len(prefix):-1].isdigit(), end
                    if outcome == "skipped":
                        assert end == prefix + "0]"


def check_interrupted_markers(listener, node):
    identifier = "890c5777-6578-42d4-89c9-d1d64b39da97"
    step = action_step({})
    step["id"] = identifier
    verify = script_step("a29cab54-bf6b-4370-a705-505fb4f486b2", 'test -z "$PARTIAL" && touch intact',
                         condition="always()", environment={"PARTIAL": expression("steps.manifest_smoke.outputs.early")})
    bad = "${{ fromJSON('bad') }}"
    with Server(ResultsFixture) as server:
        for mode in ("environment", "outputs"):
            children = [{"id": "before", "shell": "bash", "run": "echo completed-child"}]
            manifest = {"name": "interrupted composite", "outputs": {"early": {"value": "partial"}},
                        "runs": {"using": "composite", "steps": children}}
            if mode == "environment":
                children.append({"shell": "bash", "env": {"BROKEN": bad}, "run": "touch unexpected"})
            else:
                manifest["outputs"]["late"] = {"value": bad}
            server.reset([step, verify], archives={ACTION: archive(json.dumps(manifest), {})}, variables={
                "system.github.results_endpoint": {"value": f"{server.origin}/"},
                "actions_runner_emit_composite_markers": {"value": "true"},
            })
            with runner_home(listener, node) as (root, environment):
                run_fixture_job(root, server, 90, f"markers-interrupted-{mode}", environment=environment,
                                github_url="https://github.com/acme/demo")
                assert server.complete and server.complete["conclusion"] == "failed"
                workspace = root / "_work/demo/demo"
                assert (workspace / "intact").is_file() and not (workspace / "unexpected").exists(), mode
            for key in (identifier, None):
                body = server.log_blobs[key].decode()
                assert body.count("##[start-action ") == body.count("##[end-action ") == 1, (mode, key)
                assert body.index("##[start-action ") < body.index("completed-child") < body.index("##[end-action ")


def interpolation_cases():
    # Both TemplateReaders assemble one format() call for mixed text.
    # A single token still goes through the input default's string schema.
    result = []
    for label, value, expected in (
        ("mixed-collections", "it's {0}: ${{ github }} / ${{ fromJSON('[]') }}", "it's {0}: Object / Array"),
        ("adjacent-expressions", "${{ github }}${{ '}}' }}${{ true }}", "Object}}true"),
        ("entire-collection", "${{ github }}", None),
        ("comma-in-argument", "x=${{ 'one', 'two' }}", None),
        ("interpolation-last-argument", "${{ 1 }}" * 254, "1" * 254),
        ("interpolation-too-many-arguments", "${{ 1 }}" * 255, None),
        ("interpolation-escaped-length", "{" * 10500 + "${{ 1 }}", None),
    ):
        status = "failed" if expected is None else "succeeded"
        manifest = json.dumps({"name": "input interpolation", "inputs": {"sample": {"default": value}},
                               "runs": {"using": "node24", "main": "index.js"}})
        source = entrypoint("input-ran") + f"if (process.env.INPUT_SAMPLE !== {json.dumps(expected)}) process.exit(42);\n"
        result.append((label, manifest, {"index.js": source},
                       {"job": status, "step": status, "marker": "input-ran", "executed": expected is not None}))
    return result


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -B tests/action_manifest_smoke.py /path/to/listener")
    listener = Path(sys.argv[1]).resolve(strict=True)
    if not listener.is_file() or listener.name != "Runner.Listener":
        raise SystemExit("listener must name the package's bin/Runner.Listener")
    node = listener.parent.parent / "externals/node24/bin/node"
    if not node.is_file():
        raise SystemExit(f"missing bundled Node.js: {node}")

    # Composite expectations follow the pinned CompositeActionHandler.RunStepsAsync
    # and RunStepAsync plus ExecutionContext.ApplyContinueOnError. Success skips
    # continue-on-error evaluation. A condition error stops the child loop
    # before ProcessOutputs reads the completed scope. The action schema,
    # legacy YamlObjectReader and TemplateReader.Validate are pinned in
    # tests/proof_sources.py. The scalar models leave G15 conversion to the host.
    os.environ["NODE"] = str(node)
    check_composite_markers(listener, node)
    check_interrupted_markers(listener, node)
    cases = [
        (
            "main-ordinary-literal",
            "name: ordinary entrypoint\nruns:\n  using: node24\n  main: main.js\n",
            {"main.js": entrypoint("entrypoint-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "entrypoint-ran", "executed": True},
        ),
        (
            "exact-keys-folded-handler-and-default",
            "inputs:\n  test:\n    DEFAULT: checked\nruns:\n  using: NoDe24\n  main: main.js\n",
            {"main.js": "if (process.env.INPUT_TEST !== 'checked') process.exit(1);\n"
                        + entrypoint("default-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "default-ran", "executed": True},
        ),
        (
            "main-unquoted-1+2",
            "name: literal entrypoint\nruns:\n  using: node24\n  main: 1+2\n",
            {"1+2": entrypoint("entrypoint-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "entrypoint-ran", "executed": True},
        ),
        (
            "main-unquoted-1.00",
            "name: numeric entrypoint\nruns:\n  using: node24\n  main: 1.00\n",
            {"1": entrypoint("entrypoint-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "entrypoint-ran", "executed": True},
        ),
        (
            "main-quoted-1.00",
            'name: quoted entrypoint\nruns:\n  using: node24\n  main: "1.00"\n',
            {"1.00": entrypoint("entrypoint-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "entrypoint-ran", "executed": True},
        ),
        (
            "user-inputs-then-missing-defaults",
            """name: ordered inputs
inputs:
  foo_bar:
    default: appended
  keep:
    default: ${{ fromJSON('invalid') }}
  absent:
    description: An input without a default still has an empty value.
  été:
    default: accented
runs:
  using: node24
  main: main.js
""",
            {"main.js": """const fs = require('node:fs');
const path = require('node:path');
const values = {};
for (const key of ['FOO_BAR', 'KEEP', 'ABSENT', 'EXTRA', 'ÉTÉ']) {
  values[key] = process.env['INPUT_' + key] ?? '<missing>';
}
values.hasStandalonePath = Object.hasOwn(process.env, 'GITHUB_ACTION_PATH');
fs.writeFileSync(path.join(process.env.GITHUB_WORKSPACE, 'manifest-inputs.json'), JSON.stringify(values));
"""},
            {
                "supplied": {"foo bar": "first", "kEep": "supplied", "extra": "undeclared"},
                "job": "succeeded",
                "step": "succeeded",
                "marker": "manifest-inputs.json",
                "executed": True,
                "outputs": {
                    "FOO_BAR": "appended", "KEEP": "supplied", "ABSENT": "",
                    "EXTRA": "undeclared", "ÉTÉ": "accented", "hasStandalonePath": False,
                },
            },
        ),
        (
            "input-default-scalars",
            """name: input defaults
inputs:
  numeric:
    default: 1.00
  quoted:
    default: "1.00"
  boolean:
    default: true
  mixed:
    default: TrUe
  nullish:
    default: null
  hex:
    default: 0x10
  octal:
    default: 0o10
  converted:
    default: 1.234567890123456
  small:
    default: 1e-5
  literal:
    default: !!string 1.00
runs:
  using: node24
  main: main.js
""",
            {"main.js": """const fs = require('node:fs');
const path = require('node:path');
const values = {};
for (const key of ['numeric', 'quoted', 'boolean', 'mixed', 'nullish', 'hex', 'octal', 'converted', 'small', 'literal']) {
  values[key] = process.env[`INPUT_${key.toUpperCase()}`] ?? '<missing>';
}
fs.writeFileSync(path.join(process.env.GITHUB_WORKSPACE, 'manifest-inputs.json'), JSON.stringify(values));
"""},
            {
                "job": "succeeded",
                "step": "succeeded",
                "marker": "manifest-inputs.json",
                "executed": True,
                "outputs": {"numeric": "1", "quoted": "1.00", "boolean": "true",
                            "mixed": "TrUe", "nullish": "", "hex": "16", "octal": "8",
                            "converted": "1.23456789012346", "small": "1E-05", "literal": "1.00"},
            },
        ),
        (
            "duplicate-converted-input-name",
            "inputs:\n  0x10:\n    default: a\n  16:\n    default: b\nruns:\n  using: node24\n  main: main.js\n",
            {"main.js": entrypoint("duplicate-ran")},
            {"job": "failed", "step": "failed", "marker": "duplicate-ran", "executed": False},
        ),
        (
            "overflowing-hex-rejected",
            "inputs:\n  value:\n    default: 0x100000000\nruns:\n  using: node24\n  main: main.js\n",
            {"main.js": entrypoint("overflow-ran")},
            {"job": "failed", "step": "failed", "marker": "overflow-ran", "executed": False},
        ),
        (
            "null-input-name-rejected",
            """name: invalid input key
inputs:
  null:
    description: empty after C# scalar conversion
runs:
  using: node24
  main: main.js
""",
            {"main.js": entrypoint("null-entrypoint-ran")},
            {"job": "failed", "step": "failed", "marker": "null-entrypoint-ran", "executed": False},
        ),
        (
            "success-skips-invalid-continue-on-error",
            """name: success continuation
runs:
  using: composite
  steps:
    - id: successful
      shell: bash
      run: touch "$GITHUB_WORKSPACE/continue-success-ran"
      continue-on-error: ${{ fromJSON('invalid') }}
    - id: after_success
      shell: bash
      run: touch "$GITHUB_WORKSPACE/after-success-ran"
""",
            {},
            {
                "job": "succeeded", "step": "succeeded",
                "steps": [action_step({})],
                "markers": {"continue-success-ran": True, "after-success-ran": True},
            },
        ),
        (
            "failure-with-invalid-continue-on-error-runs-always-child",
            """name: failing continuation
runs:
  using: composite
  steps:
    - id: failed
      shell: bash
      run: exit 19
      continue-on-error: ${{ fromJSON('invalid') }}
    - id: always_after_failure
      if: always()
      shell: bash
      run: touch "$GITHUB_WORKSPACE/always-after-failure-ran"
""",
            {},
            {
                "job": "failed", "step": "failed",
                "steps": [action_step({})],
                "markers": {"always-after-failure-ran": True},
            },
        ),
        (
            "condition-error-stops-children-but-sets-output",
            """name: condition error output
outputs:
  check:
    description: output is processed after child condition error
    value: ${{ steps.produce.outputs.check }}/${{ steps.invalid_condition.conclusion }}/${{ env.ORIGIN }}
runs:
  using: composite
  steps:
    - id: produce
      shell: bash
      run: echo check=published >> "$GITHUB_OUTPUT"
    - id: invalid_condition
      env:
        ORIGIN: child
      if: ${{ fromJSON('invalid') }}
      shell: bash
      run: touch "$GITHUB_WORKSPACE/invalid-condition-ran"
    - id: after_invalid_condition
      if: always()
      shell: bash
      run: touch "$GITHUB_WORKSPACE/after-invalid-condition-ran"
""",
            {},
            {
                "job": "failed", "step": "failed",
                "steps": [
                    action_step({}, {"ORIGIN": "parent"}),
                    script_step(
                        "verify-composite-output",
                        'test "$COMPOSITE_OUTPUT" = published/failure/parent\n'
                        'touch "$GITHUB_WORKSPACE/composite-output-verified"',
                        condition="always()",
                        environment={
                            "COMPOSITE_OUTPUT": expression("steps.manifest_smoke.outputs.check"),
                        },
                    ),
                ],
                "markers": {
                    "invalid-condition-ran": False,
                    "after-invalid-condition-ran": False,
                    "composite-output-verified": True,
                },
                "followup": "verify-composite-output",
                "followup_conclusion": "succeeded",
            },
        ),
        (
            "composite-env-file-is-fresh-and-parent-wins",
            """name: composite env propagation
runs:
  using: composite
  steps:
    - id: write_env
      shell: bash
      run: |
        test "$PARENT_OVERRIDE" = parent-value
        test ! -s "$GITHUB_ENV"
        printf 'FROM_FIRST=first\\nPARENT_OVERRIDE=child-value\\n' >> "$GITHUB_ENV"
        touch "$GITHUB_WORKSPACE/env-first-ran"
    - id: read_env
      shell: bash
      run: |
        test ! -s "$GITHUB_ENV"
        test "$FROM_FIRST" = first
        test "$PARENT_OVERRIDE" = parent-value
        printf 'FROM_SECOND=second\\n' >> "$GITHUB_ENV"
        touch "$GITHUB_WORKSPACE/env-second-ran"
    - id: read_second_env
      shell: bash
      run: |
        test ! -s "$GITHUB_ENV"
        test "$FROM_SECOND" = second
        test "$PARENT_OVERRIDE" = parent-value
        touch "$GITHUB_WORKSPACE/env-third-ran"
""",
            {},
            {
                "job": "succeeded", "step": "succeeded",
                "steps": [action_step({}, environment={"PARENT_OVERRIDE": "parent-value"})],
                "markers": {
                    "env-first-ran": True,
                    "env-second-ran": True,
                    "env-third-ran": True,
                },
            },
        ),
    ]

    # The reader rejects conflicting alternatives before the handler runs.
    # A loose root key is allowed, but it cannot supply the required runs.
    for label, manifest in (
        ("uppercase-root", "RUNS:\n  using: node24\n  main: main.js\n"),
        ("uppercase-using", '{"runs":{"USING":"node24","main":"main.js"}}'),
        ("uppercase-main", "runs:\n  using: node24\n  MAIN: main.js\n"),
        ("unknown-optional-run-field", '{"runs":{"using":"node24","main":"main.js","POST-IF":"always()"}}'),
        ("incompatible-handlers", "runs:\n  plugin: runner\n  using: node24\n  main: main.js\n"),
        ("conflicting-shapes", '{"runs":{"image":"Dockerfile","using":"node24","main":"main.js"}}'),
        ("folded-loose-duplicate", "extra: one\nEXTRA: two\nruns:\n  using: node24\n  main: main.js\n"),
    ):
        cases.append((label, manifest, {"main.js": entrypoint("unexpected")},
                      {"job": "failed", "step": "failed", "marker": "unexpected", "executed": False}))

    # Validate the entire embedded sequence before starting any child.
    # A failed attempt to load ./missing would also fail the job, but the
    # presence of this marker would reveal the incorrect late failure.
    touch = 'touch "$GITHUB_WORKSPACE/before-invalid-step"'
    for label, child in (
        ("no-shell", {"run": "true"}),
        ("run-with-empty-inputs", {"run": "true", "shell": "sh", "with": {}}),
        ("uses-with-shell", {"uses": "./missing", "shell": ""}),
        ("uses-with-directory", {"uses": "./missing", "working-directory": "some-path"}),
    ):
        for form, raw in (
            ("json", json.dumps({"runs": {"using": "composite", "steps": [
                {"run": touch, "shell": "sh"}, child,
            ]}})),
            ("yaml", "runs:\n  using: composite\n  steps:\n    - shell: sh\n      run: " + touch +
             "\n    - " + "\n      ".join(f"{key}: {json.dumps(value)}" for key, value in child.items()) + "\n"),
        ):
            cases.append((f"embedded-{label}-{form}", raw, {},
                          {"job": "failed", "step": "failed", "marker": "before-invalid-step", "executed": False}))

    cases.append((
        "embedded-empty-sequence", "runs: {using: composite, steps: []}\n", {},
        {"job": "succeeded", "step": "succeeded"},
    ))
    cases.append((
        "embedded-explicit-empty-shell",
        "runs:\n  using: composite\n  steps:\n    - shell: ''\n      run: " + touch + "\n", {},
        {"job": "succeeded", "step": "succeeded", "marker": "before-invalid-step", "executed": True},
    ))

    # All handlers pass through the same closed output-definition schema.
    # A description alone does not publish a key. An empty value does.
    for label, outputs in (
        ("unknown-output-field", {"OUT": {"Value": "wrong case"}}),
        ("missing-output-map", {"OUT": None}),
        ("output-list-description", {"OUT": {"description": []}}),
        ("output-context", {"OUT": {"value": "${{ hashFiles('*.txt') }}"}}),
        ("output-expression-in-description", {"OUT": {"description": "${{ github.ref }}"}}),
    ):
        runs = {"using": "node24", "main": "index.js"}
        cases.append((label, json.dumps({"outputs": outputs, "runs": runs}),
                      {"index.js": entrypoint("invalid-output-was-run")},
                      {"job": "failed", "step": "failed", "marker": "invalid-output-was-run", "executed": False}))
    for label, manifest in (
        ("output-scalar-yaml",
         "outputs:\n  meta: {description: only}\n  no-fields: {}\n  defined: {value: ''}\n"
         "  numeric: {value: 1.00}\n  flag: {value: true}\nruns: {using: composite, steps: []}\n"),
        ("output-scalar-json",
         json.dumps({"outputs": {"meta": {"description": "only"}, "no-fields": {},
                                 "defined": {"value": None}, "numeric": {"value": 1}, "flag": {"value": True}},
                     "runs": {"using": "composite", "steps": []}})),
    ):
        followup = script_step(
            "inspect-published-outputs",
            """python3 -c 'import json, os
assert json.loads(os.environ["FIELDS"]) == {"defined":"", "numeric":"1", "flag":"true"}'""",
            environment={"FIELDS": expression("toJSON(steps.manifest_smoke.outputs)")},
        )
        cases.append((label, manifest, {}, {
            "steps": [action_step({}), followup], "job": "succeeded", "step": "succeeded",
            "followup": "inspect-published-outputs", "followup_conclusion": "succeeded",
        }))

    # ActionRunner warns on exact deprecation hits before filling defaults.
    # It warns about unknown names after defaults, without dropping those keys.
    node_runs = {"using": "node24", "main": "index.js"}
    provided = {"second": "two", "unknown": "kept", "First": "one", "CASE": "folded", "extra": "tail"}
    marker = "input-order"
    payload = (
        "for (const [key, value] of Object.entries(" + json.dumps({**provided, "fallback": "defaulted"}) + ")) {\n"
        "  if (process.env['INPUT_' + key.toUpperCase()] !== value) process.exit(2);\n"
        "}\n" + entrypoint(marker)
    )
    masked = "private-input-note-341"
    declared = {
        "First": {"DEPRECATIONMESSAGE": "use fallback"},
        "second": {"deprecationMessage": "avoid " + masked},
        "case": {"deprecationMessage": "case must match exactly", "default": "${{ fromJSON('bad') }}"},
        "fallback": {"default": "defaulted"},
    }
    warnings = [
        "Input 'second' has been deprecated with message: avoid ***",
        "Input 'First' has been deprecated with message: use fallback",
    ]
    for label, fallback, success in (
        ("input-notices", "defaulted", True),
        ("input-notices-before-failing-default", "${{ fromJSON('bad') }}", False),
    ):
        inputs = {**declared, "fallback": {"default": fallback}}
        notices = warnings.copy()
        if success:
            notices.append("Unexpected input(s) 'unknown', 'extra', valid inputs are ['First', 'second', 'case', 'fallback']")
        result = "succeeded" if success else "failed"
        cases.append((label, json.dumps({"inputs": inputs, "runs": node_runs}), {"index.js": payload}, {
            "steps": [script_step("register-mask", f"echo '::add-mask::{masked}'"), action_step(provided)],
            "job": result, "step": result, "marker": marker, "executed": success,
            "warnings": notices, "masked": masked,
        }))

    for label, metadata in (
        ("invalid-deprecation-boolean", {"deprecationMessage": True}),
        ("invalid-deprecation-number", {"deprecationMessage": 23}),
        ("invalid-deprecation-null", {"deprecationMessage": None}),
        ("invalid-deprecation-sequence", {"deprecationMessage": []}),
        ("invalid-input-field", {"": "empty field name"}),
        ("invalid-repeated-input-field", {"note": True, "NOTE": False}),
        ("invalid-default-spelling", {"Default": "${{ github.ref }}"}),
        ("invalid-default-status", {"default": "${{ success() }}"}),
        ("invalid-default-inputs", {"default": "${{ inputs.other }}"}),
        ("invalid-default-steps", {"default": "${{ steps.example.outcome }}"}),
        ("invalid-default-env", {"default": "${{ false && env.MODE }}"}),
        ("invalid-default-secrets", {"default": "${{ secrets.name }}"}),
    ):
        cases.append((label, json.dumps({"inputs": {"flag": metadata}, "runs": node_runs}),
                      {"index.js": entrypoint("invalid-input-was-run")},
                      {"supplied": {"flag": "override"}, "job": "failed", "step": "failed",
                       "marker": "invalid-input-was-run", "executed": False}))
    cases.append((
        "yaml-deprecation-and-supplied-default",
        "inputs:\n  flag:\n    deprecationMessage: 'true'\n    default: ${{ hashFiles('*.js') }}\n"
        "runs:\n  using: node24\n  main: index.js\n",
        {"index.js": entrypoint("got-flag")},
        {"supplied": {"flag": "v"}, "job": "succeeded", "step": "succeeded",
         "marker": "got-flag", "executed": True,
         "warnings": ["Input 'flag' has been deprecated with message: true"]},
    ))

    cases.extend(interpolation_cases())
    observed = []
    with Server() as server:
        for label, manifest, files, expected in cases:
            observed.append(run_case(listener, server, node, label, manifest, files, expected))
    mismatches = [case for case in observed
                  if case["job"] != case["expected_job"] or case["step"] != case["expected_step"]
                  or (case["expected_outputs"] is not None and case["outputs"] != case["expected_outputs"])
                  or (case["expected_executed"] is not None and case["executed"] != case["expected_executed"])
                  or (case["expected_markers"] is not None and case["markers"] != case["expected_markers"])
                  or (case["expected_followup"] is not None and case["followup"] != case["expected_followup"])]
    if mismatches:
        raise SystemExit(f"action manifest outcome mismatches: {json.dumps(mismatches, sort_keys=True)}")
    print(f"Verified {len(cases)} action manifest jobs, step outcomes and entrypoints.")


if __name__ == "__main__":
    main()
