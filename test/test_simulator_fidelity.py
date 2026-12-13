"""The desktop simulator keeps its own copy of the PaperDIY key timings, because the simulator repository stands
alone (it has its own BoardConfig stub and no SDK). A copy can drift, and then a simulator test passes for a
behaviour the device does not have. This reads both sides and fails when they disagree.

The simulator is the checkout at $CROSSPOINT_SIM_DIR (CI puts it next to the firmware as crosspoint-simulator).
Skipped when it is not there, unless REQUIRE_SIM=1.

Run: python3 test/test_simulator_fidelity.py
"""

import os
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIM = Path(os.environ.get("CROSSPOINT_SIM_DIR", ROOT.parent / "crosspoint-simulator"))
SDK = ROOT / "freeink-sdk" / "libs" / "hardware"


def number(text, name):
    match = re.search(rf"{name}\s*=\s*(\d+)", text)
    assert match, f"{name} not found"
    return int(match.group(1))


class SimulatorTimingsMatchTheSdk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sim_source = SIM / "src" / "HalGPIO.cpp"
        if not sim_source.is_file():
            if os.environ.get("REQUIRE_SIM") == "1":
                raise AssertionError(f"simulator source not found at {sim_source}")
            raise unittest.SkipTest("no simulator checkout")
        cls.sim = sim_source.read_text()
        cls.tracker = (SDK / "BoardConfig/include/PowerButtonTracker.h").read_text()
        cls.input = (SDK / "InputManager/include/InputManager.h").read_text()

    def test_the_power_hold_is_the_same(self):
        self.assertEqual(number(self.sim, "PAPERDIY_POWER_HOLD_MS"), number(self.tracker, "POWER_HOLD_MS"))

    def test_the_home_hold_extra_is_the_same(self):
        self.assertEqual(number(self.sim, "PAPERDIY_HOME_EXTRA_MS"), number(self.input, "TWO_BUTTON_HOME_EXTRA_MS"))

    def test_the_simulator_has_no_other_hold_numbers_for_the_keys(self):
        # Anything else that looks like a hold time in the PaperDIY block would be a second copy to keep in step.
        block = self.sim.split("PaperDIY power button, key feedback and status LED", 1)[1].split("paperDiyFeedback", 1)[0]
        constants = re.findall(r"static constexpr unsigned long (\w+)\s*=", block)
        self.assertEqual(sorted(constants), ["PAPERDIY_HOME_EXTRA_MS", "PAPERDIY_POWER_HOLD_MS"])


if __name__ == "__main__":
    unittest.main()
