"""End-to-end check of the sync session idle timeout, on the real firmware in the
desktop simulator.

Needs the simulator build with a 4 second idle limit:

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/sync_session_e2e.py [--binary PATH]

The firmware's own millis() timestamps in its log decide the timing, so the checks do
not depend on how fast the host is. Skipped when the binary has not been built.
"""

import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_required import skip_unless_built  # noqa: E402
DEFAULT_BINARY = ROOT / ".pio" / "build" / "simulator_paperdiy_idle" / "program"
IDLE_LIMIT_MS = 4000  # -DCROSSPOINT_SYNC_IDLE_MS in env:simulator_paperdiy_idle
PORT = 18090

# Home -> File Transfer -> Create Hotspot (the third choice). Each step waits for the
# screen before pressing keys, so a slow host only makes the test slower.
SCRIPT = (
    "0:WAIT:Entering activity: Home;300:DOWN;700:DOWN;1100:ENTER;"
    "0:WAIT:Entering activity: NetworkModeSelection;800:DOWN;1200:DOWN;1600:ENTER;"
    "120000:QUIT"
)
STAMP = re.compile(r"^\[(\d+)\]")


def binary_path():
    # The simulator runs in a temporary folder, so a relative path must be fixed first.
    return Path(os.environ.get("SIM_BINARY", str(DEFAULT_BINARY))).resolve()


def port_free(port):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


class Simulator:
    def __init__(self, binary):
        self.dir = tempfile.TemporaryDirectory(prefix="sync-e2e-")
        root = Path(self.dir.name)
        (root / "fs_" / "books").mkdir(parents=True)
        self.log_path = root / "simulator.log"
        env = {k: v for k, v in os.environ.items() if not k.startswith("CROSSPOINT_SIM_")}
        env.update(
            SDL_VIDEODRIVER="dummy",
            CROSSPOINT_SIM_HTTP_PORT=str(PORT),
            CROSSPOINT_SIM_INPUT_SCRIPT=SCRIPT,
        )
        self.log = self.log_path.open("w+")
        self.process = subprocess.Popen([str(binary)], cwd=root, env=env, stdout=self.log, stderr=self.log)

    def text(self):
        self.log.flush()
        return self.log_path.read_text(errors="replace")

    def stamp_of(self, needle):
        """Firmware time of the first log line containing needle, or None."""
        for line in self.text().splitlines():
            if needle in line:
                match = STAMP.match(line)
                if match:
                    return int(match.group(1))
        return None

    def wait_for(self, needle, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.stamp_of(needle) is not None:
                return self.stamp_of(needle)
            if self.process.poll() is not None:
                break
            time.sleep(0.1)
        return None

    def request(self, path="/api/status", timeout=1.5):
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}", timeout=timeout) as response:
            return response.status

    def server_up(self):
        try:
            return self.request() == 200
        except (urllib.error.URLError, OSError, TimeoutError):
            return False

    def wait_for_server(self, timeout=40):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.server_up():
                return True
            if self.process.poll() is not None:
                return False
            time.sleep(0.2)
        return False

    def close(self):
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.log.close()
        self.dir.cleanup()


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class SyncSessionIdleTest(unittest.TestCase):
    def setUp(self):
        if not port_free(PORT) or not port_free(PORT + 1):
            self.skipTest(f"ports {PORT} and {PORT + 1} are busy")
        self.sim = Simulator(binary_path())
        self.addCleanup(self.sim.close)
        self.assertTrue(self.sim.wait_for_server(), "web server did not start:\n" + self.sim.text()[-1500:])
        self.started_at = self.sim.stamp_of("Web server started successfully")
        self.assertIsNotNone(self.started_at)

    def ended_at(self, timeout):
        return self.sim.wait_for("ending the sync session", timeout)

    def test_an_idle_session_ends_after_the_limit(self):
        ended = self.ended_at(timeout=IDLE_LIMIT_MS / 1000 + 10)
        self.assertIsNotNone(ended, "the session never ended:\n" + self.sim.text()[-1500:])
        idle = ended - self.started_at
        self.assertGreaterEqual(idle, IDLE_LIMIT_MS, f"ended after only {idle} ms")
        self.assertLess(idle, IDLE_LIMIT_MS + 1500, f"ended too late: {idle} ms")

    def test_the_server_and_radio_are_shut_down_and_home_is_shown(self):
        self.assertIsNotNone(self.ended_at(timeout=IDLE_LIMIT_MS / 1000 + 10))
        self.assertIsNotNone(self.sim.wait_for("Web server stopped", 5), "server was not stopped")
        # The PaperDIY never restarts itself: the session ends in place and Home comes back.
        self.assertIsNotNone(self.sim.wait_for("Wi-Fi session ended without a restart", 5), "radio was not shut down")
        self.assertIsNone(self.sim.stamp_of("Silent restart"), "the device restarted")
        text = self.sim.text()
        self.assertNotIn("[SIM] RESTART requested", text, "the device asked for a restart")
        self.assertIn("[SIM] WIFI mode off", text, "the radio was never switched off")
        # Home must come back AFTER the session ended (Home was also entered at boot).
        ended = self.sim.stamp_of("ending the sync session")
        deadline = time.monotonic() + 5
        back_home = False
        while time.monotonic() < deadline and not back_home:
            for line in self.sim.text().splitlines():
                match = STAMP.match(line)
                if match and int(match.group(1)) >= ended and "Entering activity: Home" in line:
                    back_home = True
            time.sleep(0.1)
        self.assertTrue(back_home, "did not return home")
        time.sleep(0.5)
        self.assertFalse(self.sim.server_up(), "the server still answers after the session ended")

    def test_requests_keep_the_session_alive(self):
        # Ping for more than twice the limit; the session must survive all of it.
        end = time.monotonic() + 2.5 * IDLE_LIMIT_MS / 1000
        while time.monotonic() < end:
            self.assertTrue(self.sim.server_up(), "the server stopped while it was in use")
            self.assertIsNone(self.sim.stamp_of("ending the sync session"), "the session ended during activity")
            time.sleep(1.0)

    def test_the_idle_time_restarts_from_the_last_request(self):
        end = time.monotonic() + 1.5 * IDLE_LIMIT_MS / 1000
        while time.monotonic() < end:
            self.sim.server_up()
            time.sleep(1.0)
        last_request = self.sim.stamp_of("ending the sync session")
        self.assertIsNone(last_request)
        # Stop talking. It must end one limit after the final request, not one limit after the start.
        mark = time.monotonic()
        ended = self.ended_at(timeout=IDLE_LIMIT_MS / 1000 + 10)
        self.assertIsNotNone(ended)
        waited = time.monotonic() - mark
        self.assertGreater(waited, 1.5, "ended almost immediately after the last request")
        self.assertLess(waited, IDLE_LIMIT_MS / 1000 + 3)


if __name__ == "__main__":
    if "--binary" in sys.argv:
        i = sys.argv.index("--binary")
        os.environ["SIM_BINARY"] = sys.argv[i + 1]
        del sys.argv[i : i + 2]
    unittest.main()
