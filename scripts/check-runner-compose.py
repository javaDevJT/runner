#!/usr/bin/env python3
"""Run the pinned Compose setup action against loopback-only dependencies."""

import argparse
import copy
import http.server
import io
import json
import os
import shutil
import tarfile
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlsplit

from runner_fixture import (
    FIXTURE_TOKEN,
    PinnedAction,
    ResultsFixture,
    Server,
    checked_candidate,
    download_verified,
    link_or_copy,
    mapping,
    run_fixture_job,
)


COMPOSE_ACTION = PinnedAction(
    "docker/setup-compose-action",
    "54042514f505b273907334ae2b9cdbb9a0213c1a",
    "aa6c516e68576af8312d8c7d438ffeee853790b302c7aba57aa08031a0c701fd",
)
COMPOSE_VERSION = "v5.8.1"
COMPOSE_BINARY_SHA256 = "cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359"
COMPOSE_BINARY_NAME = "docker-compose-linux-x86_64"
RELEASE_METADATA_PATH = "/raw/docker/actions-toolkit/main/.github/compose-releases.json"
COMPOSE_BINARY_PATH = f"/compose/releases/download/{COMPOSE_VERSION}/{COMPOSE_BINARY_NAME}"


class ComposeFixture(ResultsFixture):
    """Serve only the pinned release metadata and binary requested by the action."""

    def route(self):
        path = urlsplit(self.path).path
        if self.command == "GET" and path == RELEASE_METADATA_PATH:
            self.server.calls.append((self.command, path))
            body = json.dumps({COMPOSE_VERSION: {"tag_name": COMPOSE_VERSION}}, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.command == "GET" and path == COMPOSE_BINARY_PATH:
            self.server.calls.append((self.command, path))
            body = self.server.compose_binary
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            super().route()


class BlockExternalProxyHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reject(self):
        self.server.requests.append((self.command, self.path))
        body = b"external network access is disabled in this fixture"
        self.send_response(403)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_CONNECT = reject
    do_DELETE = reject
    do_GET = reject
    do_HEAD = reject
    do_OPTIONS = reject
    do_PATCH = reject
    do_POST = reject
    do_PUT = reject


class BlockExternalProxy(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), BlockExternalProxyHandler)
        self.requests = []
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.shutdown()
        self.thread.join()
        self.server_close()

    def __exit__(self, *_):
        self.close()


def loopback_action_archive(archive_bytes, origin):
    """Redirect the published action's two download bases to the local fixture."""
    replacements = {
        b"https://raw.githubusercontent.com": f"{origin}/raw".encode(),
        b"https://github.com/docker/compose/releases/download/v%s/%s":
            f"{origin}/compose/releases/download/v%s/%s".encode(),
    }
    input_archive = io.BytesIO(archive_bytes)
    output_archive = io.BytesIO()
    seen = {needle: 0 for needle in replacements}
    with tarfile.open(fileobj=input_archive, mode="r:gz") as source:
        members = source.getmembers()
        with tarfile.open(fileobj=output_archive, mode="w:gz") as target:
            for member in members:
                data = source.extractfile(member).read() if member.isfile() else None
                if member.isfile() and member.name.endswith("/dist/index.cjs"):
                    for needle, replacement in replacements.items():
                        seen[needle] += data.count(needle)
                        data = data.replace(needle, replacement)
                    member = copy.copy(member)
                    member.size = len(data)
                target.addfile(member, io.BytesIO(data) if data is not None else None)
    if any(count != 1 for count in seen.values()):
        raise RuntimeError(f"unexpected published action download bases: {seen}")
    return output_archive.getvalue()


def steps():
    # setup-compose-action chooses the plugin whenever the Docker CLI is
    # on PATH, including on BuildKit workers without a local daemon.
    verify_script = r"""set -eu
if command -v docker >/dev/null; then
    binary="$DOCKER_CONFIG/cli-plugins/docker-compose"
    version=(docker compose version)
else
    binary=$(command -v compose)
    version=(compose version)
fi
test -x "$binary"
printf '%s  %s\n' "$EXPECTED_SHA256" "$binary" | sha256sum --check --status
reported=$("${version[@]}")
test "$reported" = "Docker Compose version $EXPECTED_VERSION"
"""
    setup = {
        "type": 4,
        "id": "00000000-0000-0000-0000-000000000101",
        "name": "setup-compose",
        "contextName": "setup-compose",
        "displayName": "Set up Docker Compose",
        "condition": "success()",
        "reference": COMPOSE_ACTION.reference(),
        "inputs": mapping(version=COMPOSE_VERSION, **{"cache-binary": "false"}),
    }
    verify = {
        "type": 4,
        "id": "00000000-0000-0000-0000-000000000102",
        "name": "verify-compose",
        "contextName": "verify-compose",
        "displayName": "Use the installed Compose binary",
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(shell="bash", script=verify_script),
        "environment": mapping(EXPECTED_VERSION=COMPOSE_VERSION, EXPECTED_SHA256=COMPOSE_BINARY_SHA256),
    }
    return [setup, verify]


def run_listener(listener, source_archive, compose_binary, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-compose-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        with BlockExternalProxy() as proxy, Server(ComposeFixture) as server:
            server.compose_binary = compose_binary
            action_archive = loopback_action_archive(source_archive, server.origin)
            server.reset(
                steps(),
                archives={COMPOSE_ACTION: action_archive},
                variables={"system.github.results_endpoint": {"value": f"{server.origin}/"}},
                resources={"endpoints": [{
                    "name": "SystemVssConnection",
                    "url": f"{server.origin}/run/",
                    "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                    "data": {"ResultsServiceUrl": f"{server.origin}/"},
                }]},
            )
            proxy_url = f"http://127.0.0.1:{proxy.server_port}"
            environment = {
                "DOCKER_HOST": f"unix://{root / 'missing-docker.sock'}",
                "DOCKER_CONFIG": str(root / "docker-config"),
                "HTTP_PROXY": proxy_url,
                "HTTPS_PROXY": proxy_url,
                "http_proxy": proxy_url,
                "https_proxy": proxy_url,
                "NO_PROXY": "localhost,127.0.0.1",
                "no_proxy": "localhost,127.0.0.1",
            }
            run_fixture_job(root, server, timeout, "docker-compose", environment=environment)

            if server.complete.get("conclusion") != "succeeded":
                failures = [i for i, result in enumerate(server.complete.get("stepResults", []))
                            if result.get("conclusion") == "failed"]
                raise AssertionError(f"Compose setup job failed at record indices {failures}")
            results = server.complete.get("stepResults", [])
            action_results = [result for result in results
                              if result.get("action_name") == COMPOSE_ACTION.repository]
            consumer_results = [result for result in results if result.get("action_name") == "bash"]
            if len(action_results) != 2 or any(result.get("conclusion") != "succeeded" for result in action_results):
                raise AssertionError(f"expected successful Compose main and post steps, got {action_results}")
            if len(consumer_results) != 1 or consumer_results[0].get("conclusion") != "succeeded":
                raise AssertionError(f"expected one successful Compose consumer step, got {consumer_results}")
            if not (results.index(action_results[0]) < results.index(consumer_results[0]) < results.index(action_results[1])):
                raise AssertionError("Compose post step did not run after the downstream consumer")
            main_logs = server.log_blobs.get(action_results[0].get("external_id"), b"").decode(errors="replace")
            post_logs = server.log_blobs.get(action_results[1].get("external_id"), b"").decode(errors="replace")
            if f"Docker Compose version {COMPOSE_VERSION}" not in main_logs:
                raise AssertionError("Compose version output was not reported by the action")
            if "State not set" not in post_logs:
                raise AssertionError("Compose post hook did not observe the disabled cache state")
            requests = [(method, path) for method, path in server.calls
                        if path in {RELEASE_METADATA_PATH, COMPOSE_BINARY_PATH}]
            if requests != [("GET", RELEASE_METADATA_PATH), ("GET", COMPOSE_BINARY_PATH)]:
                raise AssertionError(f"unexpected Compose download or post-hook requests: {requests}")
            if proxy.requests:
                raise AssertionError("Compose job attempted a request through the deny proxy")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-compose-source-") as temporary:
        action_archive = COMPOSE_ACTION.download(temporary)
        compose_file = Path(temporary) / COMPOSE_BINARY_NAME
        download_verified(
            compose_file,
            f"https://github.com/docker/compose/releases/download/{COMPOSE_VERSION}/{COMPOSE_BINARY_NAME}",
            COMPOSE_BINARY_SHA256,
        )
        run_listener(listener, action_archive, compose_file.read_bytes(), args.timeout)
    print(json.dumps({"case": "remote-actions-docker-compose", "passed": True}))


if __name__ == "__main__":
    main()
