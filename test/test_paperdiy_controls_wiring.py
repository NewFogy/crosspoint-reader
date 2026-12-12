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


class PowerSettings(unittest.TestCase):
    def test_the_power_button_actions_are_hidden_on_the_paperdiy(self):
        # The power button locks and sleeps there; an action bound to it would silently do nothing.
        settings = read("src/SettingsList.cpp")
        helper = re.search(r"static void emitPowerButtonSettings\(.*?\n\}", settings, re.DOTALL)
        self.assertIsNotNone(helper, "the helper that emits the board settings is missing")
        body = helper.group(0)
        self.assertLess(body.index("isPaperDiy()"), body.index("buildShortPowerButtonSetting()"))
        self.assertLess(body.index("isPaperDiy()"), body.index("buildDoublePowerButtonSetting()"))
        # And the list goes through it, not around it.
        outside = settings.replace(body, "")
        self.assertNotIn("buildShortPowerButtonSetting()", outside)
        self.assertNotIn("buildDoublePowerButtonSetting()", outside)
        self.assertIn("emitBoardSettings(emit);", outside)


class OrientationSettings(unittest.TestCase):
    def test_the_settings_exist_with_the_build_default(self):
        settings = read("src/CrossPointSettings.h")
        self.assertRegex(settings, r"uint8_t paperDiyPowerTop = PAPERDIY_FLIPPED;")
        self.assertRegex(settings, r"uint8_t paperDiyReverseKeys = 0;")

    def test_the_settings_are_offered_only_on_the_paperdiy(self):
        settings = read("src/SettingsList.cpp")
        helper = re.search(r"static void emitBoardSettings\(.*?\n\}", settings, re.DOTALL).group(0)
        paperdiy_branch = helper.split("isPaperDiy()", 1)[1].split("return;", 1)[0]
        self.assertIn("paperDiyPowerTop", paperdiy_branch)
        self.assertIn("paperDiyReverseKeys", paperdiy_branch)
        self.assertNotIn("paperDiyPowerTop", settings.replace(helper, ""))

    def test_the_runtime_applies_both_through_the_orientation_rule(self):
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        self.assertIn("controls::orientationFor(", runtime)
        self.assertIn("display.setPanelRotation(", runtime)
        self.assertIn("gpio.setKeysSwapped(", runtime)
        self.assertIn("SETTINGS.paperDiyPowerTop", runtime)
        self.assertIn("SETTINGS.paperDiyReverseKeys", runtime)

    def test_the_strings_exist(self):
        yaml = read("lib/I18n/translations/english.yaml")
        for key in ("STR_SCREEN_ORIENTATION", "STR_POWER_BUTTON_TOP", "STR_POWER_BUTTON_BOTTOM",
                    "STR_REVERSE_SIDE_KEYS", "STR_FLIP_SCREEN"):
            self.assertRegex(yaml, rf"^{key}: ", f"{key} is missing")


class StatusLed(unittest.TestCase):
    def test_the_level_is_given_to_the_hal_every_frame(self):
        # HalGPIO remembers the level and retries a failed write, so the caller must not
        # cache it too: a cached level would hide the retry for ever.
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        self.assertIn("gpio.setStatusLed(out.ledOn);", runtime)
        self.assertNotIn("ledLevel", runtime)

    def test_a_failing_led_write_is_retried_slowly(self):
        hal = read("lib/hal/HalGPIO.cpp")
        body = hal.split("bool HalGPIO::setStatusLed", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("controls::RetryGate", body)
        self.assertIn(".allowed(", body)
        self.assertIn(".failed(", body)
        self.assertIn(".succeeded()", body)

    def test_the_led_goes_out_before_the_power_is_cut(self):
        power = read("lib/hal/HalPowerManager.cpp")
        block = power.split("FREEINK_DEVICE_PAPERDIY", 2)[-1]
        led = block.index("setStatusLed(false)")
        shutdown = block.index("requestShutdown")
        self.assertLess(led, shutdown)

    def test_the_sequencer_is_a_firmware_header(self):
        self.assertTrue((ROOT / "src/util/LedSequencer.h").is_file())
        self.assertNotIn("InputManager/include", read("platformio.simulator.ini"))


if __name__ == "__main__":
    unittest.main()
