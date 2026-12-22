#!/usr/bin/env python3
"""Run one offline JIT job through real local Docker containers and verify cleanup."""

import argparse
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import uuid

from runner_fixture import Server, jit_config

JOB_IMAGE = "alpine:3.21"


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


def docker_job(image):
    action_script = "set -eu; value=; attempt=0; " \
        "while [ \"$attempt\" -lt 20 ]; do " \
        "if value=$(wget -qO- http://cache:8080/ 2>/dev/null); then break; fi; " \
        "attempt=$((attempt + 1)); sleep 1; done; test \"$value\" = ready; " \
        "echo docker-action >> \"$GITHUB_WORKSPACE/container-trace.txt\"; " \
        "echo result=passed >> \"$GITHUB_OUTPUT\""
    registry_action = step(1, "container_action", "")
    registry_action["reference"] = {"type": 2, "image": f"docker://{image}"}
    registry_action["inputs"] = mapping(entryPoint="/bin/sh", args=quoted_action_args(action_script))

    verify_script = "set -eu\n" \
        "test \"$FROM_ACTION\" = passed\n" \
        "case $PUBLISHED_PORT in ''|*[!0-9]*) exit 1 ;; esac\n" \
        "test \"$(wget -qO- http://cache:8080/)\" = ready\n" \
        "echo \"job-container $PUBLISHED_PORT\" >> container-trace.txt\n"
    verify = step(2, "verify", verify_script, env={
        "FROM_ACTION": expression("steps.container_action.outputs.result"),
        "PUBLISHED_PORT": expression("job.services.cache.ports['8080']"),
    })
    options = {
        "jobContainer": mapping(image=JOB_IMAGE),
        "jobServiceContainers": mapping(cache=mapping(
            image=JOB_IMAGE,
            command="/bin/sh -c \"mkdir -p /srv; echo ready > /srv/index.html; exec httpd -f -p 8080 -h /srv\"",
            ports=["8080"],
        )),
        "jobOutputs": mapping(result=expression("steps.container_action.outputs.result")),
    }
    return [registry_action, verify], options, ("docker-action", "job-container ")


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


def build_local_image(context, image):
    context.mkdir()
    (context / "Dockerfile").write_text("FROM alpine:3.21\n")
    result = subprocess.run(["docker", "build", "--tag", image, str(context)],
                            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    if result.returncode:
        raise RuntimeError(f"could not build the local Docker fixture image: {result.stdout[-1600:]}")


def run_listener(listener, timeout):
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-containers-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=shutil.copy2)
        image = f"runner-rattle-container-check:{uuid.uuid4().hex[:12]}"
        steps, options, expected_trace = docker_job(image)
        server.reset(steps, **options)
        build_local_image(Path(temporary) / "image-context", image)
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
                raise AssertionError(f"unexpected Docker job result: {result.get('conclusion')}, {output_values}")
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
    args = parser.parse_args()
    if not args.rattle.is_file() or args.rattle.parts[-2:] != ("bin", "Runner.Listener"):
        parser.error("pass the bin/Runner.Listener of an extracted Rattle package")
    root = args.rattle.resolve().parent.parent
    if any((root / entry).exists() for entry in (
        ".runner", ".credentials", ".credentials_rsaparams", ".runner-rattle", "_diag", "_work",
    )):
        parser.error("use a fresh package without configuration, work or diagnostic files")
    try:
        docker_available()
        observed = run_listener(args.rattle.resolve(), args.timeout)
    except (RuntimeError, subprocess.SubprocessError, OSError, AssertionError) as error:
        raise SystemExit(f"Docker parity check failed: {error}") from error
    print(json.dumps(observed), flush=True)


if __name__ == "__main__":
    main()
