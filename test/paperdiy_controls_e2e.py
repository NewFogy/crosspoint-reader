"""End-to-end check of the PaperDIY lock, hold-to-sleep and status LED, on the real
firmware in the desktop simulator.

Needs the simulator build with a 4 second lock sleep:

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/paperdiy_controls_e2e.py

The simulator prints "[SIM] LED on" and "[SIM] LED off" whenever the firmware switches
the status LED, so the LED is checked from the log. Skipped when the binary is not built.
"""

import os
import re
import subprocess
import tempfile
import time
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sim_required import skip_unless_built  # noqa: E402
DEFAULT_BINARY = ROOT / ".pio" / "build" / "simulator_paperdiy_idle" / "program"
LOCK_SLEEP_MS = 4000  # -DCROSSPOINT_LOCK_SLEEP_MS in env:simulator_paperdiy_idle
HOME = "0:WAIT:Entering activity: Home"
# Two taps down the home menu and Select open File Transfer's network choice.
OPEN_TRANSFER = "DOWN;{t1}:DOWN;{t2}:ENTER"
NETWORK_SCREEN = "NetworkModeSelection"
SLEEP = "Sleep"


def binary_path():
    # The simulator runs in a temporary folder, so a relative path must be fixed first.
    return Path(os.environ.get("SIM_BINARY", str(DEFAULT_BINARY))).resolve()


def run(script, settle_s, extra_env=None, folder=None):
    """Runs the firmware on the script and returns everything it printed. With a folder the
    firmware runs there (so settings saved by an earlier run are used); otherwise in a new one."""
    with tempfile.TemporaryDirectory(prefix="controls-e2e-") as scratch:
        root = Path(folder or scratch)
        (root / "fs_" / "books").mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("CROSSPOINT_SIM_")}
        env.update(SDL_VIDEODRIVER="dummy", CROSSPOINT_SIM_INPUT_SCRIPT=script)
        env.update(extra_env or {})
        process = subprocess.Popen(
            [str(binary_path())], cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        try:
            output, _ = process.communicate(timeout=settle_s + 60)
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
    """True when the firmware really entered the activity.

    A WAIT that times out prints its own pattern, so a plain text search would find
    the script's text. Only a stamped firmware log line counts.
    """
    return re.search(rf"^\[\d+\] .*Entering activity: {activity}\s*$", output, re.MULTILINE) is not None


def slept(output):
    """True when the firmware really went to sleep (a stamped firmware log line)."""
    return re.search(r"^\[\d+\] .*\[MAIN\] Going to sleep", output, re.MULTILINE) is not None


def renders_after_sleep_starts(output):
    """Screen draws logged after the sleep marker. Sleep must not draw anything."""
    start = re.search(r"^\[\d+\] .*\[MAIN\] Going to sleep", output, re.MULTILINE)
    if not start:
        return None
    return len(re.findall(r"from clearScreen to displayBuffer", output[start.end() :]))


def led_levels(output):
    """The status LED levels in the order the firmware set them: 1 = on, 0 = off."""
    return [1 if match == "on" else 0 for match in re.findall(r"\[SIM\] LED (on|off)", output)]


def pulses(levels):
    """Number of times the LED came on."""
    return sum(1 for i, level in enumerate(levels) if level and (i == 0 or not levels[i - 1]))


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class PaperDiyControlsE2E(unittest.TestCase):
    def test_an_accepted_key_flashes_once(self):
        out = run(f"{HOME};300:DOWN;2500:QUIT", 5)
        self.assertEqual(led_levels(out), [1, 0], out[-1200:])

    def test_the_key_flash_can_be_turned_off_from_the_web_page(self):
        import web_settings_e2e

        with tempfile.TemporaryDirectory(prefix="keyflash-e2e-") as folder:
            device = web_settings_e2e.Device(folder)
            try:
                self.assertTrue(device.wait_until_serving())
                status, body = device.request("/api/settings", {"paperDiyKeyFlash": 0})
                self.assertEqual((status, body), (200, "Applied 1 setting(s)"))
            finally:
                device.close()
            # A new start with the saved setting: an accepted key must not flash.
            out = run(f"{HOME};300:DOWN;2500:QUIT", 5, folder=folder)
            self.assertTrue(entered(out, "Home"), out[-1200:])
            self.assertEqual(led_levels(out), [], out[-1200:])

    def test_a_key_while_locked_is_refused_with_two_flashes(self):
        # P:250 is a click (a power press far shorter than the 3 s hold): it locks. Then one key press.
        # 250 ms, not shorter: the firmware looks at the button once per loop pass, and a pass on a loaded CI runner
        # can take longer than a very short press.
        out = run(f"{HOME};300:P:250;1200:DOWN;3000:QUIT", 6)
        self.assertIn("Controls locked", out, out[-1500:])
        levels = led_levels(out)
        # The lock click holds the LED on once, the refused key flashes it twice.
        self.assertEqual(pulses(levels), 3, out[-1500:])
        self.assertEqual(levels[-1], 0)

    def test_a_locked_device_ignores_keys_and_an_unlocked_one_does_not(self):
        locked = run(
            f"{HOME};300:P:250;1000:DOWN;1500:DOWN;2000:ENTER;4000:QUIT",
            8,
        )
        self.assertFalse(entered(locked, NETWORK_SCREEN), locked[-1500:])
        unlocked = run(
            f"{HOME};300:P:250;1000:DOWN;1500:DOWN;2000:ENTER;2600:P:250;3200:DOWN;3700:DOWN;4200:ENTER;"
            "0:WAIT:Entering activity: NetworkModeSelection;100:QUIT",
            10,
        )
        self.assertTrue(entered(unlocked, NETWORK_SCREEN), unlocked[-1500:])

    def test_ending_a_file_transfer_session_does_not_restart_or_unlock(self):
        # Home -> File Transfer -> Create Hotspot (as in sync_session_e2e), then the 4 s idle limit
        # ends the session. The device must not restart (a restart would also drop the lock).
        to_hotspot = (
            f"{HOME};300:DOWN;700:DOWN;1100:ENTER;"
            "0:WAIT:Entering activity: NetworkModeSelection;800:DOWN;1200:DOWN;1600:ENTER;"
            "0:WAIT:Web server started;"
        )
        keys_after = "1500:DOWN;2000:DOWN;2500:DOWN;3000:ENTER;5000:QUIT"
        env = {"CROSSPOINT_SIM_HTTP_PORT": "18093"}

        def activities_after_the_session(output):
            tail = output[output.index("ending the sync session") :]
            return re.findall(r"^\[\d+\] .*Entering activity: (\w+)\s*$", tail, re.MULTILINE)

        unlocked = run(to_hotspot + "0:WAIT:ending the sync session;" + keys_after, 40, env)
        self.assertNotIn("Silent restart", unlocked, unlocked[-1500:])
        self.assertNotIn("[SIM] RESTART requested", unlocked)
        self.assertIn("Wi-Fi session ended without a restart", unlocked)
        self.assertIn("[SIM] WIFI mode off", unlocked)  # the radio really went off, not only the log line
        # Control: with the keys free, three steps down and Select open the Library.
        self.assertEqual(activities_after_the_session(unlocked), ["Home", "Library"], unlocked[-1500:])

        locked = run(to_hotspot + "500:P:250;0:WAIT:ending the sync session;" + keys_after, 40, env)
        self.assertNotIn("Silent restart", locked, locked[-1500:])
        self.assertNotIn("[SIM] RESTART requested", locked)
        # The click came while the server ran, so the device must say it locked before the session ended.
        self.assertIn("Controls locked", locked, locked[-1500:])
        self.assertLess(locked.index("Controls locked"), locked.index("ending the sync session"), locked[-1500:])
        # Still locked after the session: the same keys open nothing, and the 4 s lock timer sleeps it.
        self.assertEqual(activities_after_the_session(locked), ["Home", "LeaveScreenSleep"], locked[-1500:])
        self.assertTrue(slept(locked), locked[-1500:])

    def test_a_second_click_unlocks(self):
        out = run(f"{HOME};300:P:250;1000:P:250;1700:DOWN;3000:QUIT", 6)
        self.assertLess(out.index("Controls locked"), out.index("Controls unlocked"), out[-1500:])
        levels = led_levels(out)
        # Two clicks (one pulse each) and one accepted key (one flash), no refusal.
        self.assertEqual(pulses(levels), 3, out[-1500:])

    def test_a_new_image_is_confirmed_only_once_the_first_screen_is_up(self):
        # Rollback stays armed until the boot got this far (src/util/BootConfirm.h), so an image
        # that crashes during start-up goes back to the old one.
        out = run(f"{HOME};1000:QUIT", 6)
        confirmed = re.search(r"^\[(\d+)\] .*\[MAIN\] Boot confirmed", out, re.MULTILINE)
        home = re.search(r"^\[(\d+)\] .*Entering activity: Home", out, re.MULTILINE)
        self.assertTrue(confirmed, out[-1500:])
        self.assertTrue(home, out[-1500:])
        self.assertGreaterEqual(int(confirmed.group(1)), int(home.group(1)) - 1, "confirmed before the first screen")

    def test_holding_the_power_button_sleeps_and_lights_the_led_meanwhile(self):
        out = run(f"{HOME};300:P:3300;0:WAIT:Going to sleep;100:QUIT", 12)
        self.assertTrue(slept(out), out[-1500:])
        self.assertEqual(renders_after_sleep_starts(out), 0, out[-1500:])  # the previous screen stays as it is
        self.assertEqual(led_levels(out)[0], 1)  # the LED came on while it was held

    def test_a_click_does_not_sleep(self):
        out = run(f"{HOME};300:P:200;3000:QUIT", 6)
        self.assertFalse(slept(out))

    def test_a_locked_device_sleeps_after_the_lock_time(self):
        out = run(f"{HOME};300:P:250;0:WAIT:Going to sleep;100:QUIT", 15)
        self.assertTrue(slept(out), out[-1500:])

    def test_unlocking_cancels_the_lock_sleep(self):
        out = run(f"{HOME};300:P:250;1500:P:250;{300 + 1500 + LOCK_SLEEP_MS + 1500}:QUIT", 15)
        self.assertFalse(slept(out))


if __name__ == "__main__":
    unittest.main()
