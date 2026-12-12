"""Check that the PaperDIY controls are connected to the firmware.

The rules themselves are tested in test/paperdiy_controls. What can silently
break is the wiring: the main loop must run them right after the input is
read, and the idle default must come from them. A refactor can drop either
without a compile error, so this reads the sources.

Run: python3 test/test_paperdiy_controls_wiring.py
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class MainLoopWiring(unittest.TestCase):
    def setUp(self):
        self.loop = read("src/main.cpp").split("void loop()", 1)[1]

    def test_the_controls_step_runs_right_after_the_input_update(self):
        update = self.loop.index("mappedInputManager.update();")
        step = self.loop.index("paperDiyControlsStep(")
        # Nothing but the guard sits between the two, so no activity reads
        # a key before the lock can hide it.
        between = self.loop[update:step]
        self.assertNotIn("activityManager.loop", between)
        self.assertLess(step - update, 400)

    def test_the_step_only_runs_on_the_paperdiy(self):
        call = self.loop.index("paperDiyControlsStep(")
        guard = self.loop[max(0, call - 200) : call]
        self.assertIn("FREEINK_DEVICE_PAPERDIY", guard)
        self.assertIn("isPaperDiy()", guard)

    def test_a_running_transfer_delays_the_lock_sleep(self):
        call = self.loop.index("paperDiyControlsStep(")
        statement = self.loop[call : self.loop.index(";", call)]
        self.assertIn("preventAutoSleep()", statement)

    def test_a_sleep_request_goes_through_the_normal_sleep_path(self):
        call = self.loop.index("paperDiyControlsStep(")
        block = self.loop[call : call + 300]
        self.assertIn("enterDeepSleep()", block)


class IdleDefault(unittest.TestCase):
    def test_the_paperdiy_default_is_the_controls_number(self):
        settings = read("src/CrossPointSettings.h")
        paperdiy = re.search(r"#if FREEINK_DEVICE_PAPERDIY\s+uint8_t sleepTimeoutMinutes = ([\w:]+);", settings)
        self.assertIsNotNone(paperdiy, "the PaperDIY branch of sleepTimeoutMinutes is missing")
        self.assertEqual(paperdiy.group(1), "controls::IDLE_SLEEP_MINUTES")

    def test_other_boards_keep_ten_minutes(self):
        settings = read("src/CrossPointSettings.h")
        self.assertRegex(settings, r"#else\s+uint8_t sleepTimeoutMinutes = 10;")


class SimulatorBuild(unittest.TestCase):
    def test_the_simulator_can_find_the_sdk_led_header(self):
        ini = read("platformio.simulator.ini")
        self.assertIn("-Ifreeink-sdk/libs/hardware/InputManager/include", ini)


if __name__ == "__main__":
    unittest.main()
