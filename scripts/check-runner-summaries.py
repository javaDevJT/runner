#!/usr/bin/env python3
"""Check GITHUB_STEP_SUMMARY uploads from a local Rattle workflow."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile

from runner_fixture import (
    FIXTURE_TOKEN,
    ResultsFixture,
    Server,
    checked_candidate,
    link_or_copy,
    mapping,
    run_fixture_job,
)


STEP_IDS = {
    "first": "00000000-0000-0000-0000-000000000101",
    "second": "00000000-0000-0000-0000-000000000102",
}
MASKED_VALUE = "summary-mask-fixture-8c2e51"
OVERSIZED_STEP = "00000000-0000-0000-0000-000000000103"
EXPECTED = {
    STEP_IDS["first"]: (
        b"## First step\n\nThis is nonblank **markdown** from the first step.\n"
    ),
    STEP_IDS["second"]: (
        b"## Second step\n\nMasked token: ***\n\n"
        b"| result | value |\n| --- | --- |\n| passed | yes |\n"
    ),
}
def run_listener(listener, server, timeout):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-summary-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)

        first_script = (
            "printf '%s%s\\n' 'summary-' 'first-output'\n"
            "printf '\\357\\273\\277%s\\r\\n\\r%s' '## First step' "
            "'This is nonblank **markdown** from the first step.' "
            '>> "$GITHUB_STEP_SUMMARY"\n'
        )
        second_script = (
            f"secret='{MASKED_VALUE[:8]}''{MASKED_VALUE[8:]}'\n"
            "printf '::add-mask::%s\\n' \"$secret\"\n"
            "printf '%s%s %s\\n' 'summary-' 'second-output' \"$secret\"\n"
            "printf '%s\\n' '## Second step' '' "
            "\"Masked token: $secret\" '' "
            "'| result | value |' '| --- | --- |' '| passed | yes |' "
            '>> "$GITHUB_STEP_SUMMARY"\n'
        )
        steps = [
            {
                "type": 4,
                "id": STEP_IDS["first"],
                "contextName": "summary_first",
                "displayName": "Write first summary",
                "condition": "success()",
                "reference": {"type": 3},
                "inputs": mapping(script=first_script, shell="bash"),
            },
            {
                "type": 4,
                "id": STEP_IDS["second"],
                "contextName": "summary_second",
                "displayName": "Write masked summary",
                "condition": "success()",
                "reference": {"type": 3},
                "inputs": mapping(script=second_script, shell="bash"),
            },
            {
                "type": 4,
                "id": OVERSIZED_STEP,
                "contextName": "oversize",
                "displayName": "Reject an oversized summary",
                "condition": "success()",
                "reference": {"type": 3},
                "inputs": mapping(script='head -c 1049600 /dev/zero > "$GITHUB_STEP_SUMMARY"', shell="bash"),
            },
        ]
        server.reset(
            steps,
            variables={"system.github.results_endpoint": {"value": f"{server.origin}/"}},
            resources={"endpoints": [{
                "name": "SystemVssConnection",
                "url": f"{server.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                "data": {"ResultsServiceUrl": f"{server.origin}/"},
            }]},
        )
        run_fixture_job(root, server, timeout, f"{listener}/summaries", github_url="https://github.com/acme/demo")
        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: summary job concluded {server.complete.get('conclusion')}; "
                               f"steps {server.complete.get('stepResults')}")
        rejected, = [step for step in server.complete["stepResults"] if step.get("external_id") == OVERSIZED_STEP]
        if rejected["conclusion"] != "succeeded":
            raise AssertionError(f"{listener}: summary rejection changed the step result")
        errors = [a for a in rejected["annotations"] if a.get("level") == "failure"]
        if len(errors) != 1 or not errors[0].get("message", "").startswith(
                "$GITHUB_STEP_SUMMARY upload aborted, supports content up to a size of 1024k, got 1025k."):
            raise AssertionError(f"{listener}: expected one size error without failing the job")

        if set(server.summary_blobs) != set(EXPECTED):
            raise AssertionError(f"{listener}: expected uploads only for supported sizes, got "
                                 f"{sorted(server.summary_blobs)}; calls {server.calls[-20:]}")
        for step_id, expected in EXPECTED.items():
            observed = server.summary_blobs[step_id]
            if observed != expected:
                raise AssertionError(f"{listener}: uploaded summary for {step_id} was {observed!r}, "
                                     f"expected {expected!r}")
        if MASKED_VALUE.encode() in server.summary_blobs[STEP_IDS["second"]]:
            raise AssertionError(f"{listener}: synthetic mask was not redacted from the uploaded summary")

        if server.signed_uploads or server.log_metadata.count(None) != 1:
            raise AssertionError(f"{listener}: expected a finalized job log and no unused signed URLs")
        job_log = server.log_blobs[None]
        markers = [b"summary-first-output", b"summary-second-output ***"]
        if MASKED_VALUE.encode() in job_log or any(job_log.count(marker) != 1 for marker in markers):
            raise AssertionError(f"{listener}: expected both redacted messages once in the job log")
        if job_log.find(markers[0]) > job_log.find(markers[1]):
            raise AssertionError(f"{listener}: job log messages out of order")
        for step_id, marker in zip(STEP_IDS.values(), markers):
            if server.log_metadata.count(step_id) != 1 or server.log_blobs[step_id].count(marker) != 1:
                raise AssertionError(f"{listener}: missing or duplicated log for step {step_id}")
            if MASKED_VALUE.encode() in server.log_blobs[step_id]:
                raise AssertionError(f"{listener}: unmasked value in step log")

        request_summary = {step_id: {} for step_id in EXPECTED}
        for method, data in server.summary_requests:
            step_id = data["step_backend_id"]
            if method in request_summary[step_id]:
                raise AssertionError(f"{listener}: duplicate {method} for step {step_id}")
            request_summary[step_id][method] = {
                key: value for key, value in data.items() if key != "uploaded_at"
            }
        expected_methods = {"GetStepSummarySignedBlobURL", "CreateStepSummaryMetadata"}
        for step_id, requests in request_summary.items():
            if set(requests) != expected_methods:
                raise AssertionError(f"{listener}: expected signed URL and metadata calls per step, "
                                     f"got {step_id}: {requests}")
        return {
            "job_log": [marker.decode() for marker in markers],
            "summary_uploads": {
                name: {
                    "bytes": len(server.summary_blobs[step_id]),
                    "sha256": hashlib.sha256(server.summary_blobs[step_id]).hexdigest(),
                    "content": server.summary_blobs[step_id].decode("utf-8"),
                }
                for name, step_id in STEP_IDS.items()
            },
            "summary_requests": {name: request_summary[step_id] for name, step_id in STEP_IDS.items()},
            "step_results": [
                {key: result.get(key) for key in ("number", "name", "action_name", "type", "conclusion")}
                for result in server.complete.get("stepResults", [])
            ],
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    with Server(ResultsFixture) as server:
        result = run_listener(listener, server, args.timeout)
    print(json.dumps({"case": "github-step-summary-loopback", "passed": True, **result}, sort_keys=True))


if __name__ == "__main__":
    main()
