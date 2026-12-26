#!/usr/bin/env python3
"""Exercise the pinned Commons container-security prepare phase locally."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from runner_fixture import (
    COMMONS, PinnedAction, Server, action_step, checked_candidate, download_actions, expression,
    link_or_copy, mapping, run_fixture_job,
)


STANDARD_PROFILE = "anchore-syft-0.24.4-grype-7.4.3-upload-7.0.2"
QUALIFICATION_PROFILE = STANDARD_PROFILE + "-qualification"
REPORT_DIRECTORY = expression("format('{0}/container-security-report', runner.temp)")
SKIPPED_ACTIONS = (
    (
        PinnedAction(
            "anchore/sbom-action",
            "dfcb83b97731532d72be422cbc51ee64adb6fd56",
            "1a17ccceaf5c6a4a9e341d0f9f3698d91a8b7e5f17ea8e8648a3a746ee766c14",
        ),
        "download-syft",
    ),
    (
        PinnedAction(
            "anchore/sbom-action",
            "66cbf4bc1f1c0d2edc94016e65bc221b6bb0ad6c",
            "b57ce893c0b430dc7889bd2993dda1d2d32a2e8b8372d5ffd44f9fdd1cb4788f",
        ),
        "download-syft",
    ),
    (
        PinnedAction(
            "anchore/scan-action",
            "11983a512817154c80a9db660c1a184be7513ed6",
            "e89202e9bc5666c7d26cb5aab1be05500898773d15424c750ea45ab1e122e60b",
        ),
        "download-grype",
    ),
    (
        PinnedAction(
            "anchore/scan-action",
            "27805bf3b4e84b4a5c980df22ed233c00390a439",
            "a157f5cb1d95ae05de73616709cc2c3a3b591f6cc64161ed68db6666541a34e0",
        ),
        "download-grype",
    ),
    (
        PinnedAction(
            "actions/upload-artifact",
            "cf430e030ddbb5b0abf93d22962f4752f3646cd9",
            "082ff3f390265f902386d7fc59c52d91fdd8e9d36d4bb5fdc94f44a70ec04b75",
        ),
        "",
    ),
    (
        PinnedAction(
            "actions/upload-artifact",
            "043fb46d1a93c77aae656e7c1c64a875d1fc6a0a",
            "d14fb1cada435a236a66b448fbb370cd126564c2c2d6cb52abd14d20bcbb9748",
        ),
        "",
    ),
)


def prepare_steps(profile, tags):
    prepare = action_step(1, "prepare", COMMONS.reference("actions/container-security"), phase="prepare",
                          profile=profile, **{"report-directory": REPORT_DIRECTORY,
                                              "publish-enabled": "true" if tags else "false",
                                              "release-tags": tags})
    verify = action_step(2, "verify", {"type": 3}, shell="bash", script=r"""set -eu
test -d "$SECURITY_REPORT_DIRECTORY"
test -f "$SECURITY_REPORT_DIRECTORY/release-tags.txt"
test "$ACTUAL_ARCHIVE" = "${SECURITY_REPORT_DIRECTORY}.oci.tar"
test "$(cat "$SECURITY_REPORT_DIRECTORY/release-tags.txt")" = "$EXPECTED_RELEASE_TAGS"
printf 'ready=true\n' >> "$GITHUB_OUTPUT"
""")
    # These files live under runner.temp, which is cleaned after the job.
    verify["environment"] = mapping(SECURITY_REPORT_DIRECTORY=REPORT_DIRECTORY,
                                    ACTUAL_ARCHIVE=expression("steps.prepare.outputs.archive"),
                                    EXPECTED_RELEASE_TAGS=tags)
    return [prepare, verify]


def run_case(listener, archives, timeout, name, profile, *, tags="", rejection=None):
    job_outputs = mapping(
        repository=expression("steps.prepare.outputs.repository"),
        exporter=expression("steps.prepare.outputs.exporter"),
        archive=expression("steps.prepare.outputs.archive"),
        ready=expression("steps.verify.outputs.ready"),
    )
    with tempfile.TemporaryDirectory(prefix="runner-security-prepare-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        # The rejection comes from a child of the Commons composite. Ask
        # Run Service to attach it to the task that this fixture inspects.
        server.reset(prepare_steps(profile, tags), archives=archives, jobOutputs=job_outputs,
                     variables={"RunService.FixEmbeddedIssues": {"value": "true"}})
        # The runner resolves nested actions before it evaluates their conditions.
        server.action_paths.update((pin.repository, pin.commit, path) for pin, path in SKIPPED_ACTIONS)
        run_fixture_job(root, server, timeout, name, github_url="https://github.com/acme/security-fixture")
        job = server.complete
        conclusion = job.get("conclusion")
        if rejection:
            issues = [item for step in job.get("stepResults", []) if step.get("conclusion") == "failed"
                      for item in step.get("annotations", []) if item.get("level") == "failure"]
            if conclusion != "failed" or sum(item.get("message") == rejection for item in issues) != 1:
                raise AssertionError(f"{name} did not report the intended validation error")
            if job.get("outputs"):
                raise AssertionError(f"{name} published outputs after rejection")
        else:
            if conclusion != "succeeded":
                raise AssertionError(f"{name} failed to prepare the exporter")
            outputs = {key: row["value"] for key, row in job["outputs"].items()}
            archive = outputs["archive"]
            if not archive.endswith("/container-security-report.oci.tar"):
                raise AssertionError(f"{name} prepared the wrong archive path")
            expected = {
                "archive": archive,
                "repository": tags.split(":", 1)[0] if tags else "container-security-local",
                "exporter": ("type=image,push-by-digest=true,name-canonical=true,push=true" if tags
                             else f"type=oci,dest={archive}"),
                "ready": "true",
            }
            if outputs != expected:
                raise AssertionError(f"{name} produced unexpected exporter or job outputs")
    return {"case": f"commons-security-{name}", "passed": True, "conclusion": conclusion}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True, help="packaged Rattle bin/Runner.Listener")
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    tags = "ghcr.io/acme/security-fixture:stable\nghcr.io/acme/security-fixture:2026.12"
    with tempfile.TemporaryDirectory(prefix="runner-security-commons-") as temporary:
        archives = download_actions(temporary, COMMONS, *(pin for pin, _ in SKIPPED_ACTIONS))
        cases = [
            run_case(listener, archives, args.timeout, "local-oci", STANDARD_PROFILE),
            run_case(listener, archives, args.timeout, "ghcr-plan", QUALIFICATION_PROFILE, tags=tags),
            run_case(listener, archives, args.timeout, "unknown-profile", "custom-profile",
                     rejection="Unsupported fixed container-security profile"),
            run_case(listener, archives, args.timeout, "invalid-tag", STANDARD_PROFILE,
                     tags="docker.io/acme/security-fixture:stable", rejection="Unsupported release tag"),
        ]
    for case in cases:
        print(json.dumps(case, sort_keys=True))


if __name__ == "__main__":
    main()
