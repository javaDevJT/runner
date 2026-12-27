#!/usr/bin/env python3
"""Differentially check the per-step GITHUB_ARTIFACTS subject files."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import tempfile

from runner_fixture import Server, checked_candidate, link_or_copy, mapping, run_fixture_job


STEP_IDS = [
    "00000000-0000-0000-0000-000000000201",
    "00000000-0000-0000-0000-000000000202",
    "00000000-0000-0000-0000-000000000203",
]
OCI_ENTRY = "oci://registry.example/acme/tool@sha256:" + "ab" * 32


def file_digest(contents):
    return "sha256:" + hashlib.sha256(contents).hexdigest()


def subject(name, digest, kind):
    return {"name": name, "digest": digest, "kind": kind}


def subjects_json(subjects):
    return json.dumps({"version": 1, "subjects": sorted(subjects, key=lambda item: item["name"])},
                      separators=(",", ":"))


def assert_list(expected):
    return (
        ': "${GITHUB_ARTIFACTS_LIST:?missing GITHUB_ARTIFACTS_LIST}"\n'
        'actual=$(cat "$GITHUB_ARTIFACTS_LIST")\n'
        f"expected={shlex.quote(expected)}\n"
        'if [ "$actual" != "$expected" ]; then\n'
        '  printf "unexpected GITHUB_ARTIFACTS_LIST: %s\\n" "$actual" >&2\n'
        '  exit 1\n'
        'fi\n'
    )


def declare_entries(*entries):
    quoted = " ".join(shlex.quote(entry) for entry in entries)
    return f"printf '%s\\n' {quoted} > \"$GITHUB_ARTIFACTS\"\n"


def step(index, name, script):
    return {
        "type": 4,
        "id": STEP_IDS[index],
        "contextName": f"artifact_subject_{index + 1}",
        "displayName": name,
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(script="set -eu\ncd \"$GITHUB_WORKSPACE\"\n" + script, shell="bash"),
    }


def enabled_steps():
    first_bytes = b"first artifact subject\n"
    later_bytes = b"later artifact subject\n"
    first = subject("bundle.txt", file_digest(first_bytes), "file")
    later = subject("later.txt", file_digest(later_bytes), "file")
    oci = subject("registry.example/acme/tool", "sha256:" + "ab" * 32, "oci")
    empty = subjects_json([])
    after_first = subjects_json([first, oci])
    # The underscore disqualifies this prefix as a URI scheme. The suffix
    # still identifies a bare OCI reference in CreateArtifactsFileCommand.
    bare = subject("name_x://thing", "sha384:" + "cd" * 48, "oci")
    after_second = subjects_json([first, oci, later, bare])
    return [
        step(0, "Declare initial artifact subjects",
             assert_list(empty)
             + "printf '%s\\n' 'first artifact subject' > bundle.txt\n"
             + declare_entries("bundle.txt", "bundle.txt", OCI_ENTRY)),
        step(1, "Declare duplicate and later subjects",
             assert_list(after_first)
             + "printf '%s\\n' 'later artifact subject' > later.txt\n"
             + declare_entries("bundle.txt", OCI_ENTRY, "later.txt", "name_x://thing@sha384:" + "CD" * 48)),
        step(2, "Read aggregate from earlier steps", assert_list(after_second)),
    ]


def disabled_steps():
    return [
        step(0, "Write ignored artifact subject",
             "printf '%s\\n' 'disabled artifact subject' > ignored.txt\n"
             + declare_entries("ignored.txt")),
        step(1, "Read empty disabled subject list", assert_list("")),
    ]


def invalid_steps():
    return [
        step(0, "Declare missing artifact file", declare_entries("missing-subject.txt")),
        step(1, "This step must be skipped", "exit 0\n"),
    ]


def run_case(listener, server, timeout, case, steps, *, enabled):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-subjects-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        (root / "_work/demo/demo").mkdir(parents=True, exist_ok=True)
        server.reset(steps)
        environment = {"ACTIONS_RUNNER_ALLOW_ARTIFACTS_FILE": "true" if enabled else "false"}
        if "NODE" in os.environ:
            environment["NODE"] = os.environ["NODE"]
        run_fixture_job(root, server, timeout, f"{listener}/{case}",
                        github_url="https://github.com/acme/demo", environment=environment)

        complete = server.complete
        if complete is None:
            raise AssertionError(f"{listener}/{case}: no completion result")
        step_results = [
            {key: item.get(key) for key in ("number", "name", "conclusion")}
            for item in complete.get("stepResults", [])
        ]
        return {"conclusion": complete.get("conclusion"), "steps": step_results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    cases = [
        ("enabled-aggregate", enabled_steps, True, "succeeded"),
        ("disabled-noop", disabled_steps, False, "succeeded"),
        ("invalid-command-fails", invalid_steps, True, "failed"),
    ]
    observed = {}
    with Server() as server:
        for case, make_steps, enabled, expected_conclusion in cases:
            actual = run_case(listener, server, args.timeout, case, make_steps(), enabled=enabled)
            if actual["conclusion"] != expected_conclusion:
                raise AssertionError(f"candidate {case} concluded {actual['conclusion']!r}, "
                                     f"expected {expected_conclusion!r}")
            if case == "invalid-command-fails":
                step_conclusions = {item["name"]: item["conclusion"] for item in actual["steps"]}
                if (step_conclusions.get("Declare missing artifact file") != "failed"
                        or step_conclusions.get("This step must be skipped") != "skipped"):
                    raise AssertionError(f"candidate did not fail the invalid declaration step: "
                                         f"{step_conclusions}")
            observed[case] = actual

    print(json.dumps({"check": "github-artifact-subject-files", "passed": True, "cases": observed},
                     sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
