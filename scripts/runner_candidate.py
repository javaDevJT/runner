"""Exercise Commons build and verify actions with local evidence and no publication."""

import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from runner_fixture import (
    COMMONS, FIXTURE_TOKEN, ResultsFixture, Server, action_step, expression, link_or_copy, mapping, run_fixture_job,
)


IMAGE = "ghcr.io/acme/demo"
PLATFORMS = ["linux/amd64", "linux/arm64"]
DIGEST = "sha256:" + "a" * 64
ARCHIVE_HASH = hashlib.sha256(b"candidate fixture\n").hexdigest()
RELEASE = [{"component": "fixture", "image": IMAGE}]


def script(index, name, body, **variables):
    action = action_step(index, name, {"type": 3}, shell="bash", script="set -euo pipefail\n" + body)
    action["environment"] = mapping(**variables)
    return action


def candidate_steps(transport, modified):
    build = COMMONS.reference("actions/build-candidate")
    verify = COMMONS.reference("actions/verify-candidate")
    source = script(1, "source", r"""
git init -q --template= --object-format=sha1
printf 'FROM scratch\n' > Dockerfile
git add Dockerfile
git -c user.name=fixture -c user.email=fixture@example.invalid commit -qm fixture
printf 'sha=%s\n' "$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"
""")
    sha = expression("steps.source.outputs.sha")
    shared = dict(
        transport=transport, source_root=expression("github.workspace"), source_sha=sha, caller_sha=sha,
        repository=expression("github.repository"), repository_id=expression("github.repository_id"),
        run_id=expression("github.run_id"), run_attempt=expression("github.run_attempt"),
        component="fixture", image=IMAGE, platforms=",".join(PLATFORMS), commons_sha=expression("job.workflow_sha"),
    )
    prepare = action_step(2, "prepare", build, phase="prepare", dockerfile="Dockerfile", context=".", **shared)
    directory = expression("steps.prepare.outputs.candidate_directory")
    # Synthetic build and scan products exercise the same artifact contract for both transports.
    products = script(3, "products", r"""
test "$CANDIDATE" = "$RUNNER_TEMP/candidate-22-1-fixture"
test "$REPORT" = "$CANDIDATE/grype.json"
test "$ARCHIVE" = "$CANDIDATE/candidate.tar"
test -f "$DOCKERFILE"
printf '%s\n' '{"schema_version":1,"reports":{"linux/amd64":{"matches":[]},"linux/arm64":{"matches":[]}}}' > "$REPORT"
if [[ $TRANSPORT == oci-archive ]]; then printf 'candidate fixture\n' > "$ARCHIVE"; fi
""", CANDIDATE=directory, REPORT=expression("steps.prepare.outputs.report"),
                      ARCHIVE=expression("steps.prepare.outputs.archive"),
                      DOCKERFILE=expression("steps.prepare.outputs.dockerfile"), TRANSPORT=transport)
    record = action_step(4, "record", build, phase="record", candidate_directory=directory,
                         grype_report=expression("steps.prepare.outputs.report"),
                         archive=expression("steps.prepare.outputs.archive"), digest=DIGEST, **shared)
    collect = script(5, "collect", r"""
test "$CANDIDATE" = "$RUNNER_TEMP/candidate-22-1-fixture"
test -s "$CANDIDATE/evidence.json"
mkdir "$RUNNER_TEMP/incoming"
mv -- "$CANDIDATE" "$RUNNER_TEMP/incoming/fixture"
printf 'root=%s/incoming\n' "$RUNNER_TEMP" >> "$GITHUB_OUTPUT"
""", CANDIDATE=directory)
    check = {
        "candidate-root": expression("steps.collect.outputs.root"),
        "release-set": json.dumps([dict(RELEASE[0], platforms=PLATFORMS)]),
        "source-sha": sha,
    }
    accept = action_step(6, "accept", verify, **check)
    change = script(7, "change", r"""
test -n "$RELEASE"
printf '\n' >> "$RUNNER_TEMP/incoming/fixture/$PRODUCT"
""", RELEASE=expression("steps.accept.outputs.release"),
                    PRODUCT=modified)
    reject = action_step(8, "reject", verify, **check)
    reject["continueOnError"] = True
    return [source, prepare, products, record, collect, accept, change, reject]


def run_candidate_job(listener, archive, timeout, transport):
    """Verify intact evidence, then require rejection for the modified file."""
    if transport == "oci-archive":
        modified = "candidate.tar"
        field, value, diagnostic = "archive_sha256", ARCHIVE_HASH, "OCI archive checksum mismatch"
    elif transport == "registry":
        modified = "grype.json"
        field, value, diagnostic = "digest", DIGEST, "Scan report checksum mismatch"
    else:
        raise ValueError("unknown candidate transport")
    with tempfile.TemporaryDirectory(prefix="runner-evidence-") as scratch, Server(ResultsFixture) as server:
        root = Path(scratch) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        github = dict(repository="acme/demo", repository_id="21", run_id="22", run_attempt="1")
        server.reset(
            candidate_steps(transport, modified), archives={COMMONS: archive},
            variables={"system.github.results_endpoint": {"value": f"{server.origin}/"}},
            resources={"endpoints": [{
                "name": "SystemVssConnection", "url": f"{server.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                "data": {"ResultsServiceUrl": f"{server.origin}/"},
            }]},
            contextData={
                "github": {"t": 2, "d": [{"k": k, "v": v} for k, v in github.items()]},
                "job": {"t": 2, "d": [{"k": "workflow_sha", "v": COMMONS.commit}]},
                **{key: {"t": 2, "d": []} for key in ("vars", "matrix", "needs", "inputs", "strategy")},
            },
            jobOutputs=mapping(
                release=expression("steps.accept.outputs.release"),
                checksum=expression("steps.record.outputs." + field),
                outcome=expression("steps.reject.outcome"), conclusion=expression("steps.reject.conclusion"),
                rejected=expression("steps.reject.outputs.release"),
            ),
        )
        run_fixture_job(root, server, timeout, transport, github_url="https://github.com/acme/demo")
        result = server.complete
        outputs = {k: v["value"] for k, v in result.get("outputs", {}).items()}
        release = json.loads(outputs.pop("release", "null"))
        if result["conclusion"] != "succeeded" or release != RELEASE:
            raise AssertionError(f"{transport} did not verify the expected release")
        if outputs != {"checksum": value, "outcome": "failure", "conclusion": "success"}:
            raise AssertionError(f"{transport} returned unexpected record or rejection outputs")
        if diagnostic.encode() not in server.log_blobs.get(server.steps[-1]["id"], b""):
            raise AssertionError(f"{transport} verifier did not report the expected checksum error")
        return {"verified": release[0]["component"], "modified": modified,
                "outcome": outputs["outcome"], "continued": outputs["conclusion"]}
