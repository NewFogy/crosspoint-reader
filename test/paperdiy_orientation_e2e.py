"""End-to-end check of the PaperDIY screen orientation setting and the reader's quick
Flip screen action, on the real firmware in the desktop simulator.

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    python3 test/paperdiy_orientation_e2e.py

The simulator prints "[SIM] PANEL ROTATION n" when the firmware turns the panel, so the
turn is checked from the log. Skipped when the binary has not been built.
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
sys.path.insert(0, str(ROOT / "test" / "visual" / "paperdiy"))
import visual_lib  # noqa: E402  (builds the small test book)

DEFAULT_BINARY = ROOT / ".pio" / "build" / "simulator_paperdiy_idle" / "program"
HOME = "0:WAIT:Entering activity: Home"
OPEN_BOOK = (
    "300:ENTER;0:WAIT:SCREEN:.*books;300:ENTER;0:WAIT:SCREEN:.*morning-train;300:ENTER;0:WAIT:SCREEN:.*notebook;"
)


def binary_path():
    # The simulator runs in a temporary folder, so a relative path must be fixed first.
    return Path(os.environ.get("SIM_BINARY", str(DEFAULT_BINARY))).resolve()


# After the first flip the side keys have traded places: the script's BACK key (the top key)
# now selects and its ENTER key (the bottom key) goes back.
SELECT_AFTER_FLIP = "BACK"
BACK_AFTER_FLIP = "ENTER"


def swapped(script):
    """The same script for a device whose side keys have traded places (the keys it names are
    the physical ones, so each takes the other's job)."""
    other = {"UP": "DOWN", "DOWN": "UP", "BACK": "ENTER", "ENTER": "BACK"}
    return re.sub(r":(UP|DOWN|BACK|ENTER)(?=;|$)", lambda m: ":" + other[m.group(1)], script)


def downs(count, start):
    return ";".join(f"{start + 500 * i}:DOWN" for i in range(count)) + ";"


def run_in(root, script, timeout=90):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CROSSPOINT_SIM_")}
    env.update(SDL_VIDEODRIVER="dummy", CROSSPOINT_SIM_INPUT_SCRIPT=script, CROSSPOINT_SIM_SCREEN_TEXT="1")
    result = subprocess.run(
        [str(binary_path())], cwd=root, env=env, capture_output=True, text=True, timeout=timeout, check=False
    )
    return result.stdout + result.stderr


def fresh_folder():
    folder = tempfile.TemporaryDirectory(prefix="orientation-e2e-")
    root = Path(folder.name)
    (root / "fs_" / "books").mkdir(parents=True)
    visual_lib.build_epub(root / "fs_" / "books" / visual_lib.BOOK_FILE)
    return folder, root


def rotations(output):
    """The panel rotations the firmware asked for, in order."""
    return [int(n) for n in re.findall(r"\[SIM\] PANEL ROTATION (\d)", output)]


def screen_shows(output, text):
    return any(text in line for line in output.splitlines() if line.startswith("[SIM] SCREEN:"))


def entered(output, activity):
    return re.search(rf"^\[\d+\] .*Entering activity: {activity}\s*$", output, re.MULTILINE) is not None


# Display page rows above "Screen orientation": Hide Battery, Refresh Frequency, UI Theme, UI Font, Night Mode.
# (The four sleep picture rows are not offered on this board.)
ROWS_ABOVE_ORIENTATION = 5
SETTINGS_TO_ROW = f"{HOME};300:DOWN;700:DOWN;1100:DOWN;1500:ENTER;2500:DOWN;3000:ENTER;" + downs(
    ROWS_ABOVE_ORIENTATION, 4200
)
ROW_ACTION_AT = 4200 + 500 * ROWS_ABOVE_ORIENTATION + 300


@skip_unless_built(binary_path(), "build env:simulator_paperdiy_idle first")
class OrientationE2E(unittest.TestCase):
    def setUp(self):
        self.folder, self.root = fresh_folder()
        self.addCleanup(self.folder.cleanup)

    def test_the_setting_starts_with_the_power_button_on_top(self):
        out = run_in(self.root, f"{HOME};300:DOWN;700:DOWN;1100:DOWN;1500:ENTER;2500:DOWN;3000:ENTER;4500:QUIT")
        self.assertTrue(screen_shows(out, "Screen orientation | Power button on top"), out[-1500:])
        self.assertEqual(rotations(out), [])  # nothing to turn: the panel already starts that way

    def test_the_sleep_screen_settings_are_not_offered(self):
        # Sleep draws nothing on this board, so the settings that choose a sleep picture are hidden.
        out = run_in(self.root, f"{HOME};300:DOWN;700:DOWN;1100:DOWN;1500:ENTER;2500:DOWN;3000:ENTER;4500:QUIT")
        display_page = [l for l in out.splitlines() if l.startswith("[SIM] SCREEN: 100% | Display |")]
        self.assertTrue(display_page, out[-1500:])
        for hidden in ("Sleep Screen", "Quick Resume"):
            self.assertNotIn(hidden, display_page[-1])

    def test_choosing_power_button_on_the_bottom_turns_the_panel(self):
        out = run_in(self.root, f"{SETTINGS_TO_ROW}{ROW_ACTION_AT}:ENTER;{ROW_ACTION_AT + 2500}:QUIT")
        self.assertTrue(screen_shows(out, "Screen orientation | Power button on bottom"), out[-1800:])
        self.assertEqual(rotations(out), [0], out[-1800:])

    def test_choosing_it_again_turns_the_panel_back(self):
        out = run_in(
            self.root,
            f"{SETTINGS_TO_ROW}{ROW_ACTION_AT}:ENTER;{ROW_ACTION_AT + 2000}:{SELECT_AFTER_FLIP};{ROW_ACTION_AT + 4500}:QUIT",
        )
        self.assertEqual(rotations(out), [0, 2], out[-1800:])

    def test_the_choice_is_remembered_across_a_restart(self):
        run_in(
            self.root,
            f"{SETTINGS_TO_ROW}{ROW_ACTION_AT}:ENTER;{ROW_ACTION_AT + 2500}:{BACK_AFTER_FLIP};"
            f"{ROW_ACTION_AT + 3500}:{BACK_AFTER_FLIP};{ROW_ACTION_AT + 5000}:QUIT",
        )
        second = run_in(self.root, f"{HOME};4000:QUIT")
        self.assertEqual(rotations(second), [0], second[-1500:])

    def test_the_book_menu_has_a_quick_flip(self):
        script = f"{HOME};{OPEN_BOOK}500:ENTER;0:WAIT:Entering activity: EpubReaderMenu;" + downs(5, 600)
        script += f"{600 + 500 * 5 + 300}:ENTER;{600 + 500 * 5 + 3300}:QUIT"
        out = run_in(self.root, script)
        self.assertTrue(screen_shows(out, "Flip screen | Power button top") or screen_shows(out, "Flip screen | Power button on top"), out[-2000:])
        self.assertTrue(screen_shows(out, "Flip screen | Power button on bottom"), out[-2000:])
        self.assertEqual(rotations(out), [0], out[-2000:])

    def test_the_two_places_share_one_setting(self):
        # Flip in the book's menu, then look at Settings: it must show the same choice.
        flip = f"{HOME};{OPEN_BOOK}500:ENTER;0:WAIT:Entering activity: EpubReaderMenu;" + downs(5, 600)
        flip += f"{600 + 500 * 5 + 300}:ENTER;{600 + 500 * 5 + 3000}:QUIT"
        run_in(self.root, flip)
        # Home now has the open book as its first item, so Settings is one step further down.
        looking = swapped(f"{HOME};300:DOWN;700:DOWN;1100:DOWN;1500:DOWN;2000:ENTER;3000:DOWN;3500:ENTER;5000:QUIT")
        out = run_in(self.root, looking)
        self.assertTrue(screen_shows(out, "Screen orientation | Power button on bottom"), out[-1500:])

    def test_turning_the_screen_trades_the_side_keys(self):
        # Flip to "bottom" in Settings and go back to Home, which reopens on Settings (the last
        # item). Press the top key (UP) and then Select (the top key held, BACK): turned away
        # from the build default the keys have traded, so UP is "down" and wraps to Browse
        # Files. Unswapped, UP would have moved up to File Transfer instead.
        script = f"{SETTINGS_TO_ROW}{ROW_ACTION_AT}:ENTER;{ROW_ACTION_AT + 2000}:{BACK_AFTER_FLIP};"
        script += f"{ROW_ACTION_AT + 3200}:{BACK_AFTER_FLIP};{ROW_ACTION_AT + 4500}:UP;"
        script += f"{ROW_ACTION_AT + 5200}:{SELECT_AFTER_FLIP};{ROW_ACTION_AT + 8500}:QUIT"
        out = run_in(self.root, script)
        self.assertTrue(entered(out, "FileBrowser"), out[-2000:])
        self.assertFalse(entered(out, "NetworkModeSelection"), out[-2000:])


if __name__ == "__main__":
    unittest.main()
