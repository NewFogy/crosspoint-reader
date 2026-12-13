"""End-to-end check of the settings the device web page can change, on the real firmware in
the desktop simulator, over real HTTP.

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/web_settings_e2e.py

It starts File Transfer in Create Hotspot mode (as sync_session_e2e does), then talks to the
device the way a phone browser would. A keepalive thread asks for /api/status once a second so
the 4 second idle limit of that build never ends the session between requests. Skipped when the
binary has not been built.
"""

import gzip
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_required import skip_unless_built  # noqa: E402
DEFAULT_BINARY = ROOT / ".pio" / "build" / "simulator_paperdiy_idle" / "program"
PORT = 18095
SCRIPT = (
    "0:WAIT:Entering activity: Home;300:DOWN;700:DOWN;1100:ENTER;"
    "0:WAIT:Entering activity: NetworkModeSelection;800:DOWN;1200:DOWN;1600:ENTER;"
    "120000:QUIT"
)


def binary_path():
    return Path(os.environ.get("SIM_BINARY", str(DEFAULT_BINARY))).resolve()


class Device:
    """The firmware in the simulator, with File Transfer running."""

    def __init__(self, folder=None):
        """With a folder the device runs there and the caller keeps it (settings saved by this run stay
        for the next one); without one it uses a temporary folder that close() removes."""
        self.dir = None if folder else tempfile.TemporaryDirectory(prefix="web-settings-e2e-")
        self.root = Path(folder or self.dir.name)
        (self.root / "fs_" / "books").mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("CROSSPOINT_SIM_")}
        env.update(
            SDL_VIDEODRIVER="dummy",
            CROSSPOINT_SIM_HTTP_PORT=str(PORT),
            CROSSPOINT_SIM_INPUT_SCRIPT=SCRIPT,
            CROSSPOINT_SIM_SCREEN_TEXT="1",
        )
        self.log_path = self.root / "simulator.log"
        self.log = self.log_path.open("w+")
        self.process = subprocess.Popen([str(binary_path())], cwd=self.root, env=env, stdout=self.log, stderr=self.log)
        self.stop = threading.Event()
        self.keepalive = threading.Thread(target=self._keep_alive, daemon=True)

    def _keep_alive(self):
        while not self.stop.wait(1.0):
            try:
                self.get("/api/status")
            except (urllib.error.URLError, OSError, TimeoutError):
                pass

    def log_text(self):
        self.log.flush()
        return self.log_path.read_text(errors="replace")

    def wait_until_serving(self, timeout=60):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if self.get("/api/status")[0] == 200:
                    self.keepalive.start()
                    return True
            except (urllib.error.URLError, OSError, TimeoutError):
                pass
            if self.process.poll() is not None:
                return False
            time.sleep(0.2)
        return False

    def request(self, path, data=None, content_type="application/json"):
        body = None if data is None else (data if isinstance(data, bytes) else json.dumps(data).encode())
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=body, method="GET" if body is None else "POST")
        if body is not None:
            req.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                return response.status, self._text(response)
        except urllib.error.HTTPError as error:
            return error.code, self._text(error)

    @staticmethod
    def _text(response):
        raw = response.read()
        if response.headers.get("Content-Encoding") == "gzip":  # the pages are stored compressed
            raw = gzip.decompress(raw)
        return raw.decode(errors="replace")

    def get(self, path):
        return self.request(path)

    def close(self):
        self.stop.set()
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.log.close()
        if self.dir:
            self.dir.cleanup()


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class WebSettingsE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = Device()
        if not cls.device.wait_until_serving():
            output = cls.device.log_text()[-1500:]
            cls.device.close()
            raise AssertionError("the web server did not come up\n" + output)

    @classmethod
    def tearDownClass(cls):
        cls.device.close()

    def settings(self):
        status, body = self.device.get("/api/settings")
        self.assertEqual(status, 200, body[:300])
        return {item["key"]: item for item in json.loads(body)}

    def test_the_hotspot_is_protected_and_shows_its_password(self):
        # The page edits Wi-Fi and sync passwords over plain HTTP, so the hotspot must not be open
        # (src/network/HotspotCredentials.h). The password is made for the session and is on the screen.
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and "Password: " not in self.device.log_text():
            time.sleep(0.2)
        match = re.search(r"\[SIM\] SCREEN: .*?Password: ([a-z2-9]{10})\b", self.device.log_text())
        self.assertTrue(match, self.device.log_text()[-1500:])

    def test_the_pages_are_served(self):
        for path in ("/", "/settings"):
            with self.subTest(path=path):
                status, body = self.device.get(path)
                self.assertEqual(status, 200)
                self.assertIn("<html", body.lower())

    def test_the_paperdiy_settings_are_listed_and_the_sleep_picture_ones_are_not(self):
        settings = self.settings()
        self.assertEqual(settings["paperDiyPowerTop"]["name"], "Screen orientation")
        self.assertEqual(settings["paperDiyReverseKeys"]["name"], "Reverse side keys")
        for gone in ("sleepScreen", "sleepScreenCoverMode", "sleepScreenCoverFilter", "quickResumeSleepScreen"):
            self.assertNotIn(gone, settings)

    def test_a_setting_is_saved_and_read_back(self):
        status, body = self.device.request("/api/settings", {"paperDiyReverseKeys": 1})
        self.assertEqual((status, body), (200, "Applied 1 setting(s)"))
        self.assertEqual(self.settings()["paperDiyReverseKeys"]["value"], 1)
        saved = list((self.device.root).rglob("settings.json")) + list((self.device.root).rglob("settings.bin"))
        self.assertTrue(saved, "settings were not written to storage")
        status, _ = self.device.request("/api/settings", {"paperDiyReverseKeys": 0})
        self.assertEqual(status, 200)

    def test_the_screen_orientation_applies_at_once(self):
        # Turning the setting from the page must turn the panel, as the on-device row does.
        self.device.request("/api/settings", {"paperDiyPowerTop": 0})
        deadline = time.monotonic() + 5
        turns = []
        while time.monotonic() < deadline and not turns:
            turns = re.findall(r"\[SIM\] PANEL ROTATION (\d)", self.device.log_text())
            time.sleep(0.2)
        self.device.request("/api/settings", {"paperDiyPowerTop": 1})
        self.assertEqual(turns[:1], ["0"], self.device.log_text()[-1500:])

    def test_koreader_sync_can_be_set_and_its_password_is_never_sent_back(self):
        status, body = self.device.request(
            "/api/settings", {"koServerUrl": "https://sync.example", "koUsername": "reader", "koPassword": "kosync-secret-1"}
        )
        self.assertEqual((status, body), (200, "Applied 3 setting(s)"))
        status, body = self.device.get("/api/settings")
        self.assertNotIn("kosync-secret-1", body)
        settings = {item["key"]: item for item in json.loads(body)}
        self.assertEqual(settings["koServerUrl"]["value"], "https://sync.example")
        self.assertEqual(settings["koUsername"]["value"], "reader")
        self.assertTrue(settings["koPassword"]["hasPassword"])

    def test_a_value_out_of_range_is_ignored(self):
        before = self.settings()["paperDiyPowerTop"]["value"]
        status, body = self.device.request("/api/settings", {"paperDiyPowerTop": 9})
        self.assertEqual((status, body), (200, "Applied 0 setting(s)"))
        self.assertEqual(self.settings()["paperDiyPowerTop"]["value"], before)

    def test_bad_json_is_refused(self):
        status, _ = self.device.request("/api/settings", b"{not json")
        self.assertEqual(status, 400)

    def test_a_wifi_network_is_stored_and_its_password_is_never_sent_back(self):
        status, _ = self.device.request("/api/wifi", {"ssid": "HomeNet", "password": "correct horse battery"})
        self.assertEqual(status, 200)
        status, body = self.device.get("/api/wifi")
        self.assertEqual(status, 200)
        self.assertNotIn("correct horse battery", body)
        networks = json.loads(body)
        mine = [n for n in networks if n["ssid"] == "HomeNet"]
        self.assertEqual(len(mine), 1, body)
        self.assertTrue(mine[0]["hasPassword"])

    def test_a_wifi_network_needs_a_name(self):
        status, _ = self.device.request("/api/wifi", {"ssid": "", "password": "x"})
        self.assertEqual(status, 400)

    def test_an_opds_server_is_stored_and_its_password_is_never_sent_back(self):
        server = {"name": "Library", "url": "http://books.example/opds", "username": "reader", "password": "hunter2-opds"}
        status, _ = self.device.request("/api/opds", server)
        self.assertEqual(status, 200)
        status, body = self.device.get("/api/opds")
        self.assertEqual(status, 200)
        self.assertNotIn("hunter2-opds", body)
        mine = [s for s in json.loads(body) if s["name"] == "Library"]
        self.assertEqual(len(mine), 1, body)
        self.assertEqual(mine[0]["url"], "http://books.example/opds")
        self.assertTrue(mine[0]["hasPassword"])


if __name__ == "__main__":
    unittest.main()
