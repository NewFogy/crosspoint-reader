"""End-to-end check of the low-battery question before File Transfer starts, on the
real firmware in the desktop simulator.

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/low_battery_sync_e2e.py

The simulator reads CROSSPOINT_SIM_BATTERY and CROSSPOINT_SIM_USB. Skipped when the
binary has not been built.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_required import skip_unless_built  # noqa: E402
DEFAULT_BINARY = ROOT / ".pio" / "build" / "simulator_paperdiy_idle" / "program"
HOME = "0:WAIT:Entering activity: Home"
# Home -> File Transfer is the third item. Select it with a held bottom key (ENTER).
OPEN_TRANSFER = "300:DOWN;700:DOWN;1100:ENTER"
WARNING = "Battery is low"


def binary_path():
    # The simulator runs in a temporary folder, so a relative path must be fixed first.
    return Path(os.environ.get("SIM_BINARY", str(DEFAULT_BINARY))).resolve()


def run(script, battery=None, usb=True, timeout=60):
    with tempfile.TemporaryDirectory(prefix="battery-e2e-") as folder:
        root = Path(folder)
        (root / "fs_" / "books").mkdir(parents=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("CROSSPOINT_SIM_")}
        env.update(SDL_VIDEODRIVER="dummy", CROSSPOINT_SIM_INPUT_SCRIPT=script, CROSSPOINT_SIM_SCREEN_TEXT="1")
        if battery is not None:
            env["CROSSPOINT_SIM_BATTERY"] = str(battery)
        if not usb:
            env["CROSSPOINT_SIM_USB"] = "0"
        process = subprocess.Popen(
            [str(binary_path())], cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        return checked_run(process, output)


def checked_run(process, output):
    """A test that expects nothing to happen (a lock that holds, no restart) would also pass if the simulator
    never started or crashed, so a run only counts when the firmware booted to Home and was not killed."""
    if process.returncode is None or process.returncode < 0:
        raise AssertionError(f"the simulator did not end cleanly (status {process.returncode}):\n{output[-2000:]}")
    if "Entering activity: Home" not in output:
        raise AssertionError("the firmware never reached Home:\n" + output[-2000:])
    return output


def entered(output, activity):
    """True when the firmware really entered the activity (a stamped log line)."""
    return re.search(rf"^\[\d+\] .*Entering activity: {activity}\s*$", output, re.MULTILINE) is not None


def screen_shows(output, text):
    """True when a drawn screen (a [SIM] SCREEN line) contains the text."""
    return any(text in line for line in output.splitlines() if line.startswith("[SIM] SCREEN:"))


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class LowBatteryBeforeSync(unittest.TestCase):
    def test_a_low_battery_on_battery_power_asks_first(self):
        out = run(f"{HOME};{OPEN_TRANSFER};3500:QUIT", battery=15, usb=False)
        self.assertTrue(screen_shows(out, WARNING), out[-1500:])
        self.assertFalse(entered(out, "NetworkModeSelection"))

    def test_cancelling_stays_on_the_home_screen(self):
        out = run(f"{HOME};{OPEN_TRANSFER};1800:BACK;3500:QUIT", battery=15, usb=False)
        self.assertTrue(screen_shows(out, WARNING))
        self.assertFalse(entered(out, "NetworkModeSelection"), out[-1500:])

    def test_going_on_starts_file_transfer(self):
        # The popup opens on Cancel; the bottom key moves to the confirm choice, then Select.
        out = run(f"{HOME};{OPEN_TRANSFER};1800:DOWN;2300:ENTER;6000:QUIT", battery=15, usb=False)
        self.assertTrue(entered(out, "NetworkModeSelection"), out[-1800:])

    def test_usb_power_skips_the_question(self):
        out = run(f"{HOME};{OPEN_TRANSFER};4000:QUIT", battery=15, usb=True)
        self.assertFalse(screen_shows(out, WARNING))
        self.assertTrue(entered(out, "NetworkModeSelection"), out[-1500:])

    def test_a_charged_battery_skips_the_question(self):
        out = run(f"{HOME};{OPEN_TRANSFER};4000:QUIT", battery=80, usb=False)
        self.assertFalse(screen_shows(out, WARNING))
        self.assertTrue(entered(out, "NetworkModeSelection"), out[-1500:])

    def test_exactly_at_the_line_does_not_ask(self):
        out = run(f"{HOME};{OPEN_TRANSFER};4000:QUIT", battery=20, usb=False)
        self.assertFalse(screen_shows(out, WARNING))
        self.assertTrue(entered(out, "NetworkModeSelection"), out[-1500:])


# Settings > Connectivity > Wi-Fi Networks opens the Wi-Fi list, which scans: a Wi-Fi session too.
SETTINGS_WIFI = (
    "300:DOWN;700:DOWN;1100:DOWN;1500:ENTER;2500:DOWN;3000:DOWN;3500:DOWN;4000:DOWN;4500:DOWN;5000:ENTER;"
    "6500:ENTER"
)
WIFI_LIST = "WifiSelection"


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class LowBatteryBeforeAnyWifiScreen(unittest.TestCase):
    """The owner asked for the question on every way into Wi-Fi, not only File Transfer (P-D11)."""

    def test_the_wifi_networks_row_asks_first_on_a_low_battery(self):
        out = run(f"{HOME};{SETTINGS_WIFI};8500:QUIT", battery=15, usb=False)
        self.assertTrue(screen_shows(out, WARNING), out[-1500:])
        self.assertFalse(entered(out, WIFI_LIST), out[-1500:])

    def test_cancelling_does_not_open_the_wifi_list(self):
        out = run(f"{HOME};{SETTINGS_WIFI};8200:BACK;10000:QUIT", battery=15, usb=False)
        self.assertTrue(screen_shows(out, WARNING))
        self.assertFalse(entered(out, WIFI_LIST), out[-1500:])

    def test_going_on_opens_the_wifi_list(self):
        out = run(f"{HOME};{SETTINGS_WIFI};8200:DOWN;8700:ENTER;11000:QUIT", battery=15, usb=False)
        self.assertTrue(entered(out, WIFI_LIST), out[-1800:])

    def test_usb_power_goes_straight_to_the_wifi_list(self):
        out = run(f"{HOME};{SETTINGS_WIFI};9000:QUIT", battery=15, usb=True)
        self.assertFalse(screen_shows(out, WARNING))
        self.assertTrue(entered(out, WIFI_LIST), out[-1500:])


if __name__ == "__main__":
    unittest.main()
