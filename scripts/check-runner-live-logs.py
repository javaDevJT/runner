#!/usr/bin/env python3
"""Check masked, in-progress step console feed over loopback WebSocket."""

import argparse
from functools import partial
import json
from pathlib import Path
import shutil
import tempfile
import threading

from runner_console import LiveConsoleFixture, field, reset_console, run_console_job
from runner_fixture import Server, checked_candidate, link_or_copy, mapping, run_fixture_job


STEP_ID = "00000000-0000-0000-0000-000000000201"
MASKED_VALUE = "live-feed-mask-fixture-73bd91"
MARKER_PREFIX = "LIVE-CONSOLE-MARKER:"
EXPECTED_MARKER = f"{MARKER_PREFIX} ***"
RELEASE_NAME = ".release-live-console-step"
STARTED_NAME = ".live-console-step-started"
PAIR = "\U0001f9ea"
WIDTH_CASES = (
    ("a" * 1022 + PAIR, "a" * 1022 + PAIR),
    ("b" * 1022 + PAIR + "tail", "b" * 1022 + PAIR + "..."),
    ("c" * 1023 + PAIR + "tail", "c" * 1023 + "\ufffd..."),
    (PAIR * 513, PAIR * 512 + "..."),
)
TAIL = [f"tail-{n:03d}-" + "0" * 500 for n in range(1, 161)]


class MarkerFixture(LiveConsoleFixture):
    def record_message(self, payload):
        data = super().record_message(payload)
        server = self.server
        lines = field(data, "value")
        step_id = field(data, "stepId")
        start_line = field(data, "startLine")
        joined = "\n".join(lines)
        if EXPECTED_MARKER in joined or f"{MARKER_PREFIX} {MASKED_VALUE}" in joined:
            if not start_line or start_line < 1:
                raise AssertionError("the marker must have a positive starting line number")
            server.marker_message = data
            server.marker_step_id_matches = step_id == STEP_ID
            server.marker_before_release = not server.release_path.exists()
            server.marker_arrived.set()


def configure_job(server, workspace, reject, *, debug):
    left, right = MASKED_VALUE[:-6], MASKED_VALUE[-6:]
    width_inputs = " ".join(f"'{raw}'" for raw, _ in WIDTH_CASES)
    script = (
        f"marker='{left}''{right}'\n"
        # Neither part of a split mask or output value should be broadcast.
        "printf '::add-mask::%s' \"${marker:0:12}\"\nsleep 0.25\n"
        "printf '%s\\n' \"${marker:12}\"\n"
        f"touch \"$GITHUB_WORKSPACE/{STARTED_NAME}\"\n"
        # Each stderr fragment must see the mask registered on stdout.
        f"printf '%s %s' '{MARKER_PREFIX}' \"${{marker:0:12}}\" >&2\nsleep 0.25\n"
        "printf '%s\\n' \"${marker:12}\" >&2\n"
        f"while [ ! -f \"$GITHUB_WORKSPACE/{RELEASE_NAME}\" ]; do sleep 0.05; done\n"
        # Echo changes persist between journal reads. Use both handlers and
        # both spellings of notice while enhanced annotations are disabled.
        "printf '%s\\n' '::echo::on'\nsleep 0.25\n"
        "printf '%s\\n' '::DEBUG::private-debug-check%0D%0Adbg-two%0A%0Adbg-four%0A' "
        "'##[warning]annotation-check' '::notice::plain-notice' '::NOTICE::handled-notice' "
        "'::add-mask::secret-echo-check' '::group::echo-test' '::endgroup::' '::echo::off' "
        "'::stop-commands::demo-paused-935' '::debug::literal-while-paused' '::demo-paused-935::'\n"
        # A final burst exceeds one local read but fits in the live queue.
        f"printf '%s\\n' {width_inputs}\n"
        "for i in {1..160}; do printf 'tail-%03d-%0500d\\n' \"$i\" 0; done\n"
    )
    steps = [{
        "type": 4,
        "id": STEP_ID,
        "contextName": "live_console_step",
        "displayName": "Wait for live console feed",
        "condition": "success()",
        "reference": {"type": 3},
        "inputs": mapping(script=script, shell="bash"),
    }]
    reset_console(server, steps, reject=reject)
    if debug:
        server.job_options["variables"]["ACTIONS_STEP_DEBUG"] = {"value": "true"}
    server.release_path = workspace / RELEASE_NAME
    server.started_path = workspace / STARTED_NAME
    server.marker_message = None
    server.marker_step_id_matches = False
    server.marker_before_release = False


def check_commands(text, debug):
    if "::DEBUG::" in text or "secret-echo-check" in text or "demo-paused-935" in text:
        raise AssertionError("a raw debug command or an unmasked command value reached a log")
    if ("private-debug-check" in text) != debug:
        raise AssertionError("echo must not change the step debug switch")
    if debug:
        # Both archive levels add timestamps. Check the decoded payloads
        # in order, including the empty middle and trailing records.
        records = [line.partition("##[debug]")[2] for line in text.splitlines() if "##[debug]" in line]
        expected = ["private-debug-check", "dbg-two", "", "dbg-four", ""]
        if records.count(expected[0]) != 1:
            raise AssertionError("expected exactly one multiline debug command")
        start = records.index(expected[0])
        if records[start:start + len(expected)] != expected:
            raise AssertionError("expected one prefixed record per decoded debug line")
    if ("::echo::on" in text) != debug or "::NOTICE::handled-notice" in text:
        raise AssertionError("a command echoed with the wrong prior state or spelling")
    for record in ("##[warning]annotation-check", "::notice::plain-notice", "##[notice]handled-notice",
                   "::group::echo-test", "##[group]echo-test", "::echo::off", "::stop-commands::***",
                   "::debug::literal-while-paused", "::***::"):
        if text.count(record) != 1:
            raise AssertionError(f"expected one command record for {record!r}")
    if text.count("::add-mask::***") != (2 if debug else 1):
        raise AssertionError("mask commands must echo only the masked marker")


def run_listener(listener, server, timeout, live_wait, *, debug=False, reject=False):
    configure = partial(configure_job, debug=debug)
    run_console_job(listener, server, configure, timeout, live_wait=live_wait, reject=reject)
    for key in (STEP_ID, None):
        blob = server.log_blobs.get(key, b"")
        if key not in server.log_metadata or EXPECTED_MARKER.encode() not in blob or MASKED_VALUE.encode() in blob:
            raise AssertionError("the archived log must contain the masked marker")
        check_commands(blob.decode(), debug=debug)
        if b"\x01" in blob or b"\x02" in blob:
            raise AssertionError("a private stream tag reached the uploaded log")
        if any(raw.encode() not in blob for raw, _ in WIDTH_CASES) or TAIL[-1].encode() not in blob:
            raise AssertionError("live delivery must leave the full UTF-8 archive intact")
    if reject:
        if ("GET", "/console-feed") not in server.calls or server.feed_connected.is_set():
            raise AssertionError("the fixture must reject a WebSocket handshake")
        return True

    feed = [line for message in server.feed_messages if field(message, "stepId") == STEP_ID
            for line in field(message, "value")]
    check_commands("\n".join(feed), debug=debug)
    if any(feed.count(expected) != 1 for _, expected in WIDTH_CASES):
        raise AssertionError("the live feed must apply the UTF-16 cutoff before JSON encoding")
    if [line for line in feed if line.startswith("tail-")] != TAIL:
        raise AssertionError("the live feed lost or duplicated a final journal read")
    if any(field(message, "count") > 100 for message in server.feed_messages):
        raise AssertionError("more than 100 live lines in a step batch")
    marker_lines = []
    raw_marker_seen = False
    wire_fields = None
    for message in server.feed_messages:
        lines = field(message, "value")
        joined = "\n".join(lines or [])
        if MASKED_VALUE in joined or f"{MARKER_PREFIX} {MASKED_VALUE[:12]}" in joined:
            raw_marker_seen = True
        if EXPECTED_MARKER in joined:
            marker_lines.extend(line for line in (lines or []) if EXPECTED_MARKER in line)
            wire_fields = {
                key: type(value).__name__ for key, value in sorted(message.items())
            }
    marker_masked = bool(marker_lines) and all(EXPECTED_MARKER in line for line in marker_lines) and not raw_marker_seen
    return {
        "listener": listener.name,
        "conclusion": server.complete.get("conclusion"),
        "websocket_connected": server.feed_connected.is_set(),
        "feed_message_count": len(server.feed_messages),
        "wire_fields": wire_fields,
        "step_id": field(server.marker_message or {}, "stepId"),
        "step_id_matches": server.marker_step_id_matches,
        "marker_lines": marker_lines,
        "marker_masked": marker_masked,
        "marker_before_release": server.marker_before_release,
    }


def check_late_handshake(listener, timeout):
    """Release the WebSocket only after the short step has finished."""
    archived = threading.Event()

    class LateHandshake(LiveConsoleFixture):
        def route(self):
            super().route()
            if STEP_ID in self.server.log_metadata:
                archived.set()

        def accept_console_feed(self):
            if not archived.wait(timeout=min(10, timeout)):
                raise AssertionError("step did not archive before console upgrade")
            super().accept_console_feed()

    script = (f"echo '::add-mask::{MASKED_VALUE}'\n"
              f"echo '{MARKER_PREFIX} {MASKED_VALUE}'\n"
              "echo 'last console line'\n")
    step = {"type": 4, "id": STEP_ID, "contextName": "short_step", "condition": "success()",
            "reference": {"type": 3}, "inputs": mapping(script=script, shell="bash")}
    with Server(LateHandshake) as server, tempfile.TemporaryDirectory(prefix="runner-late-feed-") as temp:
        root = Path(temp) / "runner"
        shutil.copytree(listener.parent.parent, root, copy_function=link_or_copy)
        reset_console(server, [step])
        run_fixture_job(root, server, timeout, "late console handshake", ephemeral=True)
        if server.complete.get("conclusion") != "succeeded":
            raise AssertionError("short console job failed")
        if server.console_tail_ms is None or server.calls.count(("GET", "/console-feed")) != 1:
            raise AssertionError("the late feed must receive a clean close on its first connection")
        if MASKED_VALUE in json.dumps(server.feed_messages):
            raise AssertionError("late console exposed the masked value")
        lines = [line for message in server.feed_messages if field(message, "stepId") == STEP_ID
                 for line in field(message, "value")]
        if lines != [EXPECTED_MARKER, "last console line"]:
            raise AssertionError("late console lost, duplicated or exposed a line")
        for key in (STEP_ID, None):
            log = server.log_blobs.get(key, b"")
            if (server.log_metadata.count(key) != 1 or MASKED_VALUE.encode() in log
                    or log.count(EXPECTED_MARKER.encode()) != 1 or log.count(b"last console line") != 1):
                raise AssertionError("late console changed an archived log")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--live-wait", type=float, default=10.0,
                        help="seconds to wait for the marker before releasing the step")
    args = parser.parse_args()
    if args.live_wait <= 0:
        parser.error("--live-wait must be positive")
    listener = checked_candidate(parser, args)

    check_late_handshake(listener, args.timeout)
    with Server(MarkerFixture) as server:
        result = run_listener(listener, server, args.timeout, args.live_wait)
        debug = run_listener(listener, server, args.timeout, args.live_wait, debug=True)
        fallback = run_listener(listener, server, args.timeout, args.live_wait, debug=True, reject=True)
    for live in (result, debug):
        if (live["conclusion"] != "succeeded" or not live["websocket_connected"]
                or not live["marker_before_release"] or not live["marker_masked"]
                or not live["step_id_matches"]):
            raise AssertionError("masked live console expectations failed")
    print(json.dumps({"case": "github-live-console-loopback", "passed": True,
                      "candidate": result, "debug": debug, "late_handshake": True}, sort_keys=True))
    print(json.dumps({"case": "github-live-console-rejected-handshake", "passed": True,
                      "rejected_handshake_kept_archive": fallback}, sort_keys=True))


if __name__ == "__main__":
    main()
