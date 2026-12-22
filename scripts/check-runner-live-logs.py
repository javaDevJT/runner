#!/usr/bin/env python3
"""Differentially check masked, in-progress step console feed over loopback WebSocket."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile
import threading
import time

from runner_console import LiveConsoleFixture, field, reset_console
from runner_fixture import (
    Server,
    checked_listeners,
    link_or_copy,
    mapping,
    run_fixture_job,
)


STEP_ID = "00000000-0000-0000-0000-000000000201"
MASKED_VALUE = "live-feed-mask-fixture-73bd91"
MARKER_PREFIX = "LIVE-CONSOLE-MARKER:"
EXPECTED_MARKER = f"{MARKER_PREFIX} ***"
RELEASE_NAME = ".release-live-console-step"
STARTED_NAME = ".live-console-step-started"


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


def configure_job(server, workspace, reject):
    workspace.mkdir(parents=True, exist_ok=True)
    left, right = MASKED_VALUE[:-6], MASKED_VALUE[-6:]
    script = (
        f"marker='{left}''{right}'\n"
        # Neither part of a split mask or output value should be broadcast.
        "printf '::add-mask::%s' \"${marker:0:12}\"\nsleep 0.25\n"
        "printf '%s\\n' \"${marker:12}\"\n"
        f"touch \"$GITHUB_WORKSPACE/{STARTED_NAME}\"\n"
        f"printf '%s %s' '{MARKER_PREFIX}' \"${{marker:0:12}}\"\nsleep 0.25\n"
        "printf '%s\\n' \"${marker:12}\"\n"
        f"while [ ! -f \"$GITHUB_WORKSPACE/{RELEASE_NAME}\" ]; do sleep 0.05; done\n"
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
    server.release_path = workspace / RELEASE_NAME
    server.started_path = workspace / STARTED_NAME
    server.marker_arrived = threading.Event()
    server.marker_message = None
    server.marker_step_id_matches = False
    server.marker_before_release = False


def run_listener(listener, server, timeout, live_wait, *, reject=False):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-live-log-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        configure_job(server, workspace, reject)

        def release_step():
            start_deadline = time.monotonic() + min(timeout, 30)
            while not server.started_path.exists() and time.monotonic() < start_deadline:
                if server.job_completed.wait(0.05):
                    break
            if server.started_path.exists() and not reject:
                server.marker_arrived.wait(live_wait)
            server.release_path.touch()

        releaser = threading.Thread(target=release_step, daemon=True)
        releaser.start()
        try:
            run_fixture_job(root, server, timeout, f"{listener}/live-console", github_url="https://github.com/acme/demo")
        finally:
            server.marker_arrived.set()
            server.release_path.touch(exist_ok=True)
            releaser.join(timeout=1)

        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: live-console job concluded {server.complete.get('conclusion')}")

        for key in (STEP_ID, None):
            blob = server.log_blobs.get(key, b"")
            if key not in server.log_metadata or EXPECTED_MARKER.encode() not in blob or MASKED_VALUE.encode() in blob:
                raise AssertionError("the archived log must contain the masked marker")
        if reject:
            if ("GET", "/console-feed") not in server.calls or server.feed_connected.is_set():
                raise AssertionError("the fixture must reject a WebSocket handshake")
            return True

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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--rattle", type=Path, required=True)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--live-wait", type=float, default=10.0,
                        help="seconds to wait for the marker before releasing the step")
    args = parser.parse_args()
    if args.live_wait <= 0:
        parser.error("--live-wait must be positive")
    listeners = checked_listeners(parser, args)

    with Server(MarkerFixture) as server:
        results = [run_listener(listener, server, args.timeout, args.live_wait) for listener in listeners]
        fallback = run_listener(listeners[1], server, args.timeout, args.live_wait, reject=True)
    baseline, rattle = results
    baseline_ok = (baseline["conclusion"] == "succeeded" and baseline["websocket_connected"]
                   and baseline["marker_before_release"] and baseline["marker_masked"]
                   and baseline["step_id_matches"])
    rattle_ok = (rattle["conclusion"] == "succeeded" and rattle["websocket_connected"]
                 and rattle["marker_before_release"] and rattle["marker_masked"]
                 and rattle["step_id_matches"])
    result = {"case": "github-live-console-loopback", "matched": baseline_ok and rattle_ok and fallback,
              "baseline": baseline, "rattle": rattle, "rejected_handshake_kept_archive": fallback}
    print(json.dumps(result, sort_keys=True))
    if not baseline_ok:
        raise SystemExit("official baseline did not publish the masked step marker before release")
    if not rattle_ok:
        raise SystemExit("Rattle did not match live masked step console delivery")


if __name__ == "__main__":
    main()
