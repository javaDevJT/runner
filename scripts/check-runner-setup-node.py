#!/usr/bin/env python3
"""Run pinned actions/setup-node against the same offline job on two listeners."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tarfile
import tempfile
import subprocess

from runner_fixture import Server, jit_config, link_or_copy

ACTION_COMMIT = "8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce"
ACTION_URL = f"https://codeload.github.com/actions/setup-node/tar.gz/{ACTION_COMMIT}"
ACTION_SHA256 = "c32737d17d12805ff388f890a43e80beceedda3108008c74e507a4998d399e42"


def mapping(**values):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in values.items()]}


def expression(text):
    return {"type": 3, "expr": text}


def download_action(destination):
    archive_path = destination.parent / "setup-node.tar.gz"
    subprocess.run(["curl", "--disable", "--fail", "--proto", "=https", "--location", "--silent", "--show-error",
                    "--retry", "3", "--connect-timeout", "15", "--max-time", "90", "--output", str(archive_path),
                    ACTION_URL], check=True)
    archive_data = archive_path.read_bytes()
    if hashlib.sha256(archive_data).hexdigest() != ACTION_SHA256:
        raise RuntimeError("pinned setup-node archive checksum mismatch")
    with tarfile.open(fileobj=io.BytesIO(archive_data), mode="r:gz") as archive:
        root = archive.getnames()[0].split("/")[0]
        version = None
        for member in archive.getmembers():
            relative = member.name[len(root) + 1:] if member.name.startswith(root + "/") else ""
            if not member.isfile() or not (relative in {"action.yml", "package.json"} or relative.startswith("dist/")
                                           or (relative.startswith(".github/") and relative.endswith(".json"))):
                continue
            if ".." in Path(relative).parts or Path(relative).is_absolute():
                raise RuntimeError("unsafe path in setup-node archive")
            data = archive.extractfile(member).read()
            path = destination / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            if relative == "package.json":
                version = json.loads(data)["version"]
    if version != "7.2.0" or not (destination / "action.yml").is_file():
        raise RuntimeError(f"unexpected setup-node action at pinned commit: version {version!r}")


def run_listener(listener, action_root, node, node_version, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-setup-node-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)
        shutil.copytree(action_root, workspace / "setup-node")

        tool_root = root / "_work/_tool"
        tool_dir = tool_root / "node" / node_version / "x64"
        (tool_dir / "bin").mkdir(parents=True)
        shutil.copy2(node, tool_dir / "bin/node")
        (tool_dir.parent / "x64.complete").touch()

        first = {
            "type": 4, "id": "00000000-0000-0000-0000-000000000001",
            "contextName": "setup", "displayName": "Setup Node.js",
            "condition": "success()", "reference": {"type": 1, "repositoryType": "self", "path": "setup-node"},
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
        server.reset([first, verify], jobOutputs=mapping(version=expression("steps.setup.outputs.node-version")))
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
                raise RuntimeError(f"{listener}: setup-node job timed out; calls {server.calls[-12:]}") from None
        if server.errors:
            raise RuntimeError(f"{listener}: fixture failed: {server.errors[0]}")
        if child.returncode or not server.complete:
            raise RuntimeError(f"{listener}: exit {child.returncode}, calls {server.calls[-12:]}, "
                               f"output {output[-1800:].replace(config, '[fixture config]')}")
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
    listeners = [args.baseline.resolve(), args.rattle.resolve()]
    for listener in listeners:
        if not listener.is_file() or listener.parts[-2:] != ("bin", "Runner.Listener"):
            parser.error("pass the bin/Runner.Listener of each extracted package")
        if any((listener.parent.parent / item).exists() for item in
               (".runner", ".credentials", ".credentials_rsaparams", ".runner-rattle", "_diag", "_work")):
            parser.error(f"use fresh runner packages without configuration, work or diagnostics: {listener.parent.parent}")
    if listeners[0].samefile(listeners[1]):
        parser.error("the baseline and Rattle must be different executables")
    node = Path(os.environ.get("NODE", "")).resolve()
    if not node.is_file():
        parser.error("set NODE to the supplied Node executable")
    node_version = subprocess.check_output([node, "--version"], text=True).strip().removeprefix("v")
    with tempfile.TemporaryDirectory(prefix="setup-node-action-") as temporary, Server() as server:
        action_root = Path(temporary) / "action"
        download_action(action_root)
        results = [run_listener(listener, action_root, node, node_version, server, args.timeout) for listener in listeners]
    if results[0] != results[1]:
        raise AssertionError(f"official and Rattle results differ: {results[0]} vs {results[1]}")
    print(json.dumps({"case": "actions-setup-node-v7.2.0", "commit": ACTION_COMMIT,
                      "matched": True, "node_version": node_version, **results[0]}, sort_keys=True))


if __name__ == "__main__":
    main()
