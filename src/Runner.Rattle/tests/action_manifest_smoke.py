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

from runner_fixture import PinnedAction, Server, link_or_copy, mapping, run_fixture_job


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


def action_step(supplied):
    return {
        "type": 4,
        "id": STEP_ID,
        "name": "manifest smoke action",
        "contextName": "manifest-smoke",
        "displayName": "manifest smoke action",
        "condition": "success()",
        "reference": ACTION.reference(),
        "inputs": mapping(**supplied),
    }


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
    server.reset([action_step(expected.get("supplied", {}))], archives={ACTION: archive(manifest, files)})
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

    complete = server.complete
    assert complete is not None, f"{label}: listener did not submit job completion"
    results = complete.get("stepResults", [])
    assert len(results) >= 3, f"{label}: missing worker results: {complete}; listener output: {output}"
    matches = [item for item in results
               if item.get("name") == "manifest smoke action" or item.get("action_name") == ACTION.repository]
    assert len(matches) == 1, (label, results)
    action_result = matches[0]
    annotation = action_result.get("annotations", [])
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
    }


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 -B tests/action_manifest_smoke.py /path/to/listener")
    listener = Path(sys.argv[1]).resolve(strict=True)
    if not listener.is_file() or listener.name != "Runner.Listener":
        raise SystemExit("listener must name the package's bin/Runner.Listener")
    node = listener.parent.parent / "externals/node24/bin/node"
    if not node.is_file():
        raise SystemExit(f"missing bundled Node.js: {node}")

    # The C# action schema, legacy YamlObjectReader and TemplateReader.Validate
    # are pinned in tests/proof_sources.py. The independent yaml_values and
    # manifest_scalars models leave NumberToken's G15 conversion to the host.
    os.environ["NODE"] = str(node)
    cases = [
        (
            "main-ordinary-literal",
            "name: ordinary entrypoint\nruns:\n  using: node24\n  main: main.js\n",
            {"main.js": entrypoint("entrypoint-ran")},
            {"job": "succeeded", "step": "succeeded", "marker": "entrypoint-ran", "executed": True},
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
    ]

    observed = []
    with Server() as server:
        for label, manifest, files, expected in cases:
            observed.append(run_case(listener, server, node, label, manifest, files, expected))
    mismatches = [case for case in observed
                  if case["job"] != case["expected_job"] or case["step"] != case["expected_step"]
                  or (case["expected_outputs"] is not None and case["outputs"] != case["expected_outputs"])
                  or (case["expected_executed"] is not None and case["executed"] != case["expected_executed"])]
    if mismatches:
        raise SystemExit(f"action manifest outcome mismatches: {json.dumps(mismatches, sort_keys=True)}")
    print(f"Verified {len(cases)} action manifest jobs, step outcomes and entrypoints.")


if __name__ == "__main__":
    main()
