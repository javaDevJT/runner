#!/usr/bin/env python3
"""Exercise the pinned remote builder on a disconnected guest with a read-only runner."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import socket
import ssl

from runner_fixture import (
    COMMONS, PinnedAction, ResultsFixture, Server, action_step as step, download_actions, expression,
    mapping, run_fixture_job,
)
from runner_oci import fixture_tls, verify_cli_image, verify_image, verify_registry
from check_runner_mounted import HOME, HOOKS, TOOLS, check_mounts


SETUP = PinnedAction(
    "docker/setup-buildx-action", "f87e5991a6d7451dcb8d9637bfbc97413f497069",
    "0c9de30d4e1da84876a40587553df15e4f7de91e159ef432d4ce6bf7435468e5",
)
BUILD = PinnedAction(
    "docker/build-push-action", "c3c9e263c25d99ce0380d002d59b67737d91b0dc",
    "7605b6f7980b3e193447dccb173686b4aec6f955933b5b54c89143c0d45bc7fc",
)
LOGIN = PinnedAction(
    "docker/login-action", "8aa5831fb8d48d8f76594c7ddde61ae58019f550",
    "10948ad096ff5c98c551a25f308f088e868c87349d893a33781f3f29a6493fd2",
)
SECOND_LOGIN = PinnedAction(
    "docker/login-action", "dbcb813823bdd20940b903addbd779551569679f",
    "7c1ac472aecb458d6ea87c98952f17056f7a9d0c9aea00bcacf490e48c2bbd15",
)
TLS = Path("/run/buildkit/tls")
ARCHIVES = Path("/ci/archives")
ACTIONS = (COMMONS, SETUP, BUILD, LOGIN, SECOND_LOGIN)


def archive(pin):
    data = (ARCHIVES / f"{pin.commit}.tar.gz").read_bytes()
    if hashlib.sha256(data).hexdigest() != pin.checksum:
        raise RuntimeError(f"Unverified action archive for {pin.repository}")
    return data


def connection(client):
    context = fixture_tls(TLS / "ca.pem")
    context.set_alpn_protocols(["h2"])
    if client:
        context.load_cert_chain(TLS / "client.pem", TLS / "client.key")
    with socket.create_connection(("buildkit", 1234), timeout=10) as raw:
        with context.wrap_socket(raw, server_hostname="buildkit") as conn:
            if conn.selected_alpn_protocol() != "h2":
                raise AssertionError("The BuildKit endpoint did not negotiate HTTP/2")
            # TLS 1.3 can deliver a certificate rejection on the first read.
            # Require the server's HTTP/2 SETTINGS frame before calling this a success.
            conn.sendall(b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n" + b"\0\0\0\x04\0\0\0\0\0")
            with conn.makefile("rb") as stream:
                header = stream.read(9)
            if header[3:] != b"\x04\0\0\0\0\0":
                raise AssertionError("BuildKit did not send its HTTP/2 connection preface")


def build_steps():
    prepare = step(1, "context", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test "$(id -u):$(id -g)" = 1001:1001
test "$STARTED_HOOK" = ready
test ! -e /var/run/docker.sock
test ! -e /run/builder
test ! -w "$HOME"
mkdir -p "$DOCKER_CONFIG" "$BUILDX_CONFIG" context
cat > context/Dockerfile <<'DOCKERFILE'
FROM scratch AS verified
ARG REV
LABEL org.opencontainers.image.revision=$REV
COPY result /result
DOCKERFILE
printf '%s\n' "$GITHUB_SHA" > context/result
test -s context/result
""")
    # Distinct registry keys require both instances to save and restore their own post state.
    credentials = {"username": "fixture", "password": expression("secrets.REGISTRY_PASSWORD")}
    login = step(2, "login", LOGIN.reference(), registry="127.0.0.1:5001", **credentials)
    second = step(3, "second", SECOND_LOGIN.reference(), registry="localhost:5001", **credentials)
    setup = step(4, "builder", COMMONS.reference("actions/setup-private-buildkit"))
    inspect = step(5, "inspect", {"type": 3}, shell="bash", script=r"""set -euo pipefail
python3 - "$DOCKER_CONFIG/config.json" <<'PY'
import json, sys
from pathlib import Path
auths = json.loads(Path(sys.argv[1]).read_text())["auths"]
for registry in ("127.0.0.1:5001", "localhost:5001"):
    if not auths[registry]["auth"]:
        raise AssertionError("Login did not store the registry credential")
PY
test "$TLS_DIR" = /run/buildkit/tls
test -r "$TLS_DIR/client.key"
test ! -w "$TLS_DIR/client.key"
docker buildx inspect > "$RUNNER_TEMP/builder.txt"
grep -Eq '^Driver:[[:space:]]+remote$' "$RUNNER_TEMP/builder.txt"
grep -Fq tcp://buildkit:1234 "$RUNNER_TEMP/builder.txt"
printf 'step\n' >> "$RUNNER_TOOL_CACHE/trace"
""")
    inspect["environment"] = mapping(TLS_DIR=expression("steps.builder.outputs.tls_directory"))
    # A direct step and a nested step use the same Buildx action pin. The
    # batched resolver should prepare it once and run it with separate inputs.
    common = {"context": "./context", "platforms": "linux/amd64", "push": "false",
              "provenance": "false", "sbom": "false", "build-args": expression("format('REV={0}', github.sha)")}
    # build-push-action skips --iidfile whenever a local exporter is present.
    # Keep that exporter on the direct invocation and check both output shapes.
    direct = step(6, "direct", BUILD.reference(), outputs="type=local,dest=direct", **common)
    build = step(7, "build", COMMONS.reference("actions/build-image"), progress="plain",
                 outputs=("type=oci,dest=fixture.tar,compression=gzip\n"
                          "type=registry,name=127.0.0.1:5001/acme/fixture:built,oci-mediatypes=true,compression=gzip"),
                 **common)
    # Run both CLI paths through the same certificate-backed remote builder.
    # Their only exports are local to the job. Capture logs in nested paths.
    cli = COMMONS.reference("actions/build-image-cli")
    cache = step(8, "cache", cli, context="./context", platforms="linux/amd64",
                 target="verified", output="type=cacheonly",
                 **{"no-cache-filter": "verified", "log-file": "cli/logs/cache.log"})
    export = step(9, "export", cli, context="./context", file="./context/Dockerfile",
                  platforms="linux/amd64", output="type=docker,dest=cli.tar",
                  tags="127.0.0.1:5001/acme/fixture:cli\n127.0.0.1:5001/acme/fixture:secondary",
                  labels="example.origin=Commons CLI\nexample.stage=verified",
                  **{"build-args": common["build-args"], "metadata-file": "cli/meta/image.json",
                     "log-file": "cli/logs/docker.log"})
    verify = step(10, "verify", {"type": 3}, shell="bash", script=r"""set -euo pipefail
test -s cli/logs/cache.log
test -s cli/logs/docker.log
test -s cli/meta/image.json
test -s cli.tar
test -s direct/result
test "$(cat direct/result)" = "$GITHUB_SHA"
test -z "$DIRECT_ID"
test -n "$GITHUB_SHA"
test -s fixture.tar
python3 - <<'PY'
import json, os
metadata = json.loads(os.environ["BUILD_METADATA"])
for key, output in [("containerimage.config.digest", "BUILD_ID"), ("containerimage.digest", "BUILD_DIGEST")]:
    if not os.environ[output] or metadata[key] != os.environ[output]:
        raise AssertionError("Commons image outputs disagree with Buildx metadata")
PY
printf 'verified=true\n' >> "$GITHUB_OUTPUT"
""")
    verify["environment"] = mapping(DIRECT_ID=expression("steps.direct.outputs.imageid"),
                                    BUILD_METADATA=expression("steps.build.outputs.metadata"),
                                    BUILD_ID=expression("steps.build.outputs.imageid"),
                                    BUILD_DIGEST=expression("steps.build.outputs.digest"))
    return [prepare, login, second, setup, inspect, direct, build, cache, export, verify]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", action="store_true", help="verify and stage action sources before boot")
    if parser.parse_args().stage:
        ARCHIVES.mkdir(mode=0o755)
        download_actions(ARCHIVES, *ACTIONS)
        return

    if set(os.listdir("/sys/class/net")) != {"lo"}:
        raise RuntimeError("BuildKit fixture requires a disconnected guest")
    server = Server(ResultsFixture)
    password = Path("/run/builder/registry-password").read_text()
    files = check_mounts(server, buildkit=True)
    if os.geteuid() != 1001 or not os.statvfs(TLS).f_flag & os.ST_RDONLY:
        raise AssertionError("BuildKit job has the wrong identity or writable client files")
    connection(True)
    try:
        connection(False)
    except ssl.SSLError as error:
        if error.reason not in ("TLSV13_ALERT_CERTIFICATE_REQUIRED", "SSLV3_ALERT_BAD_CERTIFICATE",
                                "SSLV3_ALERT_HANDSHAKE_FAILURE"):
            raise
    else:
        raise AssertionError("BuildKit accepted a connection without a client certificate")
    print("BuildKit client certificate required", flush=True)
    context = {key: {"t": 2, "d": []} for key in ("vars", "matrix", "inputs", "strategy", "needs")}
    context["github"] = {"t": 2, "d": [
        {"k": "repository", "v": "acme/demo"}, {"k": "sha", "v": COMMONS.commit},
        {"k": "ref", "v": "refs/heads/main"},
    ]}
    server.reset(build_steps(), archives={p: archive(p) for p in ACTIONS}, contextData=context,
                 variables={"actions_batch_action_resolution": {"value": "true"},
                            "REGISTRY_PASSWORD": {"value": password, "isSecret": True},
                            "system.github.results_endpoint": {"value": f"{server.origin}/"}},
                 jobOutputs=mapping(verified=expression("steps.verify.outputs.verified"),
                                    digest=expression("steps.build.outputs.digest")))
    server.action_paths.add((SETUP.repository, SETUP.commit, ""))
    env = {
        "USER": "runner", "HOME": str(HOME), "TMPDIR": "/tmp", "RUNNER_ALLOW_RUNASROOT": "",
        "RUNNER_TOOL_CACHE": str(TOOLS), "AGENT_TOOLSDIRECTORY": str(TOOLS),
        "ACTIONS_RUNNER_HOOK_JOB_STARTED": str(HOOKS / "start.js"),
        "ACTIONS_RUNNER_HOOK_JOB_COMPLETED": str(HOOKS / "complete.js"),
        "DOCKER_CONFIG": "/tmp/docker", "BUILDX_CONFIG": "/tmp/buildx",
        "SSL_CERT_FILE": str(TLS / "ca.pem"),
        "DOCKER_BUILD_SUMMARY": "false", "DOCKER_BUILD_RECORD_UPLOAD": "false",
    }
    try:
        with server:
            output = run_fixture_job(HOME, server, 700, "BuildKit", environment=env, mounted=True)
    except (AssertionError, RuntimeError) as exc:
        # Job output, annotations and transient client material stay inside the guest.
        raise AssertionError(f"BuildKit listener failed ({type(exc).__name__})") from None
    auth = base64.b64encode(f"fixture:{password}".encode())
    published = [output.encode(), json.dumps(server.complete).encode(), *server.result_logs,
                 *server.log_blobs.values(), *server.summary_blobs.values()]
    if any(password.encode() in data or auth in data for data in published):
        raise AssertionError("Registry credential appeared in published job data")
    if server.complete.get("conclusion") != "succeeded":
        failures = [i for i, result in enumerate(server.complete.get("stepResults", []))
                    if result.get("conclusion") == "failed"]
        raise AssertionError(f"Remote builder job failed at record indices {failures}")
    if server.complete.get("outputs", {}).get("verified", {}).get("value") != "true":
        raise AssertionError("BuildKit did not return the expected file")
    if server.signed_uploads or server.log_metadata.count(None) != 1 or not server.log_blobs.get(None):
        raise AssertionError("BuildKit job logs did not finish uploading")
    digest = server.complete["outputs"]["digest"]["value"]
    workspace = HOME / "_work/demo/demo"
    verify_image(workspace / "fixture.tar", digest, COMMONS.commit)
    verify_cli_image(workspace / "cli.tar", workspace / "cli/meta/image.json", COMMONS.commit)
    verify_registry(password, digest, TLS / "ca.pem")
    config = Path(env["DOCKER_CONFIG"], "config.json")
    if config.exists() and json.loads(config.read_text()).get("auths"):
        raise AssertionError("Login post actions left registry credentials behind")
    if any(Path(env["BUILDX_CONFIG"], "instances").glob("*")):
        raise AssertionError("Buildx post action left a configured remote builder")
    if (TOOLS / "trace").read_text() != "start\nstep\ncomplete\n":
        raise AssertionError("Job hooks failed")
    if any((HOME / name).read_bytes() != data for name, data in files.items()):
        raise AssertionError("Builder job modified the mounted JIT registration")
    print("Verified Commons BuildKit, authenticated loopback push, CLI cache, local, Docker and OCI exports and cleanup", flush=True)


if __name__ == "__main__":
    main()
