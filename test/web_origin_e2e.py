"""End-to-end check that the device's web server refuses requests that come from another web site, on the real
firmware in the desktop simulator (src/network/RequestOriginPolicy.h).

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/web_origin_e2e.py

A page open in the owner's browser can post to the device, open a WebSocket to it, or (DNS rebinding) reach it
under the page's own name. The browser fills in Host, Origin and Sec-Fetch-Site itself and a page cannot change
them, so the test sends the same headers such a page would. The device's own page and plain tools (curl, WebDAV
clients) send none of the foreign values and must keep working.
"""

import base64
import http.client
import os
import socket
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web_settings_e2e  # noqa: E402
from sim_required import skip_unless_built  # noqa: E402

PORT = web_settings_e2e.PORT
WS_PORT = PORT + 1
OWN_ORIGIN = f"http://127.0.0.1:{PORT}"
SETTINGS_BODY = b'{"key":"unknownSetting","value":1}'


def http_request(method, path, headers=None, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", PORT, timeout=5)
    try:
        # putrequest adds its own Host unless asked not to, so a foreign Host can be sent.
        send = dict(headers or {})
        connection.putrequest(method, path, skip_host="Host" in send)
        for name, value in send.items():
            connection.putheader(name, value)
        if body is not None:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        response = connection.getresponse()
        response.read()
        return response.status
    finally:
        connection.close()


def websocket_status(extra_headers):
    """The status line of the answer to a WebSocket upgrade with the given extra headers."""
    sock = socket.create_connection(("127.0.0.1", WS_PORT), timeout=5)
    try:
        key = base64.b64encode(os.urandom(16)).decode()
        lines = [
            "GET / HTTP/1.1",
            f"Host: 127.0.0.1:{WS_PORT}",
            "Upgrade: websocket",
            "Connection: Upgrade",
            f"Sec-WebSocket-Key: {key}",
            "Sec-WebSocket-Version: 13",
            *extra_headers,
            "",
            "",
        ]
        sock.sendall("\r\n".join(lines).encode())
        try:
            answer = sock.recv(1024)
        except (ConnectionError, socket.timeout):
            return "closed"
        return answer.split(b"\r\n", 1)[0].decode(errors="replace") if answer else "closed"
    finally:
        sock.close()


@skip_unless_built(web_settings_e2e.binary_path(), "build env:simulator_paperdiy_idle first")
class WebOriginE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = web_settings_e2e.Device()
        if not cls.device.wait_until_serving():
            cls.device.close()
            raise AssertionError("the simulator never served the web page:\n" + cls.device.log_text()[-2000:])

    @classmethod
    def tearDownClass(cls):
        cls.device.close()

    def test_the_devices_own_page_and_plain_tools_still_work(self):
        self.assertEqual(http_request("GET", "/api/status"), 200)
        self.assertNotEqual(http_request("POST", "/api/settings", {"Content-Type": "application/json"}, SETTINGS_BODY), 403)
        own = {"Origin": OWN_ORIGIN, "Sec-Fetch-Site": "same-origin", "Content-Type": "application/json"}
        self.assertNotEqual(http_request("POST", "/api/settings", own, SETTINGS_BODY), 403)

    def test_a_post_from_another_site_is_refused(self):
        headers = {"Origin": "http://evil.example", "Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"}
        self.assertEqual(http_request("POST", "/api/settings", headers, SETTINGS_BODY), 403)
        self.assertEqual(http_request("POST", "/api/wifi", headers, b"{}"), 403)

    def test_a_post_with_only_fetch_metadata_from_another_site_is_refused(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Content-Type": "text/plain"}
        self.assertEqual(http_request("POST", "/api/settings", headers, SETTINGS_BODY), 403)

    def test_a_request_under_a_foreign_name_is_refused_even_for_a_read(self):
        # DNS rebinding: the page's own name points at the device, so Host is that name.
        # In hotspot mode the captive-portal redirect answers a GET first (302 to the device's address, which
        # the page cannot read); in Join Network mode the check answers 403. Either way the page gets no data.
        self.assertIn(http_request("GET", "/api/status", {"Host": f"evil.example:{PORT}"}), (302, 403))
        self.assertEqual(http_request("POST", "/api/settings", {"Host": f"evil.example:{PORT}"}, SETTINGS_BODY), 403)

    def test_a_websocket_from_another_site_is_refused(self):
        status = websocket_status(["Origin: http://evil.example"])
        self.assertNotIn(" 101 ", status, status)

    def test_a_websocket_from_the_devices_own_page_is_accepted(self):
        self.assertIn(" 101 ", websocket_status([f"Origin: {OWN_ORIGIN}"]))
        self.assertIn(" 101 ", websocket_status([]))  # a tool with no Origin


if __name__ == "__main__":
    unittest.main()
