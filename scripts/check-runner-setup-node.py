#!/usr/bin/env python3
"""Run pinned actions/setup-node against the same offline job on two listeners."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from runner_fixture import (
    PinnedAction, Server, checked_listeners, download_actions, expression, link_or_copy, mapping, run_fixture_job,
)

SETUP_NODE = PinnedAction(
    "actions/setup-node", "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce",
    "c32737d17d12805ff388f890a43e80beceedda3108008c74e507a4998d399e42", "7.2.0",
)


def run_listener(listener, archives, node, node_version, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-setup-node-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)

        tool_root = root / "_work/_tool"
        tool_dir = tool_root / "node" / node_version / "x64"
        (tool_dir / "bin").mkdir(parents=True)
        shutil.copy2(node, tool_dir / "bin/node")
        (tool_dir.parent / "x64.complete").touch()

        first = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000001",
            "contextName": "setup", "displayName": "Setup Node.js",
            "condition": "success()", "reference": SETUP_NODE.reference(),
            "inputs": mapping(**{"node-version": node_version, "architecture": "x64",
                                 "package-manager-cache": "false", "token": ""}),
        }
        verify = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000002",
            "contextName": "verify", "displayName": "Verify setup-node output",
            "condition": "success()", "reference": {"type": 3},
            "inputs": mapping(script=(
                'set -eu\n'
                'test "$SETUP_NODE_VERSION" = "$EXPECTED_NODE_VERSION"\n'
                'test "$(node --version)" = "$EXPECTED_NODE_VERSION"\n'
                'resolved="$(command -v node)"\n'
                'test "$resolved" = "$EXPECTED_NODE_PATH"\n'
                'relative="${resolved#"$RUNNER_TOOL_CACHE"/}"\n'
                'printf "node=%s\\nresolved=%s\\noutput=%s\\n" '
                '"$(node --version)" "$relative" "$SETUP_NODE_VERSION" > setup-node.txt\n'
            ), shell="bash"),
            "environment": mapping(SETUP_NODE_VERSION=expression("steps.setup.outputs.node-version"),
                                   EXPECTED_NODE_VERSION="v" + node_version,
                                   EXPECTED_NODE_PATH=str(tool_dir / "bin/node")),
        }
        server.reset([first, verify], archives=archives,
                     jobOutputs=mapping(version=expression("steps.setup.outputs.node-version")))
        run_fixture_job(root, server, timeout, f"{listener}/setup-node")
        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: job concluded {server.complete.get('conclusion')}; "
                               f"steps {server.complete.get('stepResults')}")
        report = workspace / "setup-node.txt"
        if not report.is_file():
            raise RuntimeError(f"{listener}: follow-up step did not write its report")
        trace = report.read_text()
        expected_trace = f"node=v{node_version}\nresolved=node/{node_version}/x64/bin/node\noutput=v{node_version}\n"
        outputs = server.complete.get("outputs", {})
        selected = outputs.get("version", {}).get("value")
        if trace != expected_trace or selected != f"v{node_version}":
            raise AssertionError(f"{listener}: expected output {expected_trace!r} and v{node_version!r}, "
                                 f"observed {trace!r} and {selected!r}")
        return {"output": selected, "trace": trace}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listeners = checked_listeners(parser, args)
    node = Path(os.environ.get("NODE", "")).resolve()
    if not node.is_file():
        parser.error("set NODE to the supplied Node executable")
    node_version = subprocess.check_output([node, "--version"], text=True).strip().removeprefix("v")
    with tempfile.TemporaryDirectory(prefix="setup-node-action-") as temporary, Server() as server:
        archives = download_actions(temporary, SETUP_NODE)
        results = [run_listener(listener, archives, node, node_version, server, args.timeout) for listener in listeners]
    if results[0] != results[1]:
        raise AssertionError(f"official and Rattle results differ: {results[0]} vs {results[1]}")
    print(json.dumps({"case": f"actions-setup-node-v{SETUP_NODE.version}", "commit": SETUP_NODE.commit,
                      "matched": True, "node_version": node_version, **results[0]}, sort_keys=True))


if __name__ == "__main__":
    main()
