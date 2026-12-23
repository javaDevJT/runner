#!/usr/bin/env python3
"""Check worker-supplied regex mask hints over loopback Results APIs."""

import argparse
import base64
import json
from pathlib import Path
import re

from runner_console import LiveConsoleFixture, field, reset_console, run_console_job
from runner_fixture import Server, checked_candidate, expression, mapping


STEP_ID = "00000000-0000-0000-0000-000000000301"
HINT_PATTERN = r"(?i)fixture-hint-\d{4}"
HINT_VALUES = ("fixture-hint-1837", "Fixture-HINT-٩٤٢٦")
NEAR_MISS = "fixture-hint-183x"
DEBUG_MARKER = "DEBUG-OPTIONS true false"
STEP_MARKER = "MASK-HINT-STEP:"
ANNOTATION_MARKER = "MASK-HINT-ANNOTATION:"
SUMMARY_MARKER = "MASK-HINT-SUMMARY:"
RELEASE_NAME = ".release-mask-hints-step"
STARTED_NAME = ".mask-hints-step-started"
HINT_RE = re.compile(HINT_PATTERN)
MULTILINE = "\u2003\t\r\n  fixture-first-11\r\nfixture-second-23 \n\u205f"
RAW = base64.b64encode(MULTILINE.encode()).decode()
TRIMMED = base64.b64encode(MULTILINE.strip().encode()).decode()
WHOLE = "MULTILINE-VALUE *** *** END"


def expected_line(marker):
    return f"{marker} *** *** {NEAR_MISS} ***boundary-text***"


class MaskHintFixture(LiveConsoleFixture):
    def record_message(self, payload):
        data = super().record_message(payload)
        joined = "\n".join(field(data, "value") or [])
        if expected_line(STEP_MARKER) in joined and not self.server.marker_arrived.is_set():
            self.server.live_step_id_matches = field(data, "stepId") == STEP_ID
            self.server.live_marker_before_release = not self.server.release_path.exists()
            self.server.marker_arrived.set()
        return data


def configure_job(server, workspace, reject):
    first, second = HINT_VALUES
    script = (
        f"touch \"$GITHUB_WORKSPACE/{STARTED_NAME}\"\n"
        # Split the strings to distinguish actual output from the debug script echo.
        "printf 'DEBUG-OPTIONS %s %s\\n' true false\n"
        # Worker.InitializeSecretMasker registers the trimmed *whole* value
        # before registering the individual lines. Keep the raw form as well.
        f"printf 'MULTILINE-%s %s %s END\\n' VALUE '{RAW}' '{TRIMMED}'\n"
        f"printf 'MULTILINE-%s %s %s END\\n' VALUE '{RAW}' '{TRIMMED}' >> \"$GITHUB_STEP_SUMMARY\"\n"
        f"printf '%s\\n' 'normalized={TRIMMED}' >> \"$GITHUB_OUTPUT\"\n"
        f"printf 'MASK-HINT-%s: %s\\n' STEP '{first} {second} {NEAR_MISS} boundary-text'\n"
        f"printf '%s\\n' '::warning title=mask-hint-regression::{ANNOTATION_MARKER} {first} {second} {NEAR_MISS} boundary-text'\n"
        f"printf '%s\\n' '## Mask hints' '' '{SUMMARY_MARKER} {first} {second} {NEAR_MISS} boundary-text' "
        '>> "$GITHUB_STEP_SUMMARY"\n'
        f"printf '%s\\n' 'sensitive={second}' 'public={NEAR_MISS}' >> \"$GITHUB_OUTPUT\"\n"
        f"while [ ! -f \"$GITHUB_WORKSPACE/{RELEASE_NAME}\" ]; do sleep 0.05; done\n"
    )
    steps = [{
        "type": 4,
        "id": STEP_ID,
        "contextName": "mask_hints",
        "displayName": "Check worker regex mask hints",
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(script=script, shell="bash"),
    }]
    reset_console(server, steps, reject=reject)
    server.job_options["variables"].update({
        "ACTIONS_STEP_DEBUG": {"value": "true", "isSecret": True},
        "actions_runner_debug": {"value": "false", "isSecret": True},
        "secret.multiline": {"value": MULTILINE, "isSecret": True},
    })
    # The upstream AgentJobRequestMessage property is DataMember(Name = "Mask")
    # (src/Sdk/DTPipelines/Pipelines/AgentJobRequestMessage.cs:495-496).
    # RegexSecret reports empty hits too. A point that touches a positive
    # match joins it. Isolated points preserve the character at that offset.
    server.job_options["mask"] = [{"type": 2, "value": pattern} for pattern in (
        HINT_PATTERN, r"(?=fixture-hint-1837)", r"(?<=fixture-hint-1837)",
        r"(?<= )(?=boundary-text)", r"(?<=boundary-text)$",
    )]
    server.job_options["mask"].extend([
        {"Type": "rEgEx", "Value": r"(?i:fixture)\-hint\-\d{4}"},
        {"Type": "2", "Value": None}, {"type": 2}, {"Type": "Variable"},
        {"Value": "["}, {"type": 0, "value": "["}, {"Type": 3},
    ])
    server.job_options["jobOutputs"] = mapping(
        normalized=expression("steps.mask_hints.outputs.normalized"),
        sensitive=expression("steps.mask_hints.outputs.sensitive"),
        public=expression("steps.mask_hints.outputs.public"),
    )
    server.release_path = workspace / RELEASE_NAME
    server.started_path = workspace / STARTED_NAME
    server.live_step_id_matches = False
    server.live_marker_before_release = False


def inspect_surface(text, marker):
    wanted = expected_line(marker)
    return {
        "marker_seen": marker in text,
        "both_hints_redacted": wanted in text,
        "near_miss_preserved": NEAR_MISS in text,
        "raw_regex_match_absent": HINT_RE.search(text) is None,
    }


def run_listener(listener, server, timeout):
    output = run_console_job(listener, server, configure_job, timeout)
    if server.signed_uploads or server.log_metadata.count(None) != 1:
        raise AssertionError("expected finalized step and job logs")
    if server.log_metadata.count(STEP_ID) != 1 or STEP_ID not in server.summary_blobs:
        raise AssertionError("expected one step log and one uploaded summary")

    step_log = server.log_blobs[STEP_ID].decode("utf-8", "replace")
    job_log = server.log_blobs[None].decode("utf-8", "replace")
    summary = server.summary_blobs[STEP_ID].decode("utf-8", "replace")
    feed = json.dumps(server.feed_messages, ensure_ascii=False)
    outputs = {k: v["value"] for k, v in (server.complete.get("outputs") or {}).items()}
    step_results = server.complete.get("stepResults", [])
    annotations = []
    for result in step_results:
        annotations.extend(result.get("annotations") or [])
    annotations.extend(server.complete.get("annotations") or [])
    annotation_text = json.dumps(annotations, ensure_ascii=False)

    checks = {
        "multiline": {
            "whole_forms_redacted": all(WHOLE in text for text in (step_log, job_log, summary, feed)),
            "no_encoded_secret": all(RAW not in text and TRIMMED not in text
                                     for text in (step_log, job_log, summary, feed, annotation_text, output)),
        },
        "step_archive": inspect_surface(step_log, STEP_MARKER),
        "debug_flags": {"booleans_visible": DEBUG_MARKER in step_log and DEBUG_MARKER in job_log},
        "job_archive": inspect_surface(job_log, STEP_MARKER),
        "live_feed": inspect_surface(feed, STEP_MARKER),
        "summary": inspect_surface(summary, SUMMARY_MARKER),
        "annotation": inspect_surface(annotation_text, ANNOTATION_MARKER),
        "outputs": {"only_public_returned": outputs == {"public": NEAR_MISS}},
        "listener": {"synthetic_values_absent": HINT_RE.search(output) is None},
    }
    checks["live_feed"].update({
        "connected": server.feed_connected.is_set(),
        "step_id_matches": server.live_step_id_matches,
        "arrived_before_release": server.live_marker_before_release,
    })
    return {
        "listener": listener.name,
        "conclusion": server.complete.get("conclusion"),
        "checks": checks,
        "annotation_count": len(annotations),
        "summary_bytes": len(server.summary_blobs[STEP_ID]),
        "feed_message_count": len(server.feed_messages),
        "runner_output_bytes": len(output.encode("utf-8")),
    }


def surface_ok(check):
    return all(check.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    listener = checked_candidate(parser, args)

    with Server(MaskHintFixture) as server:
        result = run_listener(listener, server, args.timeout)
    passed = result["conclusion"] == "succeeded" and all(surface_ok(check) for check in result["checks"].values())
    if not passed:
        raise AssertionError("worker regex mask hint was missing or leaked on a checked surface")
    print(json.dumps({
        "case": "github-worker-mask-hints-loopback",
        "mask_hint_field": "mask (AgentJobRequestMessage.Mask)",
        "mask_hint_type": 2,
        "passed": passed,
        "candidate": result,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
