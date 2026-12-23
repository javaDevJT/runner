#!/usr/bin/env python3
"""Exercise the pinned remote builder on a disconnected guest with a read-only runner."""

import argparse
import hashlib
import os
from pathlib import Path
import socket
import ssl

from runner_fixture import PinnedAction, Server, download_actions, expression, mapping, run_fixture_job
from runner_oci import verify_image
from check_runner_mounted import HOME, HOOKS, TOOLS, check_mounts
from check_runner_commons import COMMONS, step


SETUP = PinnedAction(
    "docker/setup-buildx-action", "f87e5991a6d7451dcb8d9637bfbc97413f497069",
    "0c9de30d4e1da84876a40587553df15e4f7de91e159ef432d4ce6bf7435468e5",
)
BUILD = PinnedAction(
    "docker/build-push-action", "c3c9e263c25d99ce0380d002d59b67737d91b0dc",
    "7605b6f7980b3e193447dccb173686b4aec6f955933b5b54c89143c0d45bc7fc",
)
TLS = Path("/run/buildkit/tls")
ARCHIVES = Path("/ci/archives")
ACTIONS = (COMMONS, SETUP, BUILD)


def archive(pin):
    data = (ARCHIVES / f"{pin.commit}.tar.gz").read_bytes()
    if hashlib.sha256(data).hexdigest() != pin.checksum:
        raise RuntimeError(f"Unverified action archive for {pin.repository}")
    return data


def connection(client):
    context = ssl.create_default_context(cafile=TLS / "ca.pem")
    context.set_alpn_protocols(["h2"])
    # The server rejects a missing client certificate during the TLS 1.2 handshake.
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    if client:
        context.load_cert_chain(TLS / "client.pem", TLS / "client.key")
    with socket.create_connection(("buildkit", 1234), timeout=10) as raw:
        with context.wrap_socket(raw, server_hostname="buildkit") as conn:
            if conn.selected_alpn_protocol() != "h2":
                raise AssertionError("The BuildKit endpoint did not negotiate HTTP/2")


def build_steps():
    prepare = step(1, "context", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$(id -u):$(id -g)" = 1001:1001
test "$STARTED_HOOK" = ready
test ! -e /var/run/docker.sock
test ! -e /run/builder
test ! -w "$HOME"
mkdir -p "$DOCKER_CONFIG" "$BUILDX_CONFIG" context
cat > context/Dockerfile <<'DOCKERFILE'
FROM scratch
ARG REV
LABEL org.opencontainers.image.revision=$REV
COPY result /result
DOCKERFILE
printf '%s\n' "$GITHUB_SHA" > context/result
test -s context/result
""")
    setup = step(2, "builder", COMMONS.reference("actions/setup-private-buildkit"))
    inspect = step(3, "inspect", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$TLS_DIR" = /run/buildkit/tls
test -r "$TLS_DIR/client.key"
test ! -w "$TLS_DIR/client.key"
docker buildx inspect > "$RUNNER_TEMP/builder.txt"
grep -Eq '^Driver:[[:space:]]+remote$' "$RUNNER_TEMP/builder.txt"
grep -Fq tcp://buildkit:1234 "$RUNNER_TEMP/builder.txt"
printf 'step\n' >> "$RUNNER_TOOL_CACHE/trace"
""")
    inspect["environment"] = mapping(TLS_DIR=expression("steps.builder.outputs.tls_directory"))
    build = step(4, "build", BUILD.reference(), context="./context", platforms="linux/amd64",
                 outputs="type=local,dest=out\ntype=oci,dest=fixture.tar,compression=gzip",
                 push="false", provenance="false", sbom="false",
                 **{"build-args": expression("format('REV={0}', github.sha)")})
    verify = step(5, "verify", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test -s out/result
test "$(cat out/result)" = "$GITHUB_SHA"
test -n "$GITHUB_SHA"
test -s fixture.tar
printf 'verified=true\n' >> "$GITHUB_OUTPUT"
""")
    return [prepare, setup, inspect, build, verify]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", action="store_true", help="verify and stage action sources before boot")
    if parser.parse_args().stage:
        ARCHIVES.mkdir(mode=0o755)
        download_actions(ARCHIVES, *ACTIONS)
        return

    if set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("BuildKit fixture requires a disconnected guest")
    server = Server()
    files = check_mounts(server, buildkit=True)
    if os.geteuid() != 1001 or not os.statvfs(TLS).f_flag & os.ST_RDONLY:
        raise AssertionError("BuildKit job has the wrong identity or writable client files")
    connection(True)
    try:
        connection(False)
    except ssl.SSLError:
        pass
    else:
        raise AssertionError("BuildKit accepted a connection without a client certificate")
    print("BuildKit client certificate required", flush=True)
    context = {key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")}
    context["github"] = {"t": 2, "d": [
        {"k": "repository", "v": "acme/demo"}, {"k": "sha", "v": COMMONS.commit},
        {"k": "ref", "v": "refs/heads/main"},
    ]}
    server.reset(build_steps(), archives={p: archive(p) for p in ACTIONS}, contextData=context,
                 jobOutputs=mapping(verified=expression("steps.verify.outputs.verified"),
                                    digest=expression("steps.build.outputs.digest")))
    server.action_paths.add((SETUP.repository, SETUP.commit, ""))
    env = {
        "USER": "runner", "HOME": str(HOME), "TMPDIR": "/tmp", "RUNNER_ALLOW_RUNASROOT": "",
        "RUNNER_TOOL_CACHE": str(TOOLS), "AGENT_TOOLSDIRECTORY": str(TOOLS),
        "ACTIONS_RUNNER_HOOK_JOB_STARTED": str(HOOKS / "start.js"),
        "ACTIONS_RUNNER_HOOK_JOB_COMPLETED": str(HOOKS / "complete.js"),
        "DOCKER_CONFIG": "/tmp/docker", "BUILDX_CONFIG": "/tmp/buildx",
        "DOCKER_BUILD_SUMMARY": "false", "DOCKER_BUILD_RECORD_UPLOAD": "false",
    }
    try:
        with server:
            run_fixture_job(HOME, server, 700, "BuildKit", environment=env, mounted=True)
    except (AssertionError, RuntimeError) as exc:
        # Job output, annotations and transient client material stay inside the guest.
        raise AssertionError(f"BuildKit listener failed ({type(exc).__name__})") from None
    if server.complete.get("conclusion") != "succeeded":
        failures = [i for i, result in enumerate(server.complete.get("stepResults", []))
                    if result.get("conclusion") == "failed"]
        raise AssertionError(f"Remote builder job failed at record indices {failures}")
    if server.complete.get("outputs", {}).get("verified", {}).get("value") != "true":
        raise AssertionError("BuildKit did not return the expected file")
    verify_image(HOME / "_work/demo/demo/fixture.tar", server.complete["outputs"]["digest"]["value"], COMMONS.commit)
    if any(Path(env["BUILDX_CONFIG"], "instances").glob("*")):
        raise AssertionError("Buildx post action left a configured remote builder")
    if (TOOLS / "trace").read_text() != "start\nstep\ncomplete\n":
        raise AssertionError("Job hooks failed")
    if any((HOME / name).read_bytes() != data for name, data in files.items()):
        raise AssertionError("Builder job modified the mounted JIT registration")
    print("Verified Commons BuildKit over mutual TLS, local and OCI exports and post-action cleanup", flush=True)


if __name__ == "__main__":
    main()
