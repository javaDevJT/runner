"""Exercise the trusted workflow's selectors and patch handling with a fake BuildKit."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
from textwrap import dedent
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/renovate-ci.yml").read_text()
LOCK = "src/Runner.Rattle/MODULE.bazel.lock"
CURRENT = '{"lockFileVersion":28,"registryFileHashes":{}}\n'
UPDATED = '{"lockFileVersion":28,"registryFileHashes":{"new":"hash"}}\n'


def script(name):
    step = WORKFLOW.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]
    return dedent(step.split("run: |\n", 1)[1])


class BazelLockfileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.lock = self.root / LOCK
        self.lock.parent.mkdir(parents=True)
        self.lock.write_text(CURRENT)
        self.output = self.root / "step-output"
        self.env = dict(PATH=f"{self.root}:{os.environ['PATH']}", HOME=str(self.root),
                        RUNNER_TEMP=str(self.root), GITHUB_OUTPUT=str(self.output))
        self.git("init", "-q")
        self.git("add", LOCK)
        self.base = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, env=self.env, text=True).strip()

    def commit(self):
        self.git("-c", "user.name=Fixture", "-c", "user.email=ci@example.invalid", "commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def step(self, name, *, success=True, **env):
        self.output.write_text("")
        result = subprocess.run(["bash", "-eo", "pipefail", "-c", script(name)], cwd=self.root,
                                env=self.env | env, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return self.output.read_text().strip()

    def test_only_bazel_managers_delegate_to_ci(self):
        rules = json.loads((ROOT / "renovate.json").read_text())["packageRules"]
        delegated = [rule["matchManagers"] for rule in rules if rule.get("skipArtifactsUpdate")]
        self.assertEqual(delegated, [["bazelisk", "bazel-module"]])
        self.assertIn("permissions:\n  contents: read", WORKFLOW)
        self.assertNotIn(": write", WORKFLOW)
        self.assertLess(WORKFLOW.index("Verify same-repository Renovate changes"),
                        WORKFLOW.index("Select Bazel lockfile inputs"))
        self.assertLess(WORKFLOW.index("uses: actions/upload-artifact@"),
                        WORKFLOW.index("Require a current Bazel lockfile"))
        self.assertEqual(WORKFLOW.count("if: steps.lockfile.outputs.patch != ''"), 2)
        self.step("Require a current Bazel lockfile", success=False)

    def test_select_pr_push_and_manual_dispatch(self):
        def selected(event, base):
            return self.step("Select Bazel lockfile inputs", GITHUB_EVENT_NAME=event, BASE_SHA=base)

        self.assertEqual(selected("workflow_dispatch", ""), "bazel=true")
        self.assertEqual(selected("push", "0" * 40), "bazel=true")
        self.lock.write_text(UPDATED)
        self.git("add", LOCK)
        advanced_base = self.commit()
        self.git("checkout", "-q", "-b", "proposal", self.base)
        (self.root / "README.md").touch()
        self.git("add", "README.md")
        previous = self.commit()
        self.assertEqual(selected("pull_request", advanced_base), "")
        self.assertEqual(selected("push", self.base), "")
        for path in ("src/Runner.Rattle/.bazelversion", "src/Runner.Rattle/MODULE.bazel", LOCK,
                     "src/Runner.Rattle/setup-toolchain.sh", "images/ci.Dockerfile"):
            with self.subTest(path=path):
                (self.root / path).parent.mkdir(parents=True, exist_ok=True)
                (self.root / path).write_text("updated\n")
                self.git("add", path)
                head = self.commit()
                self.assertEqual(selected("pull_request", previous), "bazel=true")
                self.assertEqual(selected("push", previous), "bazel=true")
                previous = head

    def test_only_valid_changed_output_yields_an_applicable_patch(self):
        docker = self.root / "docker"
        docker.write_text("""#!/bin/bash
set -eu
[[ "$1 $2" == "buildx build" && "$*" == *"--target bazel-lockfile"* ]]
while [[ "$1" != --output ]]; do shift; done
[[ "$2" == type=local,dest=* && "$3" == src ]]
out=${2#type=local,dest=}
mkdir -p "$out"
printf '%s' "$CANDIDATE" > "$out/MODULE.bazel.lock"
exit "$BUILD_STATUS"
""")
        docker.chmod(0o755)

        def refresh(candidate, status=0, success=True):
            return self.step("Regenerate the Bazel module lockfile", CANDIDATE=candidate,
                             BUILD_STATUS=str(status), success=success)

        self.assertEqual(refresh(CURRENT), "")
        self.assertEqual(refresh(UPDATED, status=1, success=False), "")
        self.assertEqual(refresh("{}", success=False), "")
        self.assertEqual(refresh(CURRENT + UPDATED, success=False), "")
        self.lock.unlink()
        self.lock.symlink_to(self.output)
        self.assertEqual(refresh(UPDATED, success=False), "")
        self.lock.unlink()
        self.lock.write_text(CURRENT)
        for missing in (False, True):
            with self.subTest(missing=missing):
                if missing:
                    self.lock.unlink()
                key, path = refresh(UPDATED).split("=", 1)
                self.assertEqual(key, "patch")
                self.assertEqual(self.lock.exists(), not missing)
                if not missing:
                    self.assertEqual(self.lock.read_text(), CURRENT)
                self.git("apply", path)
                self.assertEqual(self.lock.read_text(), UPDATED)
                self.assertEqual(self.git("diff", "--name-only"), LOCK)
