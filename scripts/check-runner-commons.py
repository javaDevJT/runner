#!/usr/bin/env python3
"""Run actions-commons as a remote composite against loopback Launch and archive services."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from runner_fixture import (
    PinnedAction, Server, checked_listeners, download_actions, expression, link_or_copy, mapping, run_fixture_job,
)


COMMONS = PinnedAction(
    "javaDevJT/actions-commons", "fa71b1ea17b5da6344f7ef6d33a32a3f0c83d591",
    "9856a00f6f79870084c203eda0e571b10bd8e392c84990761918e2f6be69b7b2",
)


def job_steps():
    def step(index, name, reference, **inputs):
        return {
            "type": 4, "id": f"00000000-0000-0000-0000-{index:012d}", "name": name,
            "contextName": name, "displayName": name, "condition": "success()",
            "reference": reference, "inputs": mapping(**inputs),
        }

    first = step(1, "seed", {"type": 3}, shell="bash", script=r"""set -eu
cat > "$RUNNER_TEMP/raw.json" <<'REPORT'
[{"RuleID":"fixture","File":"example.txt","StartLine":5,"Secret":"synthetic-private-field"}]
REPORT
""")
    prepare = step(2, "sanitize", COMMONS.reference("actions/prepare-report"),
                   raw_report_path=expression("format('{0}/raw.json', runner.temp)"),
                   summary_path=expression("format('{0}/summary.json', runner.temp)"),
                   sarif_path=expression("format('{0}/report.sarif', runner.temp)"),
                   source_sha=COMMONS.commit, scanner_outcome="success")
    verify = step(3, "verify", {"type": 3}, shell="bash", script=r"""set -eu
test "$SUMMARY" = "$RUNNER_TEMP/summary.json"
test "$SARIF" = "$RUNNER_TEMP/report.sarif"
cp "$SUMMARY" summary.json
cp "$SARIF" report.sarif
""")
    verify["environment"] = mapping(SUMMARY=expression("steps.sanitize.outputs.summary_path"),
                                    SARIF=expression("steps.sanitize.outputs.sarif_path"))
    return [first, prepare, verify]


def run_listener(listener, archives, timeout):
    with tempfile.TemporaryDirectory(prefix="runner-commons-") as temporary, Server() as server:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        server.reset(job_steps(), archives=archives,
                     jobOutputs=mapping(status=expression("steps.sanitize.outputs.scan_status"),
                                        count=expression("steps.sanitize.outputs.finding_count")))
        output = run_fixture_job(root, server, timeout, f"{listener}/commons", github_url="https://github.com/acme/demo")
        result = server.complete
        if result["conclusion"] != "succeeded":
            raise RuntimeError(f"{listener} commons job failed: {result.get('stepResults')}, calls {server.calls}, {output}")
        outputs = {name: item["value"] for name, item in result["outputs"].items()}
        if outputs != {"status": "findings", "count": "1"}:
            raise AssertionError(f"{listener} returned unexpected composite outputs {outputs}")
        workspace = root / "_work/demo/demo"
        summary = json.loads((workspace / "summary.json").read_text())
        sarif = json.loads((workspace / "report.sarif").read_text())
        if "synthetic-private-field" in json.dumps([summary, sarif]):
            raise AssertionError("unsanitized test field in shared action output")
        expected = [{"rule_id": "fixture", "file": "example.txt", "start_line": 5}]
        if (summary["findings"] != expected or summary["source_sha"] != COMMONS.commit
                or sarif["runs"][0]["results"][0]["ruleId"] != "fixture"):
            raise AssertionError("unexpected summary or SARIF evidence")
        return outputs, summary, sarif


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=90)
    args = parser.parse_args()
    listeners = checked_listeners(parser, args)
    with tempfile.TemporaryDirectory(prefix="runner-commons-source-") as temporary:
        archives = download_actions(temporary, COMMONS)
        original, candidate = (run_listener(listener, archives, args.timeout) for listener in listeners)
    if original != candidate:
        raise AssertionError("actions-commons output differs between listeners")
    print(json.dumps({"case": "remote-actions-commons-prepare-report", "matched": True, "commit": COMMONS.commit,
                      "outputs": original[0]}))


if __name__ == "__main__":
    main()
