#!/usr/bin/env python3
"""Run offline JIT jobs through real local Docker containers and verify cleanup."""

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

from runner_fixture import Server, jit_config, link_or_copy, require_fresh_package, run_fixture_job

# Alpine's default BusyBox build omits httpd. The fixture needs an HTTP
# service, an HTTP client and a shell, all supplied by this single image.
JOB_IMAGE = "busybox:1.37.0-musl@sha256:ab3c17bffe320906cb217e1ef8d840a2c188a4a133b53216f6f10acb6360981d"


def mapping(**values):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in values.items()]}


def expression(text):
    return {"type": 3, "expr": text}


def step(index, name, script, *, shell="sh", env=None):
    result = {
        "type": 4,
        "id": f"00000000-0000-0000-0000-{index:012d}",
        "contextName": name,
        "displayName": name,
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(script=script, shell=shell),
    }
    if env:
        result["environment"] = mapping(**env)
    return result


def quoted_action_args(script):
    # Rattle's registry-action input parser accepts double-quoted arguments.
    return '-c "' + script.replace("\\", "\\\\").replace('"', '\\"') + '"'


def docker_job(image, job_image=JOB_IMAGE):
    action_script = "set -eu; value=; attempt=0; " \
        "test \"$HOME\" = /github/home; test \"$GITHUB_WORKSPACE\" = /github/workspace; " \
        "test \"$RUNNER_TEMP\" = /github/runner_temp; " \
        "test \"$GITHUB_EVENT_PATH\" = /github/workflow/event.json; " \
        "test \"$(cat \"$GITHUB_EVENT_PATH\")\" = container-event; " \
        "test \"$ACTION_WORKSPACE\" = /github/workspace; " \
        "for file in \"$GITHUB_OUTPUT\" \"$GITHUB_STATE\" \"$GITHUB_PATH\" \"$GITHUB_ENV\" " \
        "\"$GITHUB_ARTIFACTS\" \"$GITHUB_ARTIFACTS_LIST\" \"$GITHUB_STEP_SUMMARY\"; do " \
        "test \"$(dirname \"$file\")\" = /github/file_commands; test -f \"$file\"; done; " \
        "test ! -S /var/run/docker.sock; " \
        "echo home > \"$HOME/probe\"; test \"$(cat \"$RUNNER_TEMP/_github_home/probe\")\" = home; " \
        "echo action > \"$RUNNER_TEMP/container-action-probe\"; " \
        "while [ \"$attempt\" -lt 20 ]; do " \
        "if value=$(wget -qO- http://cache:8080/ 2>/dev/null); then break; fi; " \
        "attempt=$((attempt + 1)); sleep 1; done; test \"$value\" = ready; " \
        "echo docker-action >> \"$GITHUB_WORKSPACE/container-trace.txt\"; " \
        "echo \"file://$GITHUB_WORKSPACE/container-trace.txt\" >> \"$GITHUB_ARTIFACTS\"; " \
        "echo result=passed >> \"$GITHUB_OUTPUT\""
    registry_action = step(1, "container_action", "", env={
        "ACTION_WORKSPACE": expression("github.workspace"),
    })
    registry_action["reference"] = {"type": 2, "image": f"docker://{image}"}
    registry_action["inputs"] = mapping(entryPoint="/bin/sh", args=quoted_action_args(action_script))

    expected_digest = hashlib.sha256(b"docker-action\n").hexdigest()
    verify_script = f"""set -eu
test "$(pwd)" = /__w/demo/demo
test "$GITHUB_WORKSPACE" = /__w/demo/demo
test "$RUNNER_WORKSPACE" = /__w/demo
test "$RUNNER_TEMP" = /__w/_temp
test "$RUNNER_TOOL_CACHE" = /__w/_tool
test "$HOME" = /github/home
test "$(cat "$HOME/probe")" = home
test "$GITHUB_EVENT_PATH" = /github/workflow/event.json
test "$(cat "$GITHUB_EVENT_PATH")" = container-event
test ! -e /__w/host-only-marker
test ! -S /var/run/docker.sock
for file in "$GITHUB_OUTPUT" "$GITHUB_STATE" "$GITHUB_PATH" "$GITHUB_ENV" \\
    "$GITHUB_ARTIFACTS" "$GITHUB_ARTIFACTS_LIST" "$GITHUB_STEP_SUMMARY"; do
    test "$(dirname "$file")" = /__w/_temp/_runner_file_commands
    test -f "$file"
done
echo cache > "$RUNNER_TOOL_CACHE/job-mount-probe"
echo in-job > "$GITHUB_WORKSPACE/job-artifact"
echo "file://$GITHUB_WORKSPACE/job-artifact" >> "$GITHUB_ARTIFACTS"
echo alias=passed >> "$GITHUB_OUTPUT"
test "$(cat "$RUNNER_TEMP/container-action-probe")" = action
grep -Fq 'sha256:{expected_digest}' "$GITHUB_ARTIFACTS_LIST"
grep -Fq 'container-trace.txt' "$GITHUB_ARTIFACTS_LIST"
test "$FROM_ACTION" = passed
case $PUBLISHED_PORT in ''|*[!0-9]*) exit 1 ;; esac
test "$(wget -qO- http://cache:8080/)" = ready
echo "job-container $PUBLISHED_PORT" >> container-trace.txt
"""
    verify = step(2, "verify", verify_script, env={
        "FROM_ACTION": expression("steps.container_action.outputs.result"),
        "PUBLISHED_PORT": expression("job.services.cache.ports['8080']"),
    })
    job_digest = hashlib.sha256(b"in-job\n").hexdigest()
    read_back = step(3, "read_back", f"""set -eu
test "$ALIAS" = passed
grep -Fq 'sha256:{job_digest}' "$GITHUB_ARTIFACTS_LIST"
grep -Fq 'job-artifact' "$GITHUB_ARTIFACTS_LIST"
""", env={"ALIAS": expression("steps.verify.outputs.alias")})
    options = {
        "contextData": {"github": {"t": 2, "d": [
            {"k": "repository", "v": "acme/demo"}, {"k": "event", "v": "container-event"},
        ]}},
        "variables": {"actions_runner_allow_artifacts_file": {"value": "true"},
                      "actions_service_container_command": {"value": "true"}},
        "jobContainer": mapping(image="docker://" + job_image),
        "jobServiceContainers": mapping(disabled="", cache=mapping(
            image="docker://" + job_image,
            command="/bin/sh -c \"mkdir -p /srv; echo ready > /srv/index.html; exec httpd -f -p 8080 -h /srv\"",
            ports=["8080"],
        )),
        "jobOutputs": mapping(result=expression("steps.container_action.outputs.result")),
    }
    return [registry_action, verify, read_back], options, ("docker-action", "job-container ")


def docker_ids(kind):
    if kind == "containers":
        command = ["docker", "ps", "--all", "--quiet", "--no-trunc", "--filter", "label=actions.runner.rattle=true"]
    else:
        command = ["docker", "network", "ls", "--quiet", "--no-trunc", "--filter", "label=actions.runner.rattle=true"]
    output = subprocess.check_output(command, text=True)
    return set(output.split())


def action_container_ids(image):
    output = subprocess.check_output(
        ["docker", "ps", "--all", "--quiet", "--no-trunc", "--filter", f"ancestor={image}"], text=True
    )
    return set(output.split())


def docker_available():
    if shutil.which("docker") is None:
        raise RuntimeError("Docker CLI is required for this check")
    result = subprocess.run(["docker", "info"], text=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"Docker daemon is unavailable: {result.stderr.strip()}")


def check_runtime_build(listener, timeout, rootfs):
    """Exercise the local daemon with a build argument, offline run and JSON handoff."""
    image = f"runner-rattle-runtime:{uuid.uuid4().hex}"
    build = r"""set -eu
mkdir build
cp "$RUNTIME_ROOTFS" build/rootfs.tar
cat >build/Dockerfile <<'DOCKERFILE'
FROM scratch
ADD rootfs.tar /
ARG RUNTIME_KIND
ENV RUNTIME_KIND=$RUNTIME_KIND
COPY check.sh /check.sh
ENTRYPOINT ["/bin/sh", "/check.sh"]
DOCKERFILE
cat >build/check.sh <<'CHECK'
set -eu
test "$1" = --check-runtime
set -- /sys/class/net/*
test "$#" = 1
test "$1" = /sys/class/net/lo
printf '{"runtime":"%s","interfaces":%d}\n' "$RUNTIME_KIND" "$#"
CHECK
docker build --build-arg RUNTIME_KIND=linux-x64 --tag "$RUNTIME_IMAGE" build
docker run --rm --network none "$RUNTIME_IMAGE" --check-runtime > "$RUNNER_TEMP/runtime.json"
"""
    verify = r"""set -eu
python3 -c 'import json, sys
if json.load(sys.stdin) != {"runtime": "linux-x64", "interfaces": 1}:
    sys.exit("Unexpected container runtime")' < "$RUNNER_TEMP/runtime.json"
echo "runtime=checked" >> "$GITHUB_OUTPUT"
"""
    with tempfile.TemporaryDirectory(prefix="runner-runtime-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.reset([
            step(1, "build_image", build, env={"RUNTIME_ROOTFS": str(rootfs.resolve()), "RUNTIME_IMAGE": image}),
            step(2, "check_runtime", verify),
        ], jobOutputs=mapping(runtime=expression("steps.check_runtime.outputs.runtime")))
        env = {key: os.environ[key] for key in ("DOCKER_HOST", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH") if key in os.environ}
        try:
            run_fixture_job(root, server, timeout, "local Docker build", environment=env)
            result = server.complete
            if (result.get("conclusion") != "succeeded" or
                    result.get("outputs", {}).get("runtime", {}).get("value") != "checked"):
                failed = [row["name"] for row in result.get("stepResults", []) if row.get("conclusion") == "failed"]
                raise AssertionError(f"local Docker build or runtime check failed in {failed}")
            if action_container_ids(image):
                raise AssertionError("docker run --rm left a runtime container behind")
        finally:
            if subprocess.check_output(["docker", "image", "ls", "--quiet", image], timeout=30).strip():
                subprocess.run(["docker", "image", "rm", image], check=True, timeout=60, stdout=subprocess.DEVNULL)


def run_listener(listener, timeout, job_image=JOB_IMAGE):
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-containers-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=shutil.copy2)
        image = f"runner-rattle-container-check:{uuid.uuid4().hex[:12]}"
        steps, options, expected_trace = docker_job(image, job_image)
        work_root = root / "_work"
        work_root.mkdir(exist_ok=True)
        (work_root / "host-only-marker").write_text("private")
        server.reset(steps, **options)
        # Give the registry action a unique local tag to find any leaked
        # containers. Job and service images are pulled by the runner as well.
        subprocess.run(["docker", "pull", job_image], check=True, timeout=300, stdout=subprocess.DEVNULL)
        subprocess.run(["docker", "tag", job_image, image], check=True, timeout=60)
        baseline_containers = docker_ids("containers")
        baseline_networks = docker_ids("networks")

        env = {key: value for key, value in os.environ.items() if not key.startswith(
            ("ACTIONS_", "GITHUB_", "RUNNER_", "GH_", "INPUT_"))}
        env.update(RUNNER_ALLOW_RUNASROOT="1", NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
        config = jit_config(server.origin)
        try:
            with subprocess.Popen([root / "run.sh", "--once", "--jitconfig", config],
                                  cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, start_new_session=True) as child:
                try:
                    output, _ = child.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGKILL)
                    child.wait()
                    raise RuntimeError(f"Docker JIT job timed out, service calls {server.calls[-12:]}") from None

            if server.errors:
                raise RuntimeError("loopback fixture rejected a Docker JIT job") from server.errors[0]
            if child.returncode or not server.complete:
                safe_output = output[-1800:].replace(config, "[redacted]")
                raise RuntimeError(f"Docker JIT job exit {child.returncode}, missing completion; "
                                   f"service calls {server.calls[-12:]}, output {safe_output}")
            for required in [("POST", "/broker/session"), ("POST", "/broker/acknowledge"),
                             ("POST", "/run/acquirejob"), ("POST", "/run/completejob"),
                             ("DELETE", "/broker/session")]:
                if server.calls.count(required) != 1:
                    raise RuntimeError(f"expected one loopback request {required}, calls {server.calls[-15:]}")

            result = server.complete
            workspace = root / "_work/demo/demo"
            trace_path = workspace / "container-trace.txt"
            trace = trace_path.read_text() if trace_path.exists() else None
            output_values = {key: value["value"] for key, value in (result.get("outputs") or {}).items()}
            if result.get("conclusion") != "succeeded" or output_values != {"result": "passed"}:
                details = [{"name": step.get("name"), "conclusion": step.get("conclusion"),
                            "issues": [issue.get("message") for issue in step.get("annotations", [])]}
                           for step in result.get("stepResults", [])]
                diagnostic = json.dumps([details, result.get("annotations", []), output[-1200:]])
                diagnostic = diagnostic.replace(config, "[redacted]")[:3000]
                raise AssertionError(f"unexpected Docker job result: {result.get('conclusion')}, "
                                     f"{output_values}, steps and diagnostics {diagnostic}")
            if (work_root / "_tool/job-mount-probe").read_text() != "cache\n":
                raise AssertionError("job tool cache did not reach the host")
            if (work_root / "host-only-marker").read_text() != "private":
                raise AssertionError("host marker changed")
            lines = trace.splitlines() if trace else []
            if (len(lines) != 2 or lines[0] != expected_trace[0]
                    or not lines[1].startswith(expected_trace[1])
                    or not lines[1][len(expected_trace[1]):].isdigit()):
                raise AssertionError(f"unexpected Docker step trace: {trace!r}")

            remaining_containers = docker_ids("containers")
            remaining_networks = docker_ids("networks")
            if remaining_containers != baseline_containers or remaining_networks != baseline_networks:
                raise AssertionError("Rattle left Docker job containers or network behind: "
                                     f"containers +{sorted(remaining_containers - baseline_containers)}, "
                                     f"networks +{sorted(remaining_networks - baseline_networks)}")
            if action_container_ids(image):
                raise AssertionError("Rattle left the short-lived Docker action container behind")

            return {"conclusion": result["conclusion"], "outputs": output_values, "trace": trace.rstrip(),
                    "containers_cleaned": True, "network_cleaned": True}
        finally:
            subprocess.run(["docker", "image", "rm", image], text=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="extracted Rattle bin/Runner.Listener")
    parser.add_argument("--timeout", type=int, default=180, help="maximum JIT runner duration in seconds")
    parser.add_argument("--image", default=JOB_IMAGE, help="fixture image in the isolated test registry")
    parser.add_argument("--runtime-rootfs", type=Path, help="also build and run a trusted local BusyBox rootfs tar")
    args = parser.parse_args()
    if args.image.startswith("-") or not args.image.strip():
        parser.error("invalid fixture image")
    if not args.rattle.is_file() or args.rattle.parts[-2:] != ("bin", "Runner.Listener"):
        parser.error("pass the bin/Runner.Listener of an extracted Rattle package")
    root = args.rattle.resolve().parent.parent
    require_fresh_package(parser, root)
    try:
        docker_available()
        observed = run_listener(args.rattle.resolve(), args.timeout, args.image)
        if args.runtime_rootfs:
            check_runtime_build(args.rattle.resolve(), args.timeout, args.runtime_rootfs)
            observed["local_runtime_checked"] = True
    except (RuntimeError, subprocess.SubprocessError, OSError, AssertionError) as error:
        raise SystemExit(f"Docker parity check failed: {error}") from error
    print(json.dumps(observed), flush=True)


if __name__ == "__main__":
    main()
