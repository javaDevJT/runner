#!/usr/bin/env python3
"""Check large masked step and job log uploads over loopback."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile
from urllib.parse import parse_qs, urlsplit

from runner_fixture import (
    FIXTURE_TOKEN,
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
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
BLOCK_BYTES = 2 * 1024 * 1024
UTC_STAMP = re.compile(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{7}Z ")
MIN_UPLOAD_BYTES = 2 * 1024 * 1024
RECORD = re.compile(
    r"LARGELOG-(?:BEGIN\|\d{6}\|sentinel|END\|\d{6}\|sentinel|"
    r"LINE\|\d{4}\|x{1536}|BOUNDARY-1M\|\d{4}\|MASK=\*\*\*\|x{1536}|"
    r"BOUNDARY-2M\|\d{4}\|x{1536})"
)


def expected_lines():
    lines = ["LARGELOG-BEGIN|000000|sentinel"]
    for number in range(1, LINE_COUNT + 1):
        padded_number = f"{number:04d}"
        if number == 679:
            line = f"LARGELOG-BOUNDARY-1M|{padded_number}|MASK=***|"
        elif number == 1358:
            line = f"LARGELOG-BOUNDARY-2M|{padded_number}|"
        else:
            line = f"LARGELOG-LINE|{padded_number}|"
        lines.append(line + "x" * PAD_LENGTH)
    lines.append(f"LARGELOG-END|{LINE_COUNT:06d}|sentinel")
    return lines


def rotates(body):
    """Each signed PUT contains one full PagingLogger file."""
    if not body.startswith(b"\xef\xbb\xbf"):
        raise AssertionError("missing UTF-8 preamble")
    measured = 0
    for row in body[3:].splitlines(keepends=True):
        if not UTC_STAMP.match(row) or not row.endswith(b"\n") or row.endswith(b"\r\n"):
            raise AssertionError("missing UTC prefix or split log message")
        if measured >= BLOCK_BYTES:
            raise AssertionError("log writer failed to rotate after the triggering row")
        measured += len(row) - 1
    return measured >= BLOCK_BYTES


EXPECTED_LINES = expected_lines()
EXPECTED_BYTES = sum(len(line.encode("utf-8")) + 1 for line in EXPECTED_LINES)
if not MIN_UPLOAD_BYTES < EXPECTED_BYTES < MAX_UPLOAD_BYTES:
    raise RuntimeError(f"fixture payload is {EXPECTED_BYTES} bytes; it must be between 2 and 5 MiB")


def large_script():
    return (
        f"secret='{MASKED_VALUE[:11]}''{MASKED_VALUE[11:]}'\n"
        "printf '::add-mask::%s\\n' \"$secret\"\n"
        f"pad=$(printf '%{PAD_LENGTH}s' '' | tr ' ' x)\n"
        "printf 'LARGELOG-%s|000000|sentinel\\n' BEGIN\n"
        f"i=1\nwhile [ $i -le {LINE_COUNT} ]; do\n"
        "  printf -v id '%04d' \"$i\"\n"
        "  if [ $i -eq 679 ]; then\n"
        "    printf 'LARGELOG-BOUNDARY-1M|%s|MASK=%s|%s\\n' \"$id\" \"$secret\" \"$pad\"\n"
        "  elif [ $i -eq 1358 ]; then\n"
        "    printf 'LARGELOG-BOUNDARY-2M|%s|%s\\n' \"$id\" \"$pad\"\n"
        "  else\n"
        "    printf 'LARGELOG-LINE|%s|%s\\n' \"$id\" \"$pad\"\n"
        "  fi\n  i=$((i+1))\ndone\n"
        f"printf 'LARGELOG-%s|{LINE_COUNT:06d}|sentinel\\n' END\n"
    )


class LargeLogFixture(ResultsFixture):
    def route(self):
        request = urlsplit(self.path)
        blob_type = self.headers.get("x-ms-blob-type")
        if self.command != "PUT" or request.path != "/log-blob" or blob_type == "BlockBlob":
            return super().route()
        params = parse_qs(request.query, strict_parsing=True)
        signature, = params.pop("sig")
        sig = "sig=" + signature
        server = self.server
        if "Authorization" in self.headers or sig not in server.signed_uploads:
            raise AssertionError("unknown signed URL or credentials leaked into blob upload")
        path, scope = server.signed_uploads[sig]
        if path != request.path or scope in server.sealed or scope in server.log_metadata:
            raise AssertionError("wrong blob or a write after finalization")
        server.calls.append((self.command, path))
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 <= length <= MAX_UPLOAD_BYTES:
            raise AssertionError("invalid block size")
        body = self.rfile.read(length)
        if len(body) != length:
            raise AssertionError("incomplete PUT")
        if blob_type == "AppendBlob":
            if body or params or scope in server.log_blobs:
                raise AssertionError("expected a single empty AppendBlob creation")
            if server.sdk and (self.headers.get("x-ms-blob-content-type") != "text/plain"
                               or self.headers.get("If-None-Match") != "*"):
                raise AssertionError("expected conditional creation with text log metadata")
            server.log_blobs[scope] = bytearray()
            server.blocks[scope] = []
        elif params == {"comp": ["seal"]}:
            if not server.sdk or body or server.blocks[scope][-1] != sig:
                raise AssertionError("expected an empty seal on the final block's signed URL")
            server.sealed.add(scope)
            del server.signed_uploads[sig]
            # Azure returns 200 on a seal and 201 on a create or append.
            self.reply(200)
            return
        else:
            if scope not in server.blocks:
                raise AssertionError("append before AppendBlob creation")
            blocks = server.blocks[scope]
            if not body or params.pop("comp", []) != ["appendblock"] or sig in blocks:
                raise AssertionError("each block must use a fresh signed URL and contain data")
            if blocks and not server.rotations[scope]:
                raise AssertionError("another block followed a short final page")
            server.rotations[scope] = rotates(body)
            if blocks:
                del server.signed_uploads[blocks[-1]]
            blocks.append(sig)
            server.log_blobs[scope].extend(body)
            if server.sdk:
                if params or self.headers.get("Content-Type") != "application/octet-stream":
                    raise AssertionError("expected a binary Azure append")
            else:
                final = params == {"seal": ["true"]}
                if (params and not final) or self.headers.get("x-ms-blob-sealed") != str(final):
                    raise AssertionError("inconsistent final append flag")
                if final:
                    server.sealed.add(scope)
                    del server.signed_uploads[sig]
        self.reply(201)


def expected_records(blob, label):
    if blob is None:
        raise AssertionError(f"{label}: required uploaded log is missing")
    if MASKED_VALUE.encode("utf-8") in blob:
        raise AssertionError(f"{label}: the masked synthetic secret appeared in an uploaded log")
    observed = RECORD.findall(blob.decode("utf-8", "replace"))
    if observed != EXPECTED_LINES:
        mismatch = next((index for index, pair in enumerate(zip(observed, EXPECTED_LINES)) if pair[0] != pair[1]), None)
        raise AssertionError(
            f"{label}: expected {len(EXPECTED_LINES)} ordered synthetic lines, got {len(observed)}; "
            f"first mismatch index {mismatch}"
        )
    return hashlib.sha256("\n".join(observed).encode("utf-8")).hexdigest()


def run_listener(listener, server, timeout, *, sdk):
    source = listener.resolve().parent.parent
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
            "inputs": mapping(script=large_script(), shell="bash"),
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
        server.blocks = {}
        server.rotations = {}
        server.sealed = set()
        run_fixture_job(root, server, timeout, f"{listener}/large-logs", github_url="https://github.com/acme/demo")
        if server.complete.get("conclusion") != "succeeded" or server.signed_uploads:
            raise AssertionError(f"{listener}: failed job or unused signed URLs")
        result = {"separate_seal": sdk}
        for scope, name in [(STEP_ID, "step"), (None, "job")]:
            blob = server.log_blobs.get(scope, b"")
            if not MIN_UPLOAD_BYTES < len(blob) < MAX_UPLOAD_BYTES:
                raise AssertionError(f"{listener}: unexpected {name} archive size {len(blob)}")
            if scope not in server.sealed or len(server.blocks[scope]) < 2:
                raise AssertionError(f"{listener}: missing blocks or final seal for {name}")
            if server.rotations[scope]:
                raise AssertionError(f"{listener}: missing final flush after rotation for {name}")
            # ResultsFixture validates the backend IDs, timestamp and line count.
            if server.log_metadata.count(scope) != 1:
                raise AssertionError(f"{listener}: missing or repeated {name} metadata")
            result[name] = {"blocks": len(server.blocks[scope]), "bytes": len(blob), "lines": len(blob.splitlines()),
                            "sha256": expected_records(blob, f"{listener} {name}")}
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    candidate_listener = checked_candidate(parser, args)
    with Server(LargeLogFixture) as server:
        candidate = run_listener(candidate_listener, server, args.timeout, sdk=True)
        # In 2.339.0 the non-SDK client adds Content-Type twice during
        # AppendBlob creation. Exercise the inline seal against the fixture.
        fallback = run_listener(candidate_listener, server, args.timeout, sdk=False)
    print(json.dumps({"case": "runner-large-results-log-loopback", "passed": True,
                      "synthetic_output_bytes": EXPECTED_BYTES, "candidate": candidate}, sort_keys=True))
    print(json.dumps({"case": "runner-large-results-log-inline-seal", "passed": True,
                      "synthetic_output_bytes": EXPECTED_BYTES, "candidate": fallback}, sort_keys=True))


if __name__ == "__main__":
    main()
