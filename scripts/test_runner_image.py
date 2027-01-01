"""Exercise the image selection and export checks without a Docker socket."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
from textwrap import dedent
import unittest
from unittest.mock import Mock

from runner_fixture import require_fresh_package

SCRIPT = Path(__file__).with_name("check-runner-image.sh")
BASE = "registry.example:5000/team/worker@sha256:" + "a" * 64

FAKE_DOCKER = r'''#!/usr/bin/env python3
import io
import json
import os
import sys
import tarfile
from pathlib import Path

args = sys.argv[1:]
if args == ["buildx", "version"]:
    sys.exit(0)
assert args[:2] == ["buildx", "build"]
assert "--push" not in args and "--load" not in args
assert Path(args[-1], "runner.tar.gz").read_bytes() == b"candidate"
for helper in ("assemble-runner-guest.sh", "buildkit-test.sh", "check-runner-buildkit.py",
               "check-runner-mounted.py", "runner_fixture.py", "runner_oci.py"):
    assert Path(args[-1], helper).is_file()
assert "from check_runner_commons" not in Path(args[-1], "check-runner-buildkit.py").read_text()
with open(os.environ["TRACE"], "a") as log:
    print(json.dumps(args), file=log)
target = args[args.index("--target") + 1]
assert target in ("verified-worker", "verified-release")
assert set(args[args.index("--no-cache-filter") + 1].split(",")) == {"managed-worker", "docker-test"}
if target == os.environ.get("REJECT"):
    sys.exit(1)
mode = args[args.index("--output") + 1]
assert mode.startswith("type=docker,dest=")
with tarfile.open(mode.split("dest=", 1)[1], "w") as tar:
    tar.addfile(tarfile.TarInfo("manifest.json"), io.BytesIO())
'''


class WorkerImageTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.archive = self.root / "runner.tar.gz"
        self.archive.write_bytes(b"candidate")
        self.output = self.root / "image.tar"
        self.log = self.root / "calls"
        binary = self.root / "docker"
        binary.write_text(FAKE_DOCKER)
        binary.chmod(0o755)

    def test_package_and_worker_reject_stale_runner_identity(self):
        parser = Mock()
        parser.error.side_effect = ValueError("package in use")
        dockerfile = SCRIPT.parents[1] / "images" / "Dockerfile"
        worker = dockerfile.read_text().split(" AS managed-worker", 1)[1]
        start = worker.index("for file in ")
        guard = worker[start:worker.index("done;", start) + len("done;")]

        def accepted():
            return subprocess.run(["/bin/sh", "-ec", guard], cwd=self.root).returncode == 0

        require_fresh_package(parser, self.root)
        self.assertTrue(accepted())
        for name in (".runner", ".runner_migrated", ".credentials", ".credentials_migrated",
                     ".credentials_rsaparams", ".service", ".runner-rattle", ".runner-current", ".runner-releases"):
            path = self.root / name
            for link in (False, True):
                with self.subTest(name=name, symlink=link):
                    if link:
                        path.symlink_to("missing")
                    else:
                        path.touch()
                    with self.assertRaisesRegex(ValueError, "package in use"):
                        require_fresh_package(parser, self.root)
                    self.assertFalse(accepted())
                    path.unlink()

    def build(self, *args, reject="", status=0):
        env = dict(os.environ, TRACE=str(self.log), REJECT=reject, PATH=f"{self.root}:{os.environ['PATH']}")
        result = subprocess.run(
            ["bash", SCRIPT, *args, self.archive, "runner:test", self.output],
            capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertEqual(self.output.exists(), status == 0)
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_default_checks_both_and_exports_standalone(self):
        calls = self.build()
        self.assertEqual([args[args.index("--target") + 1] for args in calls],
                         ["verified-release"])
        self.assertFalse(any(item.startswith("WORKER_BASE=") for args in calls for item in args))
        self.assertNotIn("--label", calls[0])

    def test_pinned_base_exports_only_requested_target(self):
        calls = self.build("--worker-base", BASE)
        self.assertEqual([args[args.index("--target") + 1] for args in calls],
                         ["verified-worker"])
        self.assertIn(f"WORKER_BASE={BASE}", calls[-1])
        self.assertNotIn("--label", calls[0])

    def test_only_the_approved_worker_export_can_request_the_pilot_marker(self):
        repo = SCRIPT.resolve().parents[1]
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        version = (repo / "src/runnerversion").read_text().strip()
        self.archive = self.archive.rename(self.root / f"actions-runner-linux-x64-{version}.tar.gz")
        digest = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        axioms = self.root / "runner.verdict.axioms"
        manifest = self.root / "SHA256SUMS"
        args = ("--worker-base", BASE, "--pilot", commit, digest)

        def checksums():
            manifest.write_text("".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
                                        for f in (self.archive, axioms)))

        self.assertEqual(self.build("--pilot", commit, digest, status=2), [])
        self.assertEqual(self.build(*args[:3], "wrong", digest, status=2), [])
        self.assertEqual(self.build(*args[:3], "0" * 40, digest, status=1), [])
        self.assertEqual(self.build(*args[:4], "0" * 64, status=1), [])
        axioms.write_bytes(b"unapproved")
        checksums()
        self.assertEqual(self.build(*args, status=1), [])
        axioms.write_bytes((repo / "src/Runner.Rattle/foreign-contracts.txt").read_bytes())
        self.assertEqual(self.build(*args, status=1), [])
        checksums()
        self.assertEqual(self.build(*args, reject="verified-worker", status=1)[0][2:4], ["--platform", "linux/amd64"])
        self.log.unlink()
        call, = self.build(*args)
        self.assertEqual(call[call.index("--target") + 1], "verified-worker")
        self.assertIn(f"PILOT_RUNNER_COMMIT={commit}", call)
        self.assertEqual([call[i+1] for i, value in enumerate(call) if value == "--label"],
                         ["io.javadevjt.rattle.pilot-guard=v1", f"org.opencontainers.image.revision={commit}"])
        self.assertIn('test "$(./run.sh --commit)" = "$PILOT_RUNNER_COMMIT"', (repo / "images/Dockerfile").read_text())

    def test_proof_stage_contains_the_protocol_guide_and_action_dependencies(self):
        root = SCRIPT.resolve().parents[1]
        guide = "runner-github-protocol.md"
        self.assertTrue((root / "docs" / guide).is_file())
        workflow = (root / ".github/workflows/build.yml").read_text()
        build = workflow.split("--file images/ci.Dockerfile", 1)[1].split("--target candidate", 1)[0]
        self.assertIn("--build-context runner-docs=./docs", build)
        self.assertIn("--build-context runner-scripts=./scripts", build)
        self.assertIn('--build-arg "COMPARE_OPTIMIZER=${COMPARE_OPTIMIZER:?}"', build)
        self.assertIn("github.event_name == 'pull_request' && needs.source.outputs.proof_scope == 'full'", workflow)
        dockerfile = (root / "images/ci.Dockerfile").read_text()
        verify = dockerfile.split("FROM sources AS verify", 1)[1]
        self.assertIn("./src/dev.sh prove-protocol Release", verify)
        stage = verify.split("./src/dev.sh prove-protocol Release", 1)[0]
        self.assertIn(f"COPY --from=runner-docs --chown=ubuntu:ubuntu /{guide} ./docs/{guide}", stage)

        copy_fixture = "COPY --from=runner-scripts --chown=ubuntu:ubuntu /runner_fixture.py ./scripts/runner_fixture.py"
        imports = "import action_manifest_smoke, action_resolution_smoke, legacy_protocol_smoke"
        helpers = ("runner_fixture.py", "runner_console.py", "benchmark-runner-job.py", "check-runner-large-logs.py")
        for helper in helpers:
            self.assertLess(stage.index(copy_fixture.replace("runner_fixture.py", helper)), stage.index(imports))
        # Reproduce the sparse build context. Imports from this checkout or
        # the invoking user's site-packages would hide a missing dependency.
        with tempfile.TemporaryDirectory() as tmp:
            sandbox = Path(tmp)
            tests = sandbox / "src/Runner.Rattle/tests"
            tests.mkdir(parents=True)
            (sandbox / "scripts").mkdir()
            for src in (root / "src/Runner.Rattle/tests").glob("*.py"):
                (tests / src.name).write_bytes(src.read_bytes())
            for helper in helpers:
                fixture = Path("scripts") / helper
                (sandbox / fixture).write_bytes((root / fixture).read_bytes())
            subprocess.run(["python3", "-BES", "-c", imports], cwd=tests, check=True)
            for program in ("benchmark-runner-job.py", "check-runner-large-logs.py"):
                subprocess.run(["python3", "-BES", f"scripts/{program}", "--help"],
                               cwd=sandbox, stdout=subprocess.DEVNULL, check=True)

    def runner_driver(self):
        driver = self.root / "src/dev.sh"
        (self.root / "src/Runner.Rattle").mkdir(parents=True)
        driver.write_bytes((SCRIPT.parents[1] / "src/dev.sh").read_bytes())
        (self.root / "MODULE.bazel").touch()
        (self.root / "build").mkdir()
        (self.root / "build/rattle").touch(mode=0o755)
        (self.root / "runner.verdict.axioms").touch()
        for tool in ("python3", "bazelisk"):
            path = self.root / tool
            path.write_text(dedent("""\
                #!/bin/bash
                echo "${0##*/} $*" >>"$HOME/calls"
                if [[ $1 == info ]]; then echo "$HOME"; fi
                if [[ $* == *:package_linux_x64* && ! -f "$HOME/actions-runner-rattle-linux-x64.tar.gz" ]]; then
                    exit 42
                fi
            """))
            path.chmod(0o755)
        env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", HOME=str(self.root),
                   BAZEL=str(self.root / "bazelisk"), RATTLE_DIR=str(self.root),
                   RUNNER_UPSTREAM_ROOT=str(self.root), RUNNER_SOURCE_COMMIT="a" * 40)

        def calls(operation, status=0, *args):
            self.log.write_text("")
            result = subprocess.run(["bash", driver, operation, "Release", *args], env=env, cwd=self.root)
            self.assertEqual(result.returncode, status)
            return self.log.read_text().splitlines()

        return env, calls

    def test_module_lockfile_uses_the_build_override_and_exports_only_the_lock(self):
        _, calls = self.runner_driver()
        self.assertEqual(calls("update-lockfile"), [
            f"bazelisk --batch mod deps --lockfile_mode=update --override_module=rattle={self.root} "
            f"--repo_env=RUNNER_SOURCE_COMMIT={'a' * 40}",
        ])
        dockerfile = (SCRIPT.parents[1] / "images/ci.Dockerfile").read_text()
        resolve, export = dockerfile.split("FROM sources AS resolve-lockfile\n", 1)[1].split(
            "FROM scratch AS bazel-lockfile\n", 1)
        self.assertEqual(resolve.strip(), "RUN ./src/dev.sh update-lockfile")
        self.assertEqual(export.split("\n\n", 1)[0],
                         "COPY --from=resolve-lockfile /home/ubuntu/runner/src/Runner.Rattle/MODULE.bazel.lock /MODULE.bazel.lock")

    def test_fast_benchmark_only_builds_a_fixture_and_uses_its_node(self):
        env, _ = self.runner_driver()
        args = ["--baseline", "/stock/bin/Runner.Listener", "--steps", "1", "--work-root", "/dev/shm"]
        with (self.root / "python3").open("a") as harness:
            harness.write('echo "$NODE" >>"$HOME/calls"\n')
        subprocess.run(["bash", self.root / "src/dev.sh", "benchmark", *args],
                       env=env, cwd=self.root, check=True)
        build, info, run, node = self.log.read_text().splitlines()
        self.assertTrue(build.startswith("bazelisk build -c opt "))
        self.assertTrue(build.endswith(" :benchmark_layout"))
        self.assertTrue(info.startswith("bazelisk info "))
        self.assertEqual(run.split(), ["python3", "-BES", "scripts/benchmark-runner-job.py",
                                       "--paired", *args, "--rattle", f"{self.root}/benchmark/bin/Runner.Listener"])
        self.assertEqual(node, f"{self.root}/benchmark/externals/node24/bin/node")

    def test_optimizer_fixture_uses_node_from_the_package(self):
        env, calls = self.runner_driver()
        env["NODE"] = str(self.root / "unavailable-host-node")
        (self.root / "src/Runner.Rattle/foreign-contracts.txt").touch()
        listener = self.root / "verified/Runner.Listener"
        listener.parent.mkdir()
        listener.write_text('#!/bin/bash\necho "$RUNNER_SOURCE_COMMIT"\n')
        listener.chmod(0o755)
        node = self.root / "fixture-node"
        node.write_text("#!/bin/bash\necho packaged-node\n")
        node.chmod(0o755)
        with tarfile.open(self.root / "actions-runner-rattle-linux-x64.tar.gz", "w:gz") as archive:
            archive.add(listener, "bin/Runner.Listener")
            archive.add(listener, "bin/Runner.Worker")
            archive.add(node, "externals/node24/bin/node")
        # The verified control must differ from the packaged listener.
        with listener.open("a") as control:
            control.write("# control\n")
        with (self.root / "python3").open("a") as benchmark:
            benchmark.write('"${NODE:?}" >>"$HOME/calls"\n')
        commands = calls("compare-optimizer")
        self.assertIn("benchmark-runner-job.py --compare-optimizer", commands[-2])
        self.assertEqual(commands[-1], "packaged-node")

    def test_protocol_and_runner_phases_keep_all_proof_targets(self):
        env, calls = self.runner_driver()
        protocol = calls("prove-protocol")
        together = calls("prove-positive")
        self.assertEqual(protocol[:-1], together[:-2])
        self.assertTrue(any("github_protocol/check.py" in line and "--require-production-coverage" in line
                            for line in protocol))
        self.assertTrue(protocol[-1].endswith(" //github_protocol/..."))
        self.assertNotIn(":runner", protocol[-1])
        self.assertTrue(together[-2].endswith(" :runner :verified_listener //github_protocol/..."))
        # Stop at the package action, before any archive is unpacked or run.
        test = calls("test", 42)
        self.assertTrue(test[-2].endswith(" :runner_test"))
        self.assertTrue(test[-1].endswith(" :runner :verified_listener :package_linux_x64 :benchmark_layout"))
        self.assertNotIn(":benchmark_layout", calls("package", 42)[-1])

        scope = "action_identity:" + env["RUNNER_SOURCE_COMMIT"]
        controls = calls("prove-negative", 0, "linux-x64", "1", "4", scope, "/reports")
        self.assertEqual(len(controls), 2)
        for suite, call in zip(["tests/proof_negative.py", "github_protocol/negative.py"], controls):
            self.assertIn(f"{suite} --shard 1 4 --scope {scope} --report /reports", call)

        # Only the label generator needs a stand-in. Preserve all global guards.
        python = self.root / "python3"
        with python.open("a") as script:
            script.write('if [[ $* == *proof_impact.py* ]]; then echo "$LABELS"; exit "$STATUS"; fi\n')
        env.update(LABELS="//github_protocol/action_identity:all //github_protocol/foo:all", STATUS="0")
        affected = calls("prove-protocol", 0, "linux-x64", scope)
        self.assertEqual(affected[:-2], protocol[:-1])
        self.assertTrue(affected[-2].endswith("proof_impact.py targets " + scope))
        self.assertTrue(affected[-1].endswith(" " + env["LABELS"]))
        env.update(LABELS="")
        self.assertEqual(calls("prove-protocol", 0, "linux-x64", scope), affected[:-1])
        env.update(STATUS="41")
        self.assertEqual(calls("prove-protocol", 41, "linux-x64", scope), affected[:-1])

    def test_candidate_releases_build_outputs_between_checked_phases(self):
        dockerfile = (SCRIPT.parents[1] / "images/ci.Dockerfile").read_text()
        stage = dockerfile.split("FROM sources AS verify", 1)[1].split("FROM scratch AS candidate", 1)[0]
        script = stage.split("RUN --mount=", 1)[1].split("\n", 1)[1].replace("\\\n", " ")
        (self.root / "src/Runner.Rattle/tests").mkdir(parents=True)
        (self.root / "_package").mkdir()
        # Run the actual verification shell with small stand-ins for BuildKit's tools.
        for cmd in ("src/Runner.Rattle/tests/linux.sh", "src/dev.sh", "bazelisk", "python3", "df", "sha256sum"):
            path = self.root / cmd
            path.write_text(dedent("""\
                #!/bin/bash
                set -eu
                case "$0" in
                    *dev.sh)
                        action=$1
                        if [[ $1 == prove-protocol ]]; then
                            [[ $# == 4 && $4 == "action_identity:abc" ]]
                        fi ;;
                    *bazelisk)
                        [[ $PWD == "$HOME/src/Runner.Rattle" && $* == 'clean --noasync' ]]
                        action=clean ;;
                    *sha256sum)
                        [[ $PWD == "$HOME/_package" && $* == '--check SHA256SUMS' ]]
                        action=verify ;;
                    *) action=${0##*/} ;;
                esac
                echo "$action" >>"$HOME/calls"
                if [[ $(wc -l <"$HOME/calls") == "$FAIL_AT" ]]; then exit 41; fi
            """))
            path.chmod(0o755)
        calls = ["python3", "linux.sh", "prove-protocol", "df", "clean", "df", "test", "package", "clean", "verify"]
        for compare in ("false", "true"):
            expected = list(calls)
            if compare == "true":
                expected.insert(8, "compare-optimizer")
            for stop in [0, 3, 5, *range(7, len(expected) + 1)]:
                with self.subTest(compare=compare, stop=stop):
                    self.log.write_text("")
                    env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", HOME=str(self.root),
                               PROOF_SCOPE="action_identity:abc", COMPARE_OPTIMIZER=compare, FAIL_AT=str(stop))
                    result = subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=self.root, env=env)
                    self.assertEqual(result.returncode, 41 if stop else 0)
                    self.assertEqual(self.log.read_text().splitlines(), expected[:stop or None] + ["df"])

    def test_mutation_worker_respects_shard_and_propagates_failures(self):
        dockerfile = (SCRIPT.parents[1] / "images/ci.Dockerfile").read_text()
        stage = dockerfile.split("FROM sources AS mutations", 1)[1].split("FROM sources AS verify", 1)[0]
        script = stage.split("RUN ", 1)[1].replace("\\\n", " ")
        (self.root / "src/Runner.Rattle").mkdir(parents=True)
        for name, check in [
            ("src/dev.sh", '''[[ $RUNNER_BUILD_JOBS == 3 && $# == 7 ]]
[[ "$1 $2 $3 $4 $5 $6" == "prove-negative Release linux-x64 3 4 action_identity:abc" ]]
printf 0 > "$7/production"
if [[ $REJECT != missing ]]; then printf 10 > "$7/protocol"; fi'''),
            ("bazelisk", '[[ $PWD == "$HOME/src/Runner.Rattle" && $* == "clean --noasync" ]]'),
        ]:
            path = self.root / name
            path.write_text(f'#!/bin/bash\nset -eu\n{check}\necho "{name}" >> "$HOME/calls"\n'
                            f'if [[ $REJECT == "{name}" ]]; then exit 41; fi\n')
            path.chmod(0o755)
        for stop in ("", "src/dev.sh", "bazelisk", "missing", "mismatch"):
            with self.subTest(stop=stop):
                self.log.write_text("")
                env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", HOME=str(self.root),
                           SHARD_INDEX="3", SHARD_COUNT="4", RUNNER_BUILD_JOBS="2", REJECT=stop,
                           TMPDIR=str(self.root), PROOF_SCOPE="action_identity:abc",
                           EXPECTED_REPORT="4:0:11" if stop == "mismatch" else "4:0:10")
                result = subprocess.run(["bash", "-euo", "pipefail", "-c", script], cwd=self.root, env=env,
                                        capture_output=True, text=True)
                if stop in ("missing", "mismatch"):
                    self.assertNotEqual(result.returncode, 0)
                else:
                    self.assertEqual(result.returncode, 41 if stop else 0, result.stderr)
                expected = ["src/dev.sh"] if stop not in ("", "bazelisk") else ["src/dev.sh", "bazelisk"]
                self.assertEqual(self.log.read_text().splitlines(), expected)

    def test_mutation_workflow_only_reports_success_for_the_planned_commit(self):
        workflow = (SCRIPT.parents[1] / ".github/workflows/build.yml").read_text()
        linux = workflow.split("\n  linux:\n", 1)[1].split("\n  mutations:", 1)[0]
        self.assertIn('PROOF_SCOPE: ${{ needs.source.outputs.proof_scope }}', linux)
        self.assertIn('--build-arg "PROOF_SCOPE=${PROOF_SCOPE:?}"', linux)
        controls = workflow.split("id: controls\n", 1)[1].split("\n      - name:", 1)[0]
        script = dedent(controls.split("run: |\n", 1)[1])
        head = "a" * 40
        git = self.root / "git"
        git.write_text(f"#!/bin/bash\necho {head}\n")
        git.chmod(0o755)
        (self.root / "docker").write_text('#!/bin/bash\necho "$*" > "$TRACE"\nexit "$STATUS"\n')
        output = self.root / "output"

        def run(scope, report, status=0, success=True):
            output.write_text("")
            self.log.write_text("")
            env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}", GITHUB_OUTPUT=str(output),
                       TRACE=str(self.log), SHARD_INDEX="2", SHARD_COUNT="4", PROOF_SCOPE=scope,
                       EXPECTED_REPORT=report, STATUS=str(status))
            result = subprocess.run(["bash", "-eo", "pipefail", "-c", script], env=env,
                                    cwd=self.root, capture_output=True)
            self.assertEqual(result.returncode == 0, success, result.stderr)
            self.assertEqual(output.read_text(), f"shard_2={report}\n" if success else "")
            return self.log.read_text()

        scoped = "context_segment:" + head
        self.assertIn("--build-arg PROOF_SCOPE=full", run("full", "4:305:1580"))
        command = run(scoped, "4:0:3")
        self.assertIn("--build-arg PROOF_SCOPE=" + scoped, command)
        self.assertIn("--build-arg EXPECTED_REPORT=4:0:3", command)
        self.assertFalse(run(scoped, "4:0:0"))
        self.assertFalse(run("jobs:" + "b" * 40, "4:0:0", success=False))
        self.assertFalse(run("", "4:0:0", success=False))
        self.assertFalse(run(scoped, "3:0:3", success=False))
        self.assertTrue(run(scoped, "4:0:3", status=1, success=False))

    def test_contracts_requires_every_mutation_shard(self):
        workflow = (SCRIPT.parents[1] / ".github/workflows/build.yml").read_text()
        matrix = workflow.split("\n  mutations:\n", 1)[1].split("\n  workflows:", 1)[0]
        count = len(json.loads(matrix.split("shard: ", 1)[1].splitlines()[0]))
        self.assertEqual(count, 4)
        self.assertIn("max-parallel: 4", matrix)
        self.assertIn("runs-on: truenas-runner-rattle-storage-20g", matrix)
        self.assertIn("timeout-minutes: 330", matrix)
        self.assertIn("SHARD_INDEX: ${{ strategy.job-index }}", matrix)
        self.assertIn("SHARD_COUNT: ${{ strategy.job-total }}", matrix)
        self.assertIn("--no-cache-filter mutations --target mutations --output type=cacheonly", matrix)
        complete = {f"shard_{i}": f"{count}:{10 - i}:{i+1}" for i in range(count)}
        for key in complete:
            self.assertIn(key + ": ${{ steps.controls.outputs." + key + " }}", matrix)

        contracts = workflow.split("\n  contracts:\n", 1)[1].split("\n  release:", 1)[0]
        self.assertIn("SHARDS: ${{ toJSON(needs.mutations.outputs) }}", contracts)
        needs = contracts.split("needs: [", 1)[1].split("]", 1)[0].split(", ")
        gate = dedent(contracts.split("run: |\n", 1)[1].split("\n      - name:", 1)[0])

        def accepts(outputs, result="success", expected=complete, scope="full", event="push"):
            results = ["success"] * len(needs)
            results[needs.index("mutations")] = result
            env = dict(os.environ, RESULTS=json.dumps(results), SHARDS=json.dumps(outputs),
                       EXPECTED=json.dumps(expected), PROOF_SCOPE=scope, GITHUB_EVENT_NAME=event)
            return subprocess.run(["bash", "-eo", "pipefail", "-c", gate], env=env,
                                  capture_output=True, check=False).returncode == 0

        self.assertTrue(accepts(complete))
        self.assertTrue(accepts(dict(reversed(list(complete.items())))))
        empty = {key: "4:0:0" for key in complete}
        self.assertFalse(accepts(empty, expected=empty))
        self.assertTrue(accepts(empty, expected=empty, scope="docs-only:abc", event="pull_request"))
        self.assertFalse(accepts(empty, expected=empty, scope="docs-only:abc", event="workflow_dispatch"))
        self.assertFalse(accepts(empty))
        self.assertFalse(accepts(complete, scope=""))
        self.assertFalse(accepts(dict(complete, shard_0="4:9:0")))
        self.assertFalse(accepts(dict(complete, shard_2="4:8:0")))
        self.assertFalse(accepts({}, expected={}))
        for result in ("failure", "skipped", "cancelled"):
            self.assertFalse(accepts(complete, result))
        # Even an aggregate success cannot cover a skipped or repeated index.
        for index in complete:
            missing = complete.copy()
            missing.pop(index)
            self.assertFalse(accepts(missing))
            self.assertFalse(accepts(dict(missing, **{index: ""})))
            self.assertFalse(accepts(dict(missing, shard_99=str(count))))
        self.assertFalse(accepts({f"shard_{i}": "3" for i in range(3)}))
        self.assertFalse(accepts({"shard_0": "1"}))
        self.assertFalse(accepts(dict(complete, shard_0=str(count + 1))))
        self.assertFalse(accepts({}))

    def test_guest_and_export_share_the_selected_worker(self):
        dockerfile = (SCRIPT.parents[1] / "images" / "Dockerfile").read_text()
        guest = dockerfile.split(" AS guest\n", 1)[1].split("\nFROM ", 1)[0]
        self.assertNotIn("COPY ", "\n".join(line for line in guest.splitlines() if not line.startswith("#")))
        self.assertEqual(guest.count("\nRUN "), 2)
        fetch, assemble = guest.split("RUN --network=none", 1)
        self.assertNotIn("from=managed-worker", fetch)
        self.assertIn("from=managed-worker,source=/home/runner,target=/run/worker", assemble)
        self.assertIn("source=assemble-runner-guest.sh,target=/run/assemble.sh", assemble)
        self.assertIn("bash /run/assemble.sh", assemble)
        for base, target in (("runtime", "verified-release"), ("managed-worker", "verified-worker")):
            stage = dockerfile.split(f"FROM {base} AS {target}\n", 1)[1].split("\nFROM ", 1)[0]
            self.assertIn("type=bind,from=docker-test,source=/tmp/offline-passed", stage)
            self.assertIn("test -f /tmp/offline-passed", stage)

    def test_guest_assembly_limits_files_and_excludes_mounts(self):
        def write(name, value=b"binary", mode=0o755):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
            path.chmod(mode)

        # Capture the NUL-separated archive inputs without needing cpio or Docker.
        write("cpio", b"#!/bin/sh\ncat\n")
        write("boot/vmlinuz-1")
        write("ci/archives/action")
        write("run/fixture/bin/busybox")
        for tool in ("bin/docker", "bin/dockerd", "buildkitd", "docker-buildx"):
            write("run/tools/" + tool, tool.encode())
        paths = ("bin/Runner.Listener", "bin/Runner.Worker", "bin/hashFiles/index.js",
                 "run.sh", "config.sh", "svc.sh", ".runner-package",
                 "externals/node24/bin/node", "externals/node24_alpine/bin/node")
        for path in paths:
            write("run/worker/" + path, path.encode())
        for path in (".credentials", ".runner", "externals/private", "private-tool"):
            write("run/worker/" + path)
        subprocess.run(["bash", str(SCRIPT.resolve().with_name("assemble-runner-guest.sh"))],
                       cwd=self.root, check=True, env={"PATH": f"{self.root}:/usr/bin:/bin"})
        files = set((self.root / "boot-test/initrd").read_bytes().decode().split("\0"))
        self.assertFalse(any(name.startswith(("./run/", "./boot/", "./boot-test/")) for name in files))
        prefix = "./ci/runner/"
        staged = {name[len(prefix):] for name in files if name.startswith(prefix) and (self.root / name).is_file()}
        self.assertEqual(staged, set(paths))
        for path in paths:
            self.assertEqual((self.root / prefix / path).read_text(), path)
        for tool in ("bin/docker", "bin/dockerd", "bin/buildkitd", "local/lib/docker/cli-plugins/docker-buildx"):
            self.assertIn("./usr/" + tool, files)
        with tarfile.open(self.root / "ci/fixture.tar") as archive:
            self.assertIn("./bin/busybox", archive.getnames())

    def test_remote_builder_is_offline_and_precedes_the_docker_engine(self):
        dockerfile = (SCRIPT.parents[1] / "images" / "Dockerfile").read_text()
        guest = dockerfile.split(" AS guest\n", 1)[1].split("\nFROM ", 1)[0]
        self.assertIn("from=docker-tools,source=/tools,target=/run/tools", guest)
        self.assertIn("from=fixture,target=/run/fixture", guest)
        self.assertIn("python3 -B /ci/check-runner-buildkit.py --stage", guest)
        self.assertIn("runner_oci.py", guest)
        server = SCRIPT.with_name("buildkit-test.sh").read_text()
        self.assertIn("python3-bcrypt", guest)
        self.assertIn('[registry."127.0.0.1:5001"]', server)
        self.assertIn("http = false", server)
        self.assertNotIn("insecure = true", server)
        self.assertIn('ca = ["/run/builder/ca.pem"]', server)
        boot = dockerfile.split(" AS docker-test\n", 1)[1].split("\nFROM ", 1)[0]
        self.assertIn("--network=none", boot)
        self.assertIn("-nic none", boot)
        init = SCRIPT.with_name("engine-init.sh").read_text()
        self.assertLess(init.index("bash /ci/buildkit-test.sh"), init.index("dockerd --"))
        for marker in ("RUNNER_BUILDKIT_PASSED", "RUNNER_DOCKER_FIXTURE_PASSED"):
            self.assertIn(f"echo '{marker}'", init)
            self.assertIn(f"grep -Fx '{marker}'", boot)

    def test_unpinned_base_rejected_before_build(self):
        for invalid in ("worker:latest", BASE[:-1], BASE + ",unexpected", "https://" + BASE + " "):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.build("--worker-base", invalid, status=2), [])

    def test_failed_worker_smoke_blocks_export(self):
        self.build("--worker-base", BASE, reject="verified-worker", status=1)

    def test_failed_standalone_smoke_blocks_export(self):
        self.build(reject="verified-release", status=1)
