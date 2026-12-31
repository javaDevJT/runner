"""Run the candidate cleanup step with a fake GitHub artifact endpoint."""

import json
from pathlib import Path
import re
import subprocess
import tempfile
from textwrap import dedent
import unittest


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/build.yml"


class CandidateCleanupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text()
        cleanup = cls.workflow.split("\n  cleanup:\n", 1)[1]
        cls.cleanup = re.split(r"^  [\w-]+:$", cleanup, maxsplit=1, flags=re.MULTILINE)[0]
        cls.script = dedent(cls.cleanup.split("run: |\n", 1)[1])

    def test_cleanup_waits_for_consumers_and_has_no_checkout(self):
        self.assertIn("needs: [linux, workflows, image, contracts, release]", self.cleanup)
        self.assertIn("!cancelled()", self.cleanup)
        self.assertIn("needs.contracts.result == 'success'", self.cleanup)
        self.assertIn("needs.release.result == 'success'", self.cleanup)
        self.assertIn("needs.release.result == 'skipped'", self.cleanup)
        self.assertIn("!(github.event_name == 'workflow_dispatch' && github.ref == 'refs/heads/main' && inputs.publish)", self.cleanup)
        self.assertIn("github.event.pull_request.head.repo.id == github.event.repository.id", self.cleanup)
        self.assertIn("github.actor != 'dependabot[bot]'", self.cleanup)
        self.assertIn("permissions:\n      actions: write", self.cleanup)
        self.assertNotIn("uses:", self.cleanup)
        self.assertIn("PACKAGE_ID: ${{ needs.linux.outputs.artifact }}", self.cleanup)
        self.assertIn("IMAGE_ID: ${{ needs.image.outputs.artifact }}", self.cleanup)

    def test_fallback_retention_preserves_reports(self):
        uploads = re.findall(r"name: ([\w-]+)-\$\{\{ github.run_attempt \}\}\n(.*?retention-days: \d+)",
                             self.workflow, re.DOTALL)
        self.assertEqual({name: int(body.split()[-1]) for name, body in uploads},
                         {"runner-linux-x64": 2, "runner-image": 2, "runner-security": 14, "workflows": 14})

    def test_staging_can_only_retain_the_verified_package(self):
        source = self.workflow.split("\n  source:\n", 1)[1].split("\n  semgrep:\n", 1)[0]
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.stage_pilot", source)
        contracts = self.workflow.split("\n  contracts:\n", 1)[1].split("\n  release:\n", 1)[0]
        gate, receipt = contracts.split("      - name: Record the verified package", 1)
        self.assertIn("Require every validation job to pass", gate)
        self.assertIn("staged_package: ${{ steps.pilot.outputs.artifact }}", gate)
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.stage_pilot && github.run_attempt == '1'", receipt)
        self.assertIn("PACKAGE_ID: ${{ needs.linux.outputs.artifact }}", receipt)
        self.assertIn("PACKAGE_SHA256: ${{ needs.linux.outputs.sha256 }}", receipt)
        self.assertIn("needs.contracts.outputs.staged_package != needs.linux.outputs.artifact", self.cleanup)
        release = self.workflow.split("\n  release:\n", 1)[1].split("\n  cleanup:\n", 1)[0]
        self.assertIn("inputs.publish && !inputs.stage_pilot", release)
        script = dedent(receipt.split("run: |\n", 1)[1])
        for artifact, digest, passed in [("123", "f" * 64, True), ("", "f" * 64, False),
                                          ("0", "f" * 64, False), ("123", "bad", False)]:
            with self.subTest(artifact=artifact, digest=digest), tempfile.TemporaryDirectory() as tmp:
                outputs, summary = Path(tmp) / "outputs", Path(tmp) / "summary"
                result = subprocess.run(["bash", "-eu", "-o", "pipefail", "-c", script], env={
                    "GITHUB_RUN_ID": "987", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_SHA": "a" * 40,
                    "PACKAGE_ID": artifact, "PACKAGE_SHA256": digest, "GITHUB_OUTPUT": str(outputs),
                    "GITHUB_STEP_SUMMARY": str(summary),
                })
                self.assertEqual(result.returncode == 0, passed)
                if passed:
                    self.assertEqual(outputs.read_text(), "artifact=123\n")
                    for item in ["987", "123", "a" * 40, digest]:
                        self.assertIn(item, summary.read_text())
                else:
                    self.assertFalse(outputs.exists() or summary.exists())

    def run_cleanup(self, package, image=None, package_id="81", image_id="", get_status="200", delete_status="204"):
        # No network access or real token. Refuse any unexpected URL or method.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for number, metadata in (("81", package), ("93", image)):
                if metadata:
                    (root / number).write_text(json.dumps(metadata))
            stub = r"""
                curl() {
                    local method=GET out url
                    while (( $# )); do
                        case $1 in
                            --output) out=$2; shift ;;
                            --request) method=$2; shift ;;
                            https://*) url=$1 ;;
                        esac
                        shift
                    done
                    [[ "$url" =~ ^https://test.invalid/repos/javaDevJT/runner/actions/artifacts/(81|93)$ ]] || exit 77
                    local id=${url##*/}
                    if [[ $method == DELETE ]]; then
                        echo "$id" >> deleted
                        printf '%s' "$DELETE_STATUS"
                    elif [[ -f $id ]]; then
                        cp "$id" "$out"
                        printf '%s' "$GET_STATUS"
                    else
                        printf 404
                    fi
                }
            """
            result = subprocess.run(
                ["bash", "-c", dedent(stub) + self.script], check=True, cwd=temp, text=True, capture_output=True,
                env={"GITHUB_API_URL": "https://test.invalid", "GITHUB_REPOSITORY": "javaDevJT/runner",
                     "RUNNER_TEMP": temp, "TOKEN": "fake", "GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "2",
                     "PACKAGE_ID": package_id, "IMAGE_ID": image_id, "GET_STATUS": get_status,
                     "DELETE_STATUS": delete_status})
            self.messages = result.stdout
            log = root / "deleted"
            return log.read_text().splitlines() if log.exists() else []

    def test_previous_attempt_package_and_published_image(self):
        package = {"id": 81, "name": "runner-linux-x64-1", "workflow_run": {"id": 123}}
        image = {"id": 93, "name": "runner-image-2", "workflow_run": {"id": 123}}
        self.assertEqual(self.run_cleanup(package), ["81"])
        self.assertEqual(self.run_cleanup(package, image, image_id="93"), ["81", "93"])
        self.assertEqual(self.run_cleanup(None, image, image_id="93"), ["93"])
        self.assertNotIn("::warning::", self.messages)

    def test_api_errors_warn_and_do_not_block_other_cleanup(self):
        package = {"id": 81, "name": "runner-linux-x64-2", "workflow_run": {"id": 123}}
        image = {"id": 93, "name": "runner-image-2", "workflow_run": {"id": 123}}
        self.assertEqual(self.run_cleanup(package, get_status="403"), [])
        self.assertIn("::warning::Package", self.messages)
        self.assertEqual(self.run_cleanup(package, image, image_id="93", delete_status="503"), ["81", "93"])
        self.assertEqual(self.messages.count("::warning::"), 2)
        self.assertEqual(self.run_cleanup(package, delete_status="404"), ["81"])
        self.assertNotIn("::warning::", self.messages)

    def test_refuse_unrelated_or_unverifiable_artifacts(self):
        package = {"id": 81, "name": "runner-linux-x64-2", "workflow_run": {"id": 123}}
        for bad in ({"name": "runner-security-2"}, {"name": "workflows-2"}, {"name": "runner-image-2"},
                    {"name": "runner-linux-x64-2-debug"}, {"name": "runner-linux-x64-3"},
                    {"workflow_run": {"id": 124}}, {"workflow_run": None}, {"id": 93}):
            with self.subTest(bad=bad):
                self.assertEqual(self.run_cleanup(package | bad), [])
        self.assertEqual(self.run_cleanup(package, package_id="../81"), [])
