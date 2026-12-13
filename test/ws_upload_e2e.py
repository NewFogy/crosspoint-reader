"""End-to-end check that a slow WebSocket upload keeps the Wi-Fi session alive, on the real firmware in the
desktop simulator (the build with a 4 second idle limit).

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/ws_upload_e2e.py

A transfer is "busy": the idle limit must not end the session under it (src/network/SyncSession.h). Every frame
the client sends already counts as activity, so the test leaves gaps of 4.5 seconds between pieces, longer than the
4 second idle limit: only the busy flag can keep the session alive through a gap. It then checks the upload was
saved and that the session ended only afterwards. The WebSocket client is written out here (RFC 6455:
handshake, masked frames) so the test needs no extra package.
"""

import base64
import os
import queue
import re
import socket
import struct
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web_settings_e2e  # noqa: E402
from sim_required import skip_unless_built  # noqa: E402

# Longer than the 4 second idle limit of this build, shorter than the simulator's own 5 second socket timeout.
GAP_S = 4.5
WS_PORT = web_settings_e2e.PORT + 1  # the simulator serves the WebSocket one port above the web server


class MiniWebSocket:
    def __init__(self, port, timeout=15):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        request = (
            f"GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(request.encode())
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = self.sock.recv(1024)
            if not chunk:
                raise ConnectionError("no WebSocket handshake answer")
            response += chunk
        if b" 101 " not in response.split(b"\r\n", 1)[0]:
            raise ConnectionError(response[:100])
        self.buffer = response.split(b"\r\n\r\n", 1)[1]
        self.messages = queue.Queue()
        threading.Thread(target=self._read_forever, daemon=True).start()

    def _send(self, opcode, payload):
        mask = os.urandom(4)
        header = bytes([0x80 | opcode])
        size = len(payload)
        if size < 126:
            header += bytes([0x80 | size])
        elif size < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", size)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", size)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(header + mask + masked)

    def send_text(self, text):
        self._send(0x1, text.encode())

    def send_binary(self, data):
        self._send(0x2, data)

    def _need(self, count):
        while len(self.buffer) < count:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("closed")
            self.buffer += chunk
        taken, self.buffer = self.buffer[:count], self.buffer[count:]
        return taken

    def _read_forever(self):
        """Reads every frame in the background: answers pings (the server drops a client that does not) and
        queues the text messages."""
        while True:
            try:
                first, second = self._need(2)
                opcode, size = first & 0x0F, second & 0x7F
                if size == 126:
                    size = struct.unpack(">H", self._need(2))[0]
                elif size == 127:
                    size = struct.unpack(">Q", self._need(8))[0]
                payload = self._need(size)
            except (ConnectionError, OSError):
                self.messages.put(None)
                return
            if opcode == 0x9:
                self._send(0xA, payload)
            elif opcode == 0x8:
                self.messages.put(None)
                return
            elif opcode == 0x1:
                self.messages.put(payload.decode(errors="replace"))

    def receive_text(self, timeout=20):
        """The next text message; None if the server closed."""
        try:
            return self.messages.get(timeout=timeout)
        except queue.Empty:
            return None

    def close(self):
        self.sock.close()


@skip_unless_built(web_settings_e2e.binary_path(), "build env:simulator_paperdiy_idle first")
class SlowUploadKeepsTheSession(unittest.TestCase):
    def test_a_slow_upload_outlasts_the_idle_limit(self):
        device = web_settings_e2e.Device()
        try:
            self.assertTrue(device.wait_until_serving())
            device.stop.set()  # no keepalive pings: only the transfer itself may keep the session
            time.sleep(1.2)
            body = b"slow upload line\n" * 400
            ws = MiniWebSocket(WS_PORT)
            ws.send_text(f"START:slow.txt:{len(body)}:/")
            self.assertEqual(ws.receive_text(), "READY")
            started = time.monotonic()
            piece = len(body) // 3
            for i in range(3):
                ws.send_binary(body[i * piece : (i + 1) * piece] if i < 2 else body[i * piece :])
                time.sleep(GAP_S)
            answer = ws.receive_text()
            while answer is not None and answer != "DONE" and not answer.startswith("ERROR"):
                answer = ws.receive_text()  # progress messages come first
            ws.close()
            took = time.monotonic() - started
            self.assertEqual(answer, "DONE", device.log_text()[-1500:])
            self.assertGreater(took, 12, "the upload must outlast the idle limit by a lot to prove anything")
            log = device.log_text()
            ended = re.search(r"^\[(\d+)\] .*ending the sync session", log, re.MULTILINE)
            done = re.search(r"^\[(\d+)\] .*(?:Upload complete|\[WS\] Upload complete)", log, re.MULTILINE)
            self.assertTrue(done, log[-1500:])
            if ended:
                self.assertGreater(int(ended.group(1)), int(done.group(1)), "the session ended under the upload")
            saved = list(device.root.rglob("slow.txt"))
            self.assertTrue(saved and saved[0].read_bytes() == body, "the file was not saved intact")
        finally:
            device.close()


if __name__ == "__main__":
    unittest.main()
