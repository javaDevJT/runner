#!/usr/bin/env python3
"""Differentially check masked, in-progress step console feed over loopback WebSocket."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import select
import shutil
import struct
import tempfile
import threading
import time
from urllib.parse import urlsplit

from runner_fixture import (
    FIXTURE_TOKEN,
    ResultsFixture,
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
WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME_BYTES = 4 * 1024 * 1024
RELEASE_NAME = ".release-live-console-step"
STARTED_NAME = ".live-console-step-started"


def field(data, wanted):
    for key, value in data.items():
        if key.casefold() == wanted.casefold():
            return value
    return None


class LiveConsoleFixture(ResultsFixture):
    protocol_version = "HTTP/1.1"

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True

    def do_GET(self):
        if urlsplit(self.path).path != "/console-feed":
            self.safe_route()
            return
        self.close_connection = True
        try:
            self.accept_console_feed()
        except Exception as error:
            self.server.errors.append(error)
            try:
                self.connection.shutdown(2)
            except OSError:
                pass

    def accept_console_feed(self):
        server = self.server
        server.calls.append(("GET", urlsplit(self.path).path))
        key = self.headers.get("Sec-WebSocket-Key")
        if (self.headers.get("Upgrade", "").casefold() != "websocket"
                or "upgrade" not in self.headers.get("Connection", "").casefold()
                or self.headers.get("Authorization") != f"Bearer {server.access_token()}"
                or not key):
            raise AssertionError("invalid WebSocket upgrade or bearer credential")

        if server.reject_feed:
            self.reply(503)
            return
        accept = base64.b64encode(hashlib.sha1((key + WEBSOCKET_GUID).encode("ascii")).digest()).decode("ascii")
        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        self.wfile.flush()
        server.feed_connected.set()
        self.read_feed_messages()

    def read_feed_messages(self):
        server = self.server
        buffer = bytearray()
        message = None
        deadline = time.monotonic() + server.feed_timeout
        while time.monotonic() < deadline and not server.job_completed.is_set():
            readable, _, _ = select.select([self.connection], [], [], 0.2)
            if not readable:
                continue
            incoming = self.connection.recv(65536)
            if not incoming:
                return
            buffer.extend(incoming)

            while True:
                frame = self.next_frame(buffer)
                if frame is None:
                    break
                fin, opcode, payload = frame
                if opcode == 8:
                    self.connection.sendall(bytes([0x88, len(payload)]) + payload)
                    return
                if opcode == 9:
                    self.connection.sendall(bytes([0x8A, len(payload)]) + payload)
                    continue
                if opcode == 10:
                    continue
                if opcode == 1:
                    if message is not None:
                        raise AssertionError("new text frame arrived before the prior message ended")
                    message = bytearray()
                elif opcode != 0 or message is None:
                    raise AssertionError(f"unexpected WebSocket opcode {opcode}")
                message.extend(payload)
                if len(message) > MAX_FRAME_BYTES:
                    raise AssertionError("WebSocket feed message exceeded fixture limit")
                if fin:
                    self.record_message(bytes(message))
                    message = None

    @staticmethod
    def next_frame(buffer):
        if len(buffer) < 2:
            return None
        first, second = buffer[0], buffer[1]
        fin = bool(first & 0x80)
        opcode = first & 0x0F
        masked = bool(second & 0x80)
        length = second & 0x7F
        offset = 2
        if length == 126:
            if len(buffer) < offset + 2:
                return None
            length = struct.unpack(">H", buffer[offset:offset + 2])[0]
            offset += 2
        elif length == 127:
            if len(buffer) < offset + 8:
                return None
            length = struct.unpack(">Q", buffer[offset:offset + 8])[0]
            offset += 8
        if length > MAX_FRAME_BYTES:
            raise AssertionError("WebSocket frame exceeded fixture limit")
        if not masked:
            raise AssertionError("client WebSocket frame was not masked")
        if len(buffer) < offset + 4 + length:
            return None
        mask = bytes(buffer[offset:offset + 4])
        offset += 4
        payload = bytes(value ^ mask[index & 3] for index, value in enumerate(buffer[offset:offset + length]))
        del buffer[:offset + length]
        return fin, opcode, payload

    def record_message(self, payload):
        server = self.server
        data = json.loads(payload.decode("utf-8"))
        if not isinstance(data, dict):
            raise AssertionError("WebSocket feed message was not a JSON object")
        count = field(data, "count")
        lines = field(data, "value")
        step_id = field(data, "stepId")
        start_line = field(data, "startLine")
        if not isinstance(count, int) or isinstance(count, bool):
            raise AssertionError("feed count was not an integer")
        if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
            raise AssertionError("feed value was not an array of strings")
        if count != len(lines):
            raise AssertionError("feed count did not match value length")
        if start_line is not None and (not isinstance(start_line, int) or isinstance(start_line, bool)):
            raise AssertionError("feed startLine was not an integer")

        server.feed_messages.append(data)
        joined = "\n".join(lines)
        if EXPECTED_MARKER in joined or f"{MARKER_PREFIX} {MASKED_VALUE}" in joined:
            if not start_line or start_line < 1:
                raise AssertionError("the marker must have a positive starting line number")
            server.marker_message = data
            server.marker_step_id_matches = step_id == STEP_ID
            server.marker_before_release = not server.release_path.exists()
            server.marker_arrived.set()


def configure_job(server, workspace):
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
    feed_url = f"ws://127.0.0.1:{server.server_port}/console-feed"
    server.reset(
        steps,
        variables={"system.github.results_endpoint": {"value": f"{server.origin}/"}},
        resources={"endpoints": [{
            "name": "SystemVssConnection",
            "url": f"{server.origin}/run/",
            "authorization": {"scheme": "OAuth", "parameters": {"AccessToken": FIXTURE_TOKEN}},
            "data": {"ResultsServiceUrl": f"{server.origin}/", "FeedStreamUrl": feed_url},
        }]},
    )
    server.release_path = workspace / RELEASE_NAME
    server.started_path = workspace / STARTED_NAME
    server.feed_timeout = 90
    server.feed_connected = threading.Event()
    server.marker_arrived = threading.Event()
    server.marker_message = None
    server.marker_step_id_matches = False
    server.marker_before_release = False
    server.feed_messages = []


def run_listener(listener, server, timeout, live_wait, *, reject=False):
    source = listener.resolve().parent.parent
    with tempfile.TemporaryDirectory(prefix="runner-live-log-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(source, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        server.reject_feed = reject
        configure_job(server, workspace)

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

    with Server(LiveConsoleFixture) as server:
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
