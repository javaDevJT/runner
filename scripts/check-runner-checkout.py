#!/usr/bin/env python3
"""Check pinned actions/checkout against a candidate with local Git services."""

import argparse
import json
import os
from pathlib import Path
import random
import resource
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

from runner_fixture import (
    FIXTURE_TOKEN, LaunchFixture, PinnedAction, Server, checked_candidate, checked_listeners, download_actions,
    expression, link_or_copy, mapping, run_fixture_job, time_listener,
)


CHECKOUT = PinnedAction(
    "actions/checkout", "3d3c42e5aac5ba805825da76410c181273ba90b1",
    "b59292069298c7be5ffd9c636431a229faff70ece00e0c24fd31baeb7b309fa3", "7.0.1",
)
REPOSITORY = "acme/demo"
REPOSITORY_CONTENT = "checkout-from-local-loopback"
API_PATH = "/api/v3/repos/acme/demo/hash-algorithm"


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


def action_step(index, name, inputs):
    return {
        "type": 4,
        "id": f"00000000-0000-0000-0000-{index:012d}",
        "contextName": name,
        "displayName": name,
        "condition": "success()",
        "reference": CHECKOUT.reference(),
        "inputs": mapping(**inputs),
    }


class CheckoutFixture(LaunchFixture):
    """Serve only the GitHub Enterprise object-format API on loopback."""

    def route(self):
        request = urlsplit(self.path)
        if self.command == "GET" and request.path == API_PATH:
            self.server.calls.append((self.command, request.path))
            self.reply(200, {"hash_algorithm": "sha1"})
            return
        super().route()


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


def git_author(env, day):
    date = f"2000-01-{day:02d}T00:00:00+00:00"
    return dict(
        env,
        GIT_AUTHOR_NAME="Runner checkout fixture",
        GIT_AUTHOR_EMAIL="runner-checkout@example.invalid",
        GIT_COMMITTER_NAME="Runner checkout fixture",
        GIT_COMMITTER_EMAIL="runner-checkout@example.invalid",
        GIT_AUTHOR_DATE=date,
        GIT_COMMITTER_DATE=date,
    )


def create_local_repo(root, env):
    root.mkdir(parents=True)
    seed = root / "seed"
    bare = root / "demo.git"
    seed.mkdir()
    run(["git", "init", "--quiet", "--initial-branch=main", str(seed)], env=env)
    (seed / "checkout-proof.txt").write_text(REPOSITORY_CONTENT + "\n", encoding="utf-8")
    author_env = git_author(env, 1)
    run(["git", "-C", str(seed), "add", "checkout-proof.txt"], env=author_env)
    run(["git", "-C", str(seed), "commit", "--quiet", "-m", "checkout fixture"], env=author_env)
    commit = run(["git", "-C", str(seed), "rev-parse", "HEAD"], env=env, capture=True).stdout.strip()
    run(["git", "clone", "--quiet", "--bare", str(seed), str(bare)], env=env)
    return bare, commit


def create_history_repo(root, env):
    """Pin a non-tip commit so falling back to the default branch cannot pass."""
    seed = root / "seed"
    bare = root / "demo.git"
    seed.mkdir(parents=True)
    run(["git", "init", "--quiet", "--initial-branch=main", str(seed)], env=env)
    (seed / "selected").mkdir()
    (seed / "sibling").mkdir()
    (seed / "sibling" / "excluded-proof.txt").write_text("excluded-sibling\n", encoding="utf-8")
    commits = []
    for day, content in enumerate(("first", "second", "tip"), 1):
        (seed / "selected" / "checkout-proof.txt").write_text(f"selected-{content}\n", encoding="utf-8")
        author = git_author(env, day)
        run(["git", "add", "selected", "sibling"], cwd=seed, env=author)
        run(["git", "commit", "--quiet", "-m", f"{content} checkout fixture commit"], cwd=seed, env=author)
        commits.append(run(["git", "rev-parse", "HEAD"], cwd=seed, env=env, capture=True).stdout.strip())
    run(["git", "clone", "--quiet", "--bare", str(seed), str(bare)], env=env)
    return bare, commits[0], commits[1]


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


def run_listener(label, listener, archives, bare, expected_commit, timeout, measure=None):
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-checkout-") as temporary, Server(CheckoutFixture) as server:
        temporary = Path(temporary)
        root = temporary / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        home = temporary / "home"
        run_tmp = temporary / "tmp"
        remote = f"{server.origin}/{REPOSITORY}"
        env = listener_environment(home, run_tmp, bare, remote)

        verify = r"""set -eu
test "$(git -C checked-out branch --show-current)" = main
test "$(cat checked-out/checkout-proof.txt)" = checkout-from-local-loopback
printf '%s\n' "$CHECKOUT_REF" "$CHECKOUT_COMMIT" "$(git -C checked-out rev-parse HEAD)" "$(cat checked-out/checkout-proof.txt)" > checkout.trace
"""
        steps = [
            action_step(
                1,
                "checkout",
                {
                    "repository": REPOSITORY,
                    "ref": "refs/heads/main",
                    "path": "checked-out",
                    "token": FIXTURE_TOKEN,
                    "github-server-url": server.origin,
                },
            ),
            step(
                2,
                "verify-checkout",
                verify,
                env={
                    "CHECKOUT_REF": expression("steps.checkout.outputs.ref"),
                    "CHECKOUT_COMMIT": expression("steps.checkout.outputs.commit"),
                },
            ),
        ]
        server.reset(steps, archives=archives)
        output = run_fixture_job(root, server, timeout, f"{label}/checkout", environment=env, measure=measure)
        if server.complete.get("conclusion") != "succeeded":
            complete = json.dumps(server.complete, sort_keys=True).replace(FIXTURE_TOKEN, "[fixture token]")
            raise RuntimeError(f"{label} checkout failed, completion {complete[:1200]}, output {output}")
        if server.calls.count(("GET", API_PATH)) != 1:
            raise RuntimeError(f"{label} expected one request for {API_PATH}, calls {server.calls[-15:]}")

        workspace = root / "_work/demo/demo"
        trace_path = workspace / "checkout.trace"
        trace = trace_path.read_text(encoding="utf-8").splitlines() if trace_path.exists() else None
        checkout_config = workspace / "checked-out" / ".git" / "config"
        if not checkout_config.is_file():
            raise AssertionError(f"{label} did not create the checked-out repository")
        # Recent checkout versions can put the header in an included Git
        # config. Check effective keys too, without reading credential values.
        headers = run(["git", "config", "--includes", "--name-only", "--get-regexp", r"^http\..*extraheader$"],
                      env=env, cwd=workspace / "checked-out", check=False)
        if headers.returncode != 1 or b"extraheader" in checkout_config.read_bytes().lower():
            raise AssertionError(f"{label} left checkout credentials in the repository config after its post step")

        expected_trace = ["refs/heads/main", expected_commit, expected_commit, REPOSITORY_CONTENT]
        observed = {"conclusion": server.complete["conclusion"], "trace": trace}
        if observed["conclusion"] != "succeeded" or trace != expected_trace:
            raise AssertionError(f"{label} expected {expected_trace!r} and success, observed {observed!r}")
        return observed


def assert_no_checkout_credentials(label, checkout, env):
    config = checkout / ".git" / "config"
    if not config.is_file():
        raise AssertionError(f"{label} did not create the checked-out repository config")
    keys = run(
        ["git", "config", "--local", "--includes", "--name-only", "--get-regexp",
         r"^(http\..*extraheader|credential\.)"],
        env=env,
        cwd=checkout,
        check=False,
        capture=True,
    )
    if keys.returncode != 1 or keys.stdout.strip():
        raise AssertionError(f"{label} left credential config in the checked-out repository")
    config_data = config.read_bytes().lower()
    if any(marker in config_data for marker in (b"extraheader", b"authorization", b"credential", b"bearer ", b"basic ")):
        raise AssertionError(f"{label} left authentication material in the checked-out repository config")
    remote = run(
        ["git", "config", "--local", "--get", "remote.origin.url"],
        env=env,
        cwd=checkout,
        check=False,
        capture=True,
    )
    if remote.returncode == 0:
        parsed_remote = urlsplit(remote.stdout.strip())
        if parsed_remote.username is not None or parsed_remote.password is not None:
            raise AssertionError(f"{label} left authentication material in the checked-out remote URL")
    elif remote.returncode != 1:
        raise AssertionError(f"{label} could not inspect the checked-out remote URL")


def run_qualified_listener(label, listener, archives, bare, parent_commit, expected_commit, timeout):
    source = listener.parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-checkout-qualified-") as temporary, Server(CheckoutFixture) as server:
        temporary = Path(temporary)
        root = temporary / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        home = temporary / "home"
        run_tmp = temporary / "tmp"
        remote = f"{server.origin}/{REPOSITORY}"
        env = listener_environment(home, run_tmp, bare, remote)

        verify = r"""set -eu
test -d checked-out/selected
test -f checked-out/selected/checkout-proof.txt
test "$(cat checked-out/selected/checkout-proof.txt)" = selected-second
test ! -e checked-out/sibling/excluded-proof.txt
test "$(git -C checked-out rev-parse HEAD)" = "$EXPECTED_COMMIT"
test "$CHECKOUT_COMMIT" = "$EXPECTED_COMMIT"
test "$(git -C checked-out rev-parse HEAD^)" = "$EXPECTED_PARENT"
test "$(git -C checked-out rev-parse --is-shallow-repository)" = false
test "$(git -C checked-out rev-list --count HEAD)" = 2
test "$(git -C checked-out rev-parse origin/main)" != "$EXPECTED_COMMIT"
test -z "$(git -C checked-out branch --show-current)"
if git -C checked-out config --local --includes --name-only --get-regexp '^(http\..*extraheader|credential\.)' >/dev/null 2>&1; then
  echo 'checkout credential config found before post action' >&2
  exit 1
else
  status=$?
  test "$status" -eq 1
fi
if grep -Eiq 'extraheader|authorization|credential|bearer[[:space:]]|basic[[:space:]]' checked-out/.git/config; then
  echo 'checkout authentication material found before post action' >&2
  exit 1
fi
origin_url=$(git -C checked-out config --local --get remote.origin.url)
case "$origin_url" in
  *://*@*)
    echo 'checkout remote URL contains authentication material before post action' >&2
    exit 1
    ;;
esac
printf '%s\n' "$CHECKOUT_COMMIT" "$(git -C checked-out rev-parse HEAD)" \
  "$(git -C checked-out rev-parse --is-shallow-repository)" \
  "$(git -C checked-out rev-list --count HEAD)" \
  "$(git -C checked-out rev-parse HEAD^)" \
  "$(cat checked-out/selected/checkout-proof.txt)" absent credentials-absent > checkout-qualified.trace
"""
        steps = [
            action_step(
                1,
                "checkout",
                {
                    "repository": REPOSITORY,
                    "ref": expected_commit,
                    "path": "checked-out",
                    "token": FIXTURE_TOKEN,
                    "github-server-url": server.origin,
                    "persist-credentials": "false",
                    "fetch-depth": "0",
                    "sparse-checkout": "selected",
                    "sparse-checkout-cone-mode": "true",
                },
            ),
            step(
                2,
                "verify-qualified-checkout-before-post",
                verify,
                env={
                    "EXPECTED_COMMIT": expected_commit,
                    "EXPECTED_PARENT": parent_commit,
                    "CHECKOUT_COMMIT": expression("steps.checkout.outputs.commit"),
                },
            ),
        ]
        server.reset(steps, archives=archives)
        output = run_fixture_job(root, server, timeout, f"{label}/qualified-checkout", environment=env)
        if server.complete.get("conclusion") != "succeeded":
            complete = json.dumps(server.complete, sort_keys=True).replace(FIXTURE_TOKEN, "[fixture token]")
            raise RuntimeError(f"{label} qualified checkout failed, completion {complete[:1200]}, output {output}")
        workspace = root / "_work/demo/demo"
        checkout = workspace / "checked-out"
        trace_path = workspace / "checkout-qualified.trace"
        trace = trace_path.read_text(encoding="utf-8").splitlines() if trace_path.exists() else None
        assert_no_checkout_credentials(f"{label} after post action", checkout, env)
        expected_trace = [
            expected_commit,
            expected_commit,
            "false",
            "2",
            parent_commit,
            "selected-second",
            "absent",
            "credentials-absent",
        ]
        observed = {"conclusion": server.complete["conclusion"], "trace": trace}
        if trace != expected_trace:
            raise AssertionError(f"{label} expected qualified trace {expected_trace!r}, observed {observed!r}")
        return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, help="original listener, required only for --benchmark-trials")
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    parser.add_argument("--benchmark-trials", type=int, help="time this many verified runs per listener and emit JSON Lines")
    parser.add_argument("--cpu", type=int, help="pin timed listener processes to this logical CPU")
    args = parser.parse_args()
    if args.benchmark_trials is not None and args.benchmark_trials < 1:
        parser.error("--benchmark-trials must be positive")
    if args.cpu is not None and (not args.benchmark_trials or args.cpu not in os.sched_getaffinity(0)):
        parser.error("--cpu requires --benchmark-trials and an available logical CPU")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    rattle = checked_candidate(parser, args)
    baseline = None
    if args.benchmark_trials:
        if args.baseline is None:
            parser.error("--benchmark-trials requires --baseline and --rattle")
        baseline, rattle = checked_listeners(parser, args)
    elif args.baseline is not None:
        parser.error("--baseline is available only with --benchmark-trials")

    with tempfile.TemporaryDirectory(prefix="runner-checkout-parity-") as temporary:
        temporary = Path(temporary)
        source_home = temporary / "source-home"
        source_tmp = temporary / "source-tmp"
        source_home.mkdir()
        source_tmp.mkdir()
        archives = download_actions(temporary, CHECKOUT)
        bare, expected_commit = create_local_repo(temporary / "local-repo", git_env(source_home, source_tmp))

        if args.benchmark_trials:
            order = [("baseline", baseline), ("rattle", rattle)] * args.benchmark_trials
            random.Random(339).shuffle(order)
            for label, listener in order:
                timings = {}
                observed = run_listener(label, listener, archives, bare, expected_commit, args.timeout,
                                        time_listener(timings, args.cpu))
                print(json.dumps({"runner": label, "checkout": CHECKOUT.commit, "repository_commit": expected_commit,
                                  "conclusion": observed["conclusion"], **timings}), flush=True)
            return

        actual = run_listener("rattle", rattle, archives, bare, expected_commit, args.timeout)
        print(
            json.dumps(
                {
                    "case": f"actions-checkout-v{CHECKOUT.version}",
                    "commit": CHECKOUT.commit,
                    "passed": True,
                    "repository_commit": expected_commit,
                    "trace": actual["trace"],
                },
                sort_keys=True,
            ),
            flush=True,
        )
        qualified_bare, parent_commit, qualified_commit = create_history_repo(
            temporary / "qualified-local-repo", git_env(source_home, source_tmp)
        )
        qualified = run_qualified_listener(
            "rattle", rattle, archives, qualified_bare, parent_commit, qualified_commit, args.timeout
        )
        print(
            json.dumps(
                {
                    "case": f"actions-checkout-v{CHECKOUT.version}-sparse-sha",
                    "commit": CHECKOUT.commit,
                    "passed": True,
                    "fetch_depth": 0,
                    "persist_credentials": False,
                    "sparse_checkout": "selected",
                    "repository_parent": parent_commit,
                    "repository_commit": qualified_commit,
                    "trace": qualified["trace"],
                },
                sort_keys=True,
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
