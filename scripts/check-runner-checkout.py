#!/usr/bin/env python3
"""Compare original and Rattle listeners running pinned actions/checkout."""

import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
from urllib.parse import urlsplit

from runner_fixture import FIXTURE_TOKEN, Fixture, Server, jit_config, link_or_copy


CHECKOUT_REF = "v7.0.1"
CHECKOUT_COMMIT = "3d3c42e5aac5ba805825da76410c181273ba90b1"
REPOSITORY = "acme/demo"
REPOSITORY_CONTENT = "checkout-from-local-loopback"
API_PATH = "/api/v3/repos/acme/demo/hash-algorithm"


def mapping(**values):
    return {"type": 2, "map": [{"key": key, "value": value} for key, value in values.items()]}


def expression(text):
    return {"type": 3, "expr": text}


def step(index, name, script, *, shell="bash", env=None):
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


def action_step(index, name, path, inputs):
    return {
        "type": 4,
        "id": f"00000000-0000-0000-0000-{index:012d}",
        "contextName": name,
        "displayName": name,
        "condition": "success()",
        "reference": {"type": 1, "repositoryType": "self", "path": path},
        "inputs": mapping(**inputs),
    }


class CheckoutFixture(Fixture):
    """Serve only the GitHub Enterprise object-format API on loopback."""

    def route(self):
        request = urlsplit(self.path)
        if self.command == "GET" and request.path == API_PATH:
            self.server.calls.append((self.command, request.path))
            self.reply(200, {"hash_algorithm": "sha1"})
            return
        super().route()


class CheckoutServer(Server):
    def __init__(self):
        super().__init__()
        self.RequestHandlerClass = CheckoutFixture


def run(command, *, env=None, cwd=None, capture=False, check=True):
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL,
        stderr=subprocess.STDOUT if capture else subprocess.DEVNULL,
    )


def git_env(home, tmp):
    return {
        "PATH": os.defpath,
        "HOME": str(home),
        "TMPDIR": str(tmp),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "LANG": "C.UTF-8",
    }


def acquire_checkout_source(root, env):
    source = root / "actions-checkout"
    run(
        [
            "git",
            "clone",
            "--quiet",
            "--depth=1",
            "--branch",
            CHECKOUT_REF,
            "https://github.com/actions/checkout.git",
            str(source),
        ],
        env=env,
    )
    actual = run(["git", "-C", str(source), "rev-parse", "HEAD"], env=env, capture=True).stdout.strip()
    if actual != CHECKOUT_COMMIT:
        raise RuntimeError(f"actions/checkout {CHECKOUT_REF} resolved to {actual}, expected {CHECKOUT_COMMIT}")
    if not (source / "action.yml").is_file() or not (source / "dist" / "index.js").is_file():
        raise RuntimeError(f"pinned actions/checkout {CHECKOUT_COMMIT} is missing action.yml or dist/index.js")
    return source


def create_local_repo(root, env):
    root.mkdir(parents=True)
    seed = root / "seed"
    bare = root / "demo.git"
    seed.mkdir()
    run(["git", "init", "--quiet", "--initial-branch=main", str(seed)], env=env)
    (seed / "checkout-proof.txt").write_text(REPOSITORY_CONTENT + "\n", encoding="utf-8")
    author_env = dict(
        env,
        GIT_AUTHOR_NAME="Runner checkout fixture",
        GIT_AUTHOR_EMAIL="runner-checkout@example.invalid",
        GIT_COMMITTER_NAME="Runner checkout fixture",
        GIT_COMMITTER_EMAIL="runner-checkout@example.invalid",
        GIT_AUTHOR_DATE="2000-01-01T00:00:00+00:00",
        GIT_COMMITTER_DATE="2000-01-01T00:00:00+00:00",
    )
    run(["git", "-C", str(seed), "add", "checkout-proof.txt"], env=author_env)
    run(["git", "-C", str(seed), "commit", "--quiet", "-m", "checkout fixture"], env=author_env)
    commit = run(["git", "-C", str(seed), "rev-parse", "HEAD"], env=env, capture=True).stdout.strip()
    run(["git", "clone", "--quiet", "--bare", str(seed), str(bare)], env=env)
    return bare, commit


def listener_environment(home, temporary, bare, remote):
    home.mkdir(parents=True)
    temporary.mkdir(parents=True)
    global_config = home / ".gitconfig"
    config_env = git_env(home, temporary)
    config_env["GIT_CONFIG_GLOBAL"] = str(global_config)
    run(
        ["git", "config", "--file", str(global_config), "--add", f"url.{bare.as_uri()}.insteadOf", remote],
        env=config_env,
    )

    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": str(home),
        "USERPROFILE": str(home),
        "TMPDIR": str(temporary),
        "TMP": str(temporary),
        "TEMP": str(temporary),
        "RUNNER_TEMP": str(temporary),
        "RUNNER_ALLOW_RUNASROOT": "1",
        "GIT_CONFIG_GLOBAL": str(global_config),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "NO_PROXY": "localhost,127.0.0.1",
        "no_proxy": "localhost,127.0.0.1",
        "LANG": "C.UTF-8",
    }
    for name in ("LD_LIBRARY_PATH", "NODE"):
        if os.environ.get(name):
            env[name] = os.environ[name]
    return env


def diagnostic_summary(root, config):
    encoded_token = base64.b64encode(f"x-access-token:{FIXTURE_TOKEN}".encode()).decode()
    relevant = []
    logs = sorted((root / "_diag").rglob("*.log"), key=lambda path: path.stat().st_mtime)
    for log in logs[-5:]:
        try:
            tail = subprocess.run(
                ["tail", "-n", "120", str(log)],
                check=True,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ).stdout.splitlines()
        except (OSError, subprocess.CalledProcessError):
            continue
        for line in tail:
            if re.search(r"error|failed|exception|checkout|node|git", line, re.IGNORECASE):
                relevant.append(line.replace(config, "[redacted]").replace(FIXTURE_TOKEN, "[fixture-token]").replace(encoded_token, "[fixture-auth]")[-500:])
    return "\n".join(relevant[-30:])


def run_listener(label, listener, checkout_source, bare, expected_commit, timeout):
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-checkout-") as temporary, CheckoutServer() as server:
        temporary = Path(temporary)
        root = temporary / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        home = temporary / "home"
        run_tmp = temporary / "tmp"
        remote = f"{server.origin}/{REPOSITORY}"
        env = listener_environment(home, run_tmp, bare, remote)

        setup = "\n".join(
            [
                "set -eu",
                "mkdir -p .checkout-action",
                f"cp {str(checkout_source / 'action.yml')!r} .checkout-action/action.yml",
                f"cp -R {str(checkout_source / 'dist')!r} .checkout-action/dist",
            ]
        )
        verify = r"""set -eu
test "$(git -C checked-out branch --show-current)" = main
test "$(cat checked-out/checkout-proof.txt)" = checkout-from-local-loopback
printf '%s\n' "$CHECKOUT_REF" "$CHECKOUT_COMMIT" "$(git -C checked-out rev-parse HEAD)" "$(cat checked-out/checkout-proof.txt)" > checkout.trace
"""
        steps = [
            step(1, "stage-action", setup),
            action_step(
                2,
                "checkout",
                ".checkout-action",
                {
                    "repository": REPOSITORY,
                    "ref": "refs/heads/main",
                    "path": "checked-out",
                    "token": FIXTURE_TOKEN,
                    "github-server-url": server.origin,
                },
            ),
            step(
                3,
                "verify-checkout",
                verify,
                env={
                    "CHECKOUT_REF": expression("steps.checkout.outputs.ref"),
                    "CHECKOUT_COMMIT": expression("steps.checkout.outputs.commit"),
                },
            ),
        ]
        server.reset(steps)
        config = jit_config(server.origin)
        with subprocess.Popen(
            [root / "bin/Runner.Listener", "run", "--once", "--jitconfig", config],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        ) as child:
            try:
                output, _ = child.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
                raise RuntimeError(f"{label} timed out; service calls {server.calls[-12:]}") from None

        if server.errors:
            raise RuntimeError(f"{label} fixture failed") from server.errors[0]
        if child.returncode or not server.complete:
            safe_output = output[-1800:].replace(config, "[redacted]").replace(FIXTURE_TOKEN, "[fixture-token]")
            raise RuntimeError(
                f"{label} exit {child.returncode}, missing completion; service calls {server.calls[-15:]}; "
                f"output {safe_output}"
            )
        if server.complete.get("conclusion") != "succeeded":
            safe_output = output[-1800:].replace(config, "[redacted]").replace(FIXTURE_TOKEN, "[fixture-token]")
            diagnostics = diagnostic_summary(root, config)
            complete = json.dumps(server.complete, sort_keys=True).replace(FIXTURE_TOKEN, "[fixture-token]")
            workspace = root / "_work/demo/demo"
            files = sorted(str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file()) if workspace.exists() else []
            raise RuntimeError(
                f"{label} job concluded {server.complete.get('conclusion')!r}; service calls {server.calls[-15:]}; "
                f"completion {complete[:1200]}; workspace files {files[:40]}; output {safe_output}; "
                f"runner diagnostics:\n{diagnostics}"
            )

        for required in [
            ("POST", "/broker/session"),
            ("POST", "/broker/acknowledge"),
            ("POST", "/run/acquirejob"),
            ("POST", "/run/completejob"),
            ("DELETE", "/broker/session"),
            ("GET", API_PATH),
        ]:
            if server.calls.count(required) != 1:
                safe_output = output[-1800:].replace(config, "[redacted]").replace(FIXTURE_TOKEN, "[fixture-token]")
                raise RuntimeError(
                    f"{label} expected one {required}, calls {server.calls[-15:]}; output {safe_output}"
                )

        workspace = root / "_work/demo/demo"
        trace_path = workspace / "checkout.trace"
        trace = trace_path.read_text(encoding="utf-8").splitlines() if trace_path.exists() else None
        checkout_config = workspace / "checked-out" / ".git" / "config"
        if not checkout_config.is_file():
            raise AssertionError(f"{label} did not create the checked-out repository")
        if b"extraheader" in checkout_config.read_bytes().lower():
            raise AssertionError(f"{label} left checkout credentials in the repository config after its post step")

        expected_trace = ["refs/heads/main", expected_commit, expected_commit, REPOSITORY_CONTENT]
        observed = {"conclusion": server.complete["conclusion"], "trace": trace}
        if observed["conclusion"] != "succeeded" or trace != expected_trace:
            raise AssertionError(f"{label} expected {expected_trace!r} and success, observed {observed!r}")
        return observed


def validate_listener(parser, executable):
    executable = executable.resolve()
    if not executable.is_file() or executable.parts[-2:] != ("bin", "Runner.Listener"):
        parser.error("pass the bin/Runner.Listener of each extracted package")
    root = executable.parent.parent
    if any((root / entry).exists() for entry in (".runner", ".credentials", ".credentials_rsaparams", "_diag", "_work")):
        parser.error(f"use a fresh package without configuration, work or diagnostic files: {root}")
    return executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()

    baseline = validate_listener(parser, args.baseline)
    rattle = validate_listener(parser, args.rattle)
    if baseline.samefile(rattle):
        parser.error("the baseline and Rattle must be different executables")

    with tempfile.TemporaryDirectory(prefix="runner-checkout-parity-") as temporary:
        temporary = Path(temporary)
        source_home = temporary / "source-home"
        source_tmp = temporary / "source-tmp"
        source_home.mkdir()
        source_tmp.mkdir()
        source_env = git_env(source_home, source_tmp)
        checkout_source = acquire_checkout_source(temporary, source_env)
        bare, expected_commit = create_local_repo(temporary / "local-repo", git_env(source_home, source_tmp))

        expected = run_listener("original", baseline, checkout_source, bare, expected_commit, args.timeout)
        actual = run_listener("rattle", rattle, checkout_source, bare, expected_commit, args.timeout)
        if actual != expected:
            raise AssertionError(f"original and Rattle differed: expected {expected}, observed {actual}")
        print(
            json.dumps(
                {
                    "case": f"actions-checkout-{CHECKOUT_REF}",
                    "commit": CHECKOUT_COMMIT,
                    "matched": True,
                    "repository_commit": expected_commit,
                    "trace": actual["trace"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
