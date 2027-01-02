#!/usr/bin/env python3
"""Check large masked step and job log uploads over loopback."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile

from runner_fixture import (
    FIXTURE_TOKEN,
    MAX_UPLOAD_BYTES,
    ResultsFixture,
    Server,
    checked_candidate,
    link_or_copy,
    mapping,
    run_fixture_job,
)


STEP_ID = "00000000-0000-0000-0000-000000000301"
MASKED_VALUE = "large-log-secret-fixture-a61c94"
LINE_COUNT = 1800
PAD_LENGTH = 1536
MIN_UPLOAD_BYTES = 2 * 1024 * 1024
RECORD = re.compile(
    r"LARGELOG-(?:BEGIN\|\d{6}\|sentinel|END\|\d{6}\|sentinel|"
    r"LINE\|\d{4}\|x{1536}|BOUNDARY-1M\|\d{4}\|MASK=\*\*\*\|x{1536}|"
    r"BOUNDARY-2M\|\d{4}\|x{1536})"
)


class SignedUploads(ResultsFixture):
    def do_PUT(self):
        # The runner already has the grant and the complete masked body.
        # Check the wire header directly, independent of scheduling or RTT.
        if "Expect" in self.headers:
            self.server.errors.append(AssertionError("signed upload requested a 100 Continue handshake"))
        self.reject = self.server.reject_step and self.server.signed_uploads.get(
            self.path.partition("?")[2]) == ("/log-blob", STEP_ID)
        super().do_PUT()

    def reply(self, status, value=None):
        # Let ResultsFixture validate and retain the single-block body, then
        # deny its final acknowledgement. The job archive must still succeed.
        if self.command == "PUT" and self.reject and status == 201:
            self.server.rejections += 1
            status = 403
        super().reply(status, value)


def expected_lines(count):
    lines = ["LARGELOG-BEGIN|000000|sentinel"]
    for number in range(1, count + 1):
        padded_number = f"{number:04d}"
        if number == 679:
            line = f"LARGELOG-BOUNDARY-1M|{padded_number}|MASK=***|"
        elif number == 1358:
            line = f"LARGELOG-BOUNDARY-2M|{padded_number}|"
        else:
            line = f"LARGELOG-LINE|{padded_number}|"
        lines.append(line + "x" * PAD_LENGTH)
    lines.append(f"LARGELOG-END|{count:06d}|sentinel")
    return lines


EXPECTED_LINES = expected_lines(LINE_COUNT)
EXPECTED_BYTES = sum(len(line.encode("utf-8")) + 1 for line in EXPECTED_LINES)
if not MIN_UPLOAD_BYTES < EXPECTED_BYTES < MAX_UPLOAD_BYTES:
    raise RuntimeError(f"fixture payload is {EXPECTED_BYTES} bytes; it must be between 2 and 5 MiB")


def large_script(count):
    return (
        f"secret='{MASKED_VALUE[:11]}''{MASKED_VALUE[11:]}'\n"
        "printf '::add-mask::%s\\n' \"$secret\"\n"
        f"pad=$(printf '%{PAD_LENGTH}s' '' | tr ' ' x)\n"
        "printf 'LARGELOG-%s|000000|sentinel\\n' BEGIN\n"
        f"i=1\nwhile [ $i -le {count} ]; do\n"
        "  printf -v id '%04d' \"$i\"\n"
        "  if [ $i -eq 679 ]; then\n"
        "    printf 'LARGELOG-BOUNDARY-1M|%s|MASK=%s|%s\\n' \"$id\" \"$secret\" \"$pad\"\n"
        "  elif [ $i -eq 1358 ]; then\n"
        "    printf 'LARGELOG-BOUNDARY-2M|%s|%s\\n' \"$id\" \"$pad\"\n"
        "  else\n"
        "    printf 'LARGELOG-LINE|%s|%s\\n' \"$id\" \"$pad\"\n"
        "  fi\n  i=$((i+1))\ndone\n"
        f"printf 'LARGELOG-%s|{count:06d}|sentinel\\n' END\n"
    )


def expected_records(blob, label, expected):
    if blob is None:
        raise AssertionError(f"{label}: required uploaded log is missing")
    if MASKED_VALUE.encode("utf-8") in blob:
        raise AssertionError(f"{label}: the masked synthetic secret appeared in an uploaded log")
    observed = RECORD.findall(blob.decode("utf-8", "replace"))
    if observed != expected:
        mismatch = next((index for index, pair in enumerate(zip(observed, expected)) if pair[0] != pair[1]), None)
        raise AssertionError(
            f"{label}: expected {len(expected)} ordered synthetic lines, got {len(observed)}; "
            f"first mismatch index {mismatch}"
        )
    return hashlib.sha256("\n".join(observed).encode("utf-8")).hexdigest()


def run_listener(listener, server, timeout, *, sdk, single=False, reject_step=False):
    source = listener.resolve().parent.parent
    count = LINE_COUNT // 2 if single else LINE_COUNT
    expected = expected_lines(count)
    with tempfile.TemporaryDirectory(prefix="runner-large-log-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        steps = [{
            "type": 4,
            "id": STEP_ID,
            "contextName": "large_log_step",
            "displayName": "Emit large deterministic log",
            "condition": "success()",
            "reference": {"type": 3},
            "inputs": mapping(script=large_script(count), shell="bash"),
        }]
        server.reset(
            steps,
            variables={
                "system.github.results_endpoint": {"value": f"{server.origin}/"},
                "system.github.results_upload_with_sdk": {"value": str(sdk).lower()},
            },
            resources={"endpoints": [{
                "name": "SystemVssConnection",
                "url": f"{server.origin}/run/",
                "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
                "data": {"ResultsServiceUrl": f"{server.origin}/"},
            }]},
        )
        server.sdk = sdk
        server.reject_step = reject_step
        server.rejections = 0
        run_fixture_job(root, server, timeout, f"{listener}/large-logs", github_url="https://github.com/acme/demo")
        if server.complete.get("conclusion") != "succeeded" or server.signed_uploads:
            raise AssertionError(f"{listener}: failed job or unused signed URLs")
        if server.rejections != int(reject_step):
            raise AssertionError(f"{listener}: missed or retried a rejected step upload")
        result = {"separate_seal": sdk}
        for scope, name in [(STEP_ID, "step"), (None, "job")]:
            blob = server.log_blobs.get(scope, b"")
            low, high = (1024 * 1024, MIN_UPLOAD_BYTES) if single else (MIN_UPLOAD_BYTES, MAX_UPLOAD_BYTES)
            if not low < len(blob) < high:
                raise AssertionError(f"{listener}: unexpected {name} archive size {len(blob)}")
            if single:
                if scope in server.blocks:
                    raise AssertionError(f"{listener}: unexpected append for a single {name} block")
            elif scope not in server.sealed or len(server.blocks[scope]) < 2:
                raise AssertionError(f"{listener}: missing blocks or final seal for {name}")
            elif server.rotations[scope]:
                raise AssertionError(f"{listener}: missing final flush after rotation for {name}")
            # ResultsFixture validates the backend IDs, timestamp and line count.
            rejected = reject_step and scope == STEP_ID
            if server.log_metadata.count(scope) != (0 if rejected else 1):
                raise AssertionError(f"{listener}: incorrect {name} metadata count")
            result[name] = {"blocks": 1 if single else len(server.blocks[scope]), "bytes": len(blob),
                            "lines": len(blob.splitlines()), "sha256": expected_records(blob, f"{listener} {name}", expected)}
        progress = [step["status"] for step in server.step_updates if step.get("external_id") == STEP_ID]
        if progress != [3, 6]:
            raise AssertionError(f"{listener}: missing or repeated step progress")
        finished, = [step for step in server.complete["stepResults"] if step.get("external_id") == STEP_ID]
        if reject_step and "completed_log_lines" in finished:
            raise AssertionError(f"{listener}: rejected step log reported as complete")
        if not reject_step and finished.get("completed_log_lines") != result["step"]["lines"]:
            raise AssertionError(f"{listener}: step line count must reflect the acknowledged upload")
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    candidate_listener = checked_candidate(parser, args)
    with Server(SignedUploads) as server:
        candidate = run_listener(candidate_listener, server, args.timeout, sdk=True)
        # In 2.339.0 the non-SDK client adds Content-Type twice during
        # AppendBlob creation. Exercise the inline seal against the fixture.
        fallback = run_listener(candidate_listener, server, args.timeout, sdk=False)
        single = run_listener(candidate_listener, server, args.timeout, sdk=False, single=True)
        rejected = run_listener(candidate_listener, server, args.timeout, sdk=True, single=True, reject_step=True)
    print(json.dumps({"case": "runner-large-results-log-loopback", "passed": True,
                      "synthetic_output_bytes": EXPECTED_BYTES, "candidate": candidate}, sort_keys=True))
    print(json.dumps({"case": "runner-large-results-log-inline-seal", "passed": True,
                      "synthetic_output_bytes": EXPECTED_BYTES, "candidate": fallback}, sort_keys=True))
    print(json.dumps({"case": "runner-large-results-log-single-block", "passed": True, "candidate": single}, sort_keys=True))
    print(json.dumps({"case": "runner-large-results-log-step-rejected", "passed": True, "candidate": rejected}, sort_keys=True))


if __name__ == "__main__":
    main()
