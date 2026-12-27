#!/usr/bin/env python3
"""Exercise actions/cache and setup-node against a loopback cache-v2 service."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import tarfile
import tempfile
from urllib.parse import urlsplit

from runner_fixture import (
    FIXTURE_TOKEN, PinnedAction, ResultsFixture, Server, action_step, checked_candidate, download_actions,
    download_verified, expression, link_or_copy, mapping, run_fixture_job,
)


CACHE = PinnedAction(
    "actions/cache", "55cc8345863c7cc4c66a329aec7e433d2d1c52a9",
    "a1cba4f9b8125ca18bfd117aefcd97ac16a3e57489ed1a3c26eb32f8fec2124d", "6.1.0",
)
SETUP_NODE = PinnedAction(
    "actions/setup-node", "949feb2413d6458794dcd2491c4babbbce0c15c1",
    "738f1f022b9004d05770ca7d294748ef37f40f977472ce978c1f3f74aaa45e34", "7.1.0",
)
NODE_VERSION = "26.13.1"
NODE_ARCHIVE = f"node-v{NODE_VERSION}-linux-x64.tar.xz"
NODE_SHA256 = "5c063e46bab0fbc1c17cc445d7ff129cbdcd0471be6ed83b6ab864f8143bc864"
CACHE_KEY = "offline-cache-v6.1.0-linux-x64"
CACHE_PATH = "cache-fixture/payload.bin"
CACHE_BYTES = b"actions-cache v6 offline fixture payload\n"


class CacheFixture(ResultsFixture):
    """Extend the runner fixture with only the cache-v2 routes used by these actions."""

    def do_PATCH(self):
        self.safe_route()

    def route(self):
        request = urlsplit(self.path)
        path = request.path
        method = self.command
        server = self.server

        rpc_prefix = "/twirp/github.actions.results.api.v1.CacheService/"
        if path.startswith(rpc_prefix):
            if self.headers.get("Authorization") != f"Bearer {FIXTURE_TOKEN}":
                raise AssertionError("expected synthetic runtime token for cache-v2 RPCs")
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            server.calls.append((method, path))
            server.cache_calls.append((method, path))
            if method != "POST":
                raise AssertionError(f"cache-v2 RPC used {method} {path}")
            request_body = json.loads(body or b"{}")
            method_name = path[len(rpc_prefix):]
            if method_name == "CreateCacheEntry":
                key = request_body.get("key")
                version = request_body.get("version")
                if key != server.expected_key or not version:
                    raise AssertionError(f"unexpected cache creation request: {request_body}")
                server.pending_cache = {"key": key, "version": version}
                server.cache_events.append("create")
                self.reply(200, {
                    "ok": True,
                    "signed_upload_url": f"{server.origin}/fixture-cache/upload",
                })
            elif method_name == "FinalizeCacheEntryUpload":
                pending = server.pending_cache
                if (not pending or request_body.get("key") != pending["key"] or
                        request_body.get("version") != pending["version"] or server.uploaded_archive is None):
                    raise AssertionError(f"unexpected cache finalization request: {request_body}")
                size = int(request_body.get("size_bytes", -1))
                if size != len(server.uploaded_archive):
                    raise AssertionError(f"cache upload size mismatch: {size} != {len(server.uploaded_archive)}")
                server.saved_cache = {**pending, "archive": server.uploaded_archive}
                server.cache_events.append("finalize")
                self.reply(200, {"ok": True})
            elif method_name == "GetCacheEntryDownloadURL":
                saved = server.saved_cache
                key = request_body.get("key")
                version = request_body.get("version")
                if key != server.expected_key or not version:
                    raise AssertionError("unexpected cache lookup key or version")
                if not saved or key != saved["key"] or version != saved["version"]:
                    server.cache_events.append("miss")
                    self.reply(200, {"ok": False})
                    return
                server.cache_events.append("lookup")
                self.reply(200, {
                    "ok": True,
                    "signed_download_url": f"{server.origin}/fixture-cache/download",
                    "matched_key": saved["key"],
                })
            else:
                raise AssertionError(f"unexpected cache-v2 RPC {method_name}")
            return

        if path == "/fixture-cache/upload":
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            server.calls.append((method, path))
            server.cache_calls.append((method, path))
            if method not in {"PUT", "PATCH", "POST"} or not server.pending_cache:
                raise AssertionError(f"unexpected cache upload request: {method} {path}")
            server.uploaded_archive = body
            server.cache_events.append("upload")
            self.reply(201)
            return

        if path == "/fixture-cache/download":
            server.calls.append((method, path))
            server.cache_calls.append((method, path))
            if method != "GET" or not server.saved_cache:
                raise AssertionError(f"unexpected cache download request: {method} {path}")
            body = server.saved_cache["archive"]
            server.cache_events.append("download")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        super().route()


class CacheServer(Server):
    def __init__(self):
        super().__init__(CacheFixture)

    def reset(self, steps, *, expected_key=CACHE_KEY, saved_cache=None, **job_options):
        super().reset(
            steps,
            variables={"actions_uses_cache_service_v2": {"value": "true"}},
            resources={"endpoints": [{
                "name": "SystemVssConnection",
                "url": f"{self.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                "data": {"ResultsServiceUrl": self.origin},
            }]},
            contextData={
                "github": {"t": 2, "d": [
                    {"k": "repository", "v": "acme/demo"},
                    {"k": "event_name", "v": "push"},
                    {"k": "ref", "v": "refs/heads/main"},
                ]},
                **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")},
            },
            **job_options,
        )
        self.expected_key = expected_key
        self.cache_calls = []
        self.cache_events = []
        self.pending_cache = None
        self.uploaded_archive = None
        self.saved_cache = saved_cache


def cache_steps():
    save = {
        "type": 4, "id": "00000000-0000-0000-0000-000000000001",
        "contextName": "save", "displayName": "Save cache",
        "condition": "success()", "reference": CACHE.reference("save"),
        "inputs": mapping(path=CACHE_PATH, key=CACHE_KEY),
    }
    clear = {
        "type": 4, "id": "00000000-0000-0000-0000-000000000002",
        "contextName": "clear", "displayName": "Clear before restore",
        "condition": "success()", "reference": {"type": 3},
        "inputs": mapping(script=(
            "set -eu\n"
            f"rm -f {CACHE_PATH}\n"
            f"test ! -e {CACHE_PATH}\n"
        ), shell="bash"),
    }
    restore = {
        "type": 4, "id": "00000000-0000-0000-0000-000000000003",
        "contextName": "restore", "displayName": "Restore cache",
        "condition": "success()", "reference": CACHE.reference("restore"),
        "inputs": mapping(path=CACHE_PATH, key=CACHE_KEY),
    }
    verify = {
        "type": 4, "id": "00000000-0000-0000-0000-000000000004",
        "contextName": "verify", "displayName": "Verify restored cache and outputs",
        "condition": "success()", "reference": {"type": 3},
        "inputs": mapping(script=(
            "set -e\n"
            'printf "cache-hit=%s primary=%s matched=%s\\n" "${CACHE_HIT-<unset>}" '
            '"${CACHE_PRIMARY_KEY-<unset>}" "${CACHE_MATCHED_KEY-<unset>}" >&2\n'
            f"ls -l {CACHE_PATH} >&2 || true\n"
            f"test \"$(cat {CACHE_PATH})\" = 'actions-cache v6 offline fixture payload'\n"
            'test "$CACHE_HIT" = true\n'
            f'test "$CACHE_PRIMARY_KEY" = {CACHE_KEY}\n'
            f'test "$CACHE_MATCHED_KEY" = {CACHE_KEY}\n'
            f"printf 'payload=%s\\nhit=%s\\nprimary=%s\\nmatched=%s\\n' "
            f'"$(cat {CACHE_PATH})" "$CACHE_HIT" "$CACHE_PRIMARY_KEY" "$CACHE_MATCHED_KEY" > cache-fixture/report.txt\n'
        ), shell="bash"),
        "environment": mapping(
            CACHE_HIT=expression("steps.restore.outputs.cache-hit"),
            CACHE_PRIMARY_KEY=expression("steps.restore.outputs.cache-primary-key"),
            CACHE_MATCHED_KEY=expression("steps.restore.outputs.cache-matched-key"),
        ),
    }
    return [save, clear, restore, verify]


def run_listener(listener, archives, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-cache-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)
        payload = workspace / CACHE_PATH
        payload.parent.mkdir(parents=True, exist_ok=True)
        payload.write_bytes(CACHE_BYTES)

        server.reset(
            cache_steps(), archives=archives,
            jobOutputs=mapping(
                hit=expression("steps.restore.outputs.cache-hit"),
                primary=expression("steps.restore.outputs.cache-primary-key"),
                matched=expression("steps.restore.outputs.cache-matched-key"),
            ),
        )
        run_fixture_job(root, server, timeout, f"{listener}/cache", github_url="https://github.com/acme/demo")
        if server.complete.get("conclusion") != "succeeded":
            step_logs = "\n".join(log.decode("utf-8", "replace") for log in server.result_logs)[-2500:]
            raise RuntimeError(f"{listener}: job concluded {server.complete.get('conclusion')}; "
                               f"steps {server.complete.get('stepResults')}; cache events {server.cache_events}; "
                               f"cache calls {server.cache_calls}; "
                               f"step logs {step_logs.replace(FIXTURE_TOKEN, '[fixture token]')}")

        report = workspace / "cache-fixture/report.txt"
        expected_report = (
            f"payload={CACHE_BYTES.decode().rstrip()}\n"
            f"hit=true\nprimary={CACHE_KEY}\nmatched={CACHE_KEY}\n"
        )
        if not report.is_file() or report.read_text() != expected_report:
            raise AssertionError(f"{listener}: restored file/report mismatch: "
                                 f"{report.read_text() if report.is_file() else '<missing>'!r}")
        outputs = server.complete.get("outputs", {})
        selected = {key: outputs.get(key, {}).get("value") for key in ("hit", "primary", "matched")}
        expected_outputs = {"hit": "true", "primary": CACHE_KEY, "matched": CACHE_KEY}
        if selected != expected_outputs:
            raise AssertionError(f"{listener}: expected cache outputs {expected_outputs}, observed {selected}")
        expected_events = ["create", "upload", "finalize", "lookup", "download"]
        if server.cache_events != expected_events:
            raise AssertionError(f"{listener}: expected cache-v2 flow {expected_events}, observed {server.cache_events}")
        if not server.saved_cache or server.saved_cache["archive"] != server.uploaded_archive:
            raise AssertionError(f"{listener}: cache-v2 archive was not saved and served back byte-for-byte")
        return {"outputs": selected, "restored_bytes": len(CACHE_BYTES), "cache_v2_events": server.cache_events}


def node_cache_jobs(listener, server, action, distribution, timeout):
    """Verify npm cache post-save and restore across two separate listener installations."""
    lock = b'{"name":"example","lockfileVersion":3,"packages":{"":{"name":"example"}}}\n'
    # hashFiles hashes the concatenation of the raw per-file digests.
    digest = hashlib.sha256(hashlib.sha256(lock).digest()).hexdigest()
    key = f"node-cache-Linux-x64-npm-{digest}"
    with tempfile.TemporaryDirectory(prefix="runner-setup-cache-") as temporary:
        base = Path(temporary)
        tools = base / "tools"
        node = tools / "node" / NODE_VERSION / "x64"
        node.parent.mkdir(parents=True)
        with tarfile.open(distribution, "r:xz") as archive:
            archive.extractall(base, filter="data")
        (base / NODE_ARCHIVE.removesuffix(".tar.xz")).rename(node)
        (node.parent / "x64.complete").touch()
        npm_cache = base / "npm-cache"
        saved = None
        evidence = []
        for name, hit, events in (
            ("fill", "false", ["miss", "create", "upload", "finalize"]),
            ("restore", "true", ["lookup", "download"]),
        ):
            root = base / name / "runner"
            shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
            project = root / "_work/demo/demo/app"
            project.mkdir(parents=True)
            (project / "package-lock.json").write_bytes(lock)
            (project / "package.json").write_text('{"name":"example","private":true}\n')
            setup = action_step(1, "setup", SETUP_NODE.reference(), **{
                "node-version": NODE_VERSION, "cache": "npm", "cache-dependency-path": "app/package-lock.json",
                "token": "",
            })
            verify = action_step(2, "verify", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$HIT" = "$EXPECTED_HIT"
test "$SELECTED" = "v$EXPECTED_NODE"
test "$(node --version)" = "$SELECTED"
test "$(command -v npm)" = "$RUNNER_TOOL_CACHE/node/$EXPECTED_NODE/x64/bin/npm"
test "$(npm config get cache)" = "$npm_config_cache"
cd app
npm ci --offline --ignore-scripts --no-fund --no-audit
if [ "$HIT" = true ]; then
  test "$(cat "$npm_config_cache/probe")" = 'cache payload'
else
  test ! -e "$npm_config_cache/probe"
  mkdir -p "$npm_config_cache"
  printf 'cache payload\n' > "$npm_config_cache/probe"
fi
""")
            verify["environment"] = mapping(
                HIT=expression("steps.setup.outputs.cache-hit"), EXPECTED_HIT=hit,
                SELECTED=expression("steps.setup.outputs.node-version"), EXPECTED_NODE=NODE_VERSION,
            )
            server.reset([setup, verify], archives={SETUP_NODE: action}, saved_cache=saved, expected_key=key,
                         jobOutputs=mapping(hit=expression("steps.setup.outputs.cache-hit")))
            run_fixture_job(root, server, timeout, f"setup-node {name}", github_url="https://github.com/acme/demo",
                            environment={"RUNNER_TOOL_CACHE": str(tools), "npm_config_cache": str(npm_cache),
                                         "npm_config_offline": "true", "npm_config_update_notifier": "false"})
            result = server.complete
            selected = result.get("outputs", {}).get("hit", {}).get("value")
            if result["conclusion"] != "succeeded" or selected != hit or server.cache_events != events:
                raise AssertionError(f"setup-node {name} failed, hit={selected}, events={server.cache_events}")
            if not server.saved_cache or not server.saved_cache["archive"]:
                raise AssertionError("missing saved npm cache archive")
            saved = server.saved_cache
            evidence.append({"hit": selected, "events": server.cache_events})
            # Force the second worker to retrieve the payload through the cache service.
            shutil.rmtree(npm_cache)
        return {"node_version": NODE_VERSION, "jobs": evidence}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    if not Path(os.environ.get("NODE", "")).is_file():
        parser.error("set NODE to the supplied Node executable")

    with tempfile.TemporaryDirectory(prefix="actions-cache-action-") as temporary, CacheServer() as server:
        archives = download_actions(temporary, CACHE, SETUP_NODE)
        result = run_listener(listener, {CACHE: archives[CACHE]}, server, args.timeout)
        distribution = Path(temporary) / NODE_ARCHIVE
        download_verified(distribution, f"https://nodejs.org/dist/v{NODE_VERSION}/{NODE_ARCHIVE}", NODE_SHA256)
        npm = node_cache_jobs(listener, server, archives[SETUP_NODE], distribution, args.timeout)
    print(json.dumps({
        "case": f"actions-cache-v{CACHE.version}-save-restore-v2",
        "commit": CACHE.commit,
        "sha256": CACHE.checksum,
        "passed": True,
        "run": result,
    }, sort_keys=True))
    print(json.dumps({
        "case": "setup-node-npm-cache-v2",
        "commit": SETUP_NODE.commit,
        "sha256": SETUP_NODE.checksum,
        "node_sha256": NODE_SHA256,
        "passed": True,
        **npm,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
