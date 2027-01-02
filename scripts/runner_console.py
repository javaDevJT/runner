"""Authenticated GitHub Results console fixture for compatibility tests and timing runs."""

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

from runner_fixture import FIXTURE_TOKEN, ResultsFixture, link_or_copy, run_fixture_job


WEBSOCKET_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME_BYTES = 4 * 1024 * 1024


def field(data, wanted):
    for key, value in data.items():
        if key.casefold() == wanted.casefold():
            return value
    return None


class LiveConsoleFixture(ResultsFixture):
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
        # RFC 6455 §4.2.2 specifies this digest for the upgrade response.
        # The bearer check above authenticates the fixture client.
        challenge = (key + WEBSOCKET_GUID).encode("ascii")
        # nosemgrep: python.lang.security.insecure-hash-algorithms.insecure-hash-algorithm-sha1
        digest = hashlib.sha1(challenge, usedforsecurity=False).digest()
        accept = base64.b64encode(digest).decode("ascii")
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
        last_message_ns = None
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
                    if last_message_ns is not None:
                        server.console_tail_ms = round((time.monotonic_ns() - last_message_ns) / 1e6, 3)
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
                    last_message_ns = time.monotonic_ns()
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
        return data


def reset_console(server, steps, *, reject=False):
    server.reject_feed = reject
    server.console_tail_ms = None
    server.feed_timeout = 90
    server.feed_connected = threading.Event()
    server.feed_messages = []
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


def run_console_job(listener, server, configure, timeout, *, live_wait=10, reject=False):
    """Hold a running command until its marker reaches the WebSocket."""
    with tempfile.TemporaryDirectory(prefix="runner-live-log-") as temporary:
        root = Path(temporary) / "runner"
        shutil.copytree(listener.resolve().parent.parent, root, copy_function=link_or_copy)
        workspace = root / "_work/demo/demo"
        workspace.mkdir(parents=True, exist_ok=True)
        configure(server, workspace, reject)
        server.marker_arrived = threading.Event()

        def release_step():
            deadline = time.monotonic() + min(timeout, 30)
            while not server.started_path.exists() and time.monotonic() < deadline:
                if server.job_completed.wait(0.05) or server.marker_arrived.is_set():
                    break
            if server.started_path.exists() and not reject:
                server.marker_arrived.wait(live_wait)
            server.release_path.touch()

        releaser = threading.Thread(target=release_step, daemon=True)
        releaser.start()
        try:
            output = run_fixture_job(root, server, timeout, f"{listener}/live-console",
                                     github_url="https://github.com/acme/demo")
        finally:
            server.marker_arrived.set()
            releaser.join(timeout=1)
        if server.complete.get("conclusion") != "succeeded":
            raise RuntimeError(f"{listener}: live-console job concluded {server.complete.get('conclusion')}")
        return output
