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
        helper = re.search(r"static void emitBoardSettings\(.*?\n\}", settings, re.DOTALL)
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

    def test_the_panel_turn_is_made_under_the_render_lock(self):
        # The render task pushes frames under RenderLock; turning the panel in the middle of a
        # push would tear the frame.
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        turn = runtime.index("display.setPanelRotation(")
        before = runtime[:turn]
        self.assertIn("RenderLock", before[before.rindex("{") - 80 : turn])
        # And the lock is released before the redraw below, which takes its own.
        after = runtime[turn : turn + 400]
        self.assertLess(after.index("}"), after.index("handleForcedRefresh()"))

    def test_every_screen_is_redrawn_after_the_turn_not_only_the_reader(self):
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        self.assertRegex(runtime, r"if \(!activityManager\.handleForcedRefresh\(\)\)")
        fallback = runtime.split("handleForcedRefresh()", 1)[1][:300]
        self.assertIn("RenderLock", fallback)
        self.assertIn("displayBuffer(HalDisplay::HALF_REFRESH)", fallback)

    def test_a_gray_pass_in_flight_is_cancelled_before_the_turn(self):
        sdk = read("freeink-sdk/libs/display/FreeInkDisplay/src/FreeInkDisplay.cpp")
        body = sdk.split("void FreeInkDisplay::setPanelRotation", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("cancelGrayscalePass();", body)

    def test_the_strings_exist(self):
        yaml = read("lib/I18n/translations/english.yaml")
        for key in ("STR_SCREEN_ORIENTATION", "STR_POWER_BUTTON_TOP", "STR_POWER_BUTTON_BOTTOM",
                    "STR_REVERSE_SIDE_KEYS", "STR_FLIP_SCREEN"):
            self.assertRegex(yaml, rf"(?m)^{key}: ", f"{key} is missing")


class UsbPoweredSleep(unittest.TestCase):
    """With USB the PM1 cannot cut power. The power button is wired only to the PM1, so a deep-sleeping
    ESP could never see it; the board must poll it in a light-sleep loop instead."""

    text = read("lib/hal/HalPowerManager.cpp")

    def test_the_usb_path_polls_the_power_button_and_both_keys(self):
        body = self.text.split("static void sleepUntilWakeOnUsb()", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("readPowerButtonPressed(", body)
        self.assertIn("keys.up", body)
        self.assertIn("keys.down", body)
        self.assertIn("usb_wake::Tracker", body)
        self.assertIn("esp_light_sleep_start()", body)
        self.assertNotIn("deepSleep", body)

    def test_the_nap_asks_the_pm1_to_cut_the_power_again_inside_its_loop(self):
        body = self.text.split("static void sleepUntilWakeOnUsb()", 1)[1].split("\n}\n", 1)[0]
        loop = body.split("while (true) {", 1)[1]
        self.assertIn("usb_wake::ShutdownResend", body)
        self.assertIn("freeink::m5pm1::requestShutdown()", loop)
        self.assertLess(loop.index("shutdown.due("), loop.index("esp_light_sleep_start()"))

    def test_it_restarts_like_a_deep_sleep_wake_would(self):
        body = self.text.split("static void sleepUntilWakeOnUsb()", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("esp_restart();", body)

    def test_the_paperdiy_start_of_sleep_uses_it(self):
        self.assertIn("  sleepUntilWakeOnUsb();\n", self.text)
        self.assertNotIn("sleepUntilEitherKey", self.text)


class PhoneInsteadOfKeyboard(unittest.TestCase):
    """The on-screen keyboard needs Left and Right keys. Without them the Wi-Fi screen must send the owner
    to the device web page on their phone instead of opening a keyboard that cannot be used."""

    text = read("src/activities/network/WifiSelectionActivity.cpp")

    def body(self, name):
        return self.text.split(f"void WifiSelectionActivity::{name}() {{", 1)[1].split("\n}\n", 1)[0]

    def test_the_password_prompt_checks_whether_the_device_can_type(self):
        body = self.body("promptPasswordEntry")
        self.assertIn("text_entry::canTypeOnDevice(", body)
        self.assertLess(body.index("canTypeOnDevice"), body.index("KeyboardEntryActivity"))

    def test_the_hidden_network_prompt_checks_too(self):
        body = self.body("promptHiddenSsid")
        self.assertIn("text_entry::canTypeOnDevice(", body)
        self.assertLess(body.index("canTypeOnDevice"), body.index("KeyboardEntryActivity"))

    def test_the_phone_route_starts_the_hotspot_and_has_its_strings(self):
        self.assertIn("goToFileTransfer()", self.text)
        yaml = read("lib/I18n/translations/english.yaml")
        for key in ("STR_USE_YOUR_PHONE", "STR_TYPE_ON_PHONE_BODY"):
            self.assertRegex(yaml, rf"(?m)^{key}: ")


class WifiListDoesNotBlockSleepForEver(unittest.TestCase):
    """The Wi-Fi list used to stop auto-sleep in every state, so a device left on it kept its radio on until the
    battery died. Only real work (scanning, connecting) may block sleep."""

    header = read("src/activities/network/WifiSelectionActivity.h")

    def test_it_blocks_sleep_only_while_working(self):
        rule = re.search(r"bool preventAutoSleep\(\) override \{(.*?)\}", self.header, re.DOTALL).group(1)
        self.assertNotRegex(rule.strip(), r"^return true;$")
        for busy in ("SCANNING", "AUTO_CONNECTING", "CONNECTING"):
            self.assertIn(f"WifiSelectionState::{busy}", rule)
        for idle in ("NETWORK_LIST", "PASSWORD_ENTRY", "CONNECTED", "CONNECTION_FAILED"):
            self.assertNotIn(idle, rule)


class UsbNapWakeBootsLikeASleepWake(unittest.TestCase):
    """The USB nap ends in a software restart. A restart is not a sleep wake to the boot code, so it would show the
    boot splash. The nap leaves a marker that the next boot reads once and turns into a power button wake, the way a
    battery-powered power click boots. (A source guard: it needs a real reset to run.)"""

    hal = read("lib/hal/HalGPIO.cpp")
    power = read("lib/hal/HalPowerManager.cpp")

    def test_the_nap_marks_the_wake_before_it_restarts(self):
        body = self.power.split("static void sleepUntilWakeOnUsb()", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("HalGPIO::markUsbNapWake();", body)
        self.assertLess(body.index("HalGPIO::markUsbNapWake();"), body.index("esp_restart();"))

    def test_only_a_software_restart_with_the_marker_counts(self):
        body = self.hal.split("static bool consumeUsbNapMarker()", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("esp_reset_reason() != ESP_RST_SW || usbNapMarker != USB_NAP_MARKER", body)
        self.assertIn("usbNapMarker = 0;", body)  # used once, so a later restart is not mistaken for it

    def test_the_reason_is_worked_out_once_per_boot(self):
        body = self.hal.split("HalGPIO::WakeupReason HalGPIO::getWakeupReason() const", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("static const WakeupReason", body)
        self.assertIn("consumeUsbNapMarker()", body)


class KeyFlashSetting(unittest.TestCase):
    """The owner can turn the LED flash for an accepted key off (SPEC-draft.md R6, LED)."""

    def test_the_setting_exists_and_is_on_by_default(self):
        self.assertRegex(read("src/CrossPointSettings.h"), r"uint8_t paperDiyKeyFlash = 1;")

    def test_it_is_offered_only_on_the_paperdiy_under_controls(self):
        settings = read("src/SettingsList.cpp")
        helper = re.search(r"static void emitBoardSettings\(.*?\n\}", settings, re.DOTALL).group(0)
        paperdiy_branch = helper.split("isPaperDiy()", 1)[1].split("return;", 1)[0]
        self.assertRegex(paperdiy_branch, re.compile(r"STR_KEY_FLASH.*paperDiyKeyFlash.*STR_CAT_CONTROLS", re.DOTALL))
        self.assertNotIn("paperDiyKeyFlash", settings.replace(helper, ""))

    def test_the_runtime_passes_it_to_the_rules_every_frame(self):
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        step = runtime.split("bool paperDiyControlsStep(", 1)[1]
        self.assertIn("rules.setKeyFlashEnabled(SETTINGS.paperDiyKeyFlash != 0);", step)

    def test_the_string_exists(self):
        self.assertRegex(read("lib/I18n/translations/english.yaml"), r"(?m)^STR_KEY_FLASH: ")


class ReaderQuickFlip(unittest.TestCase):
    """The book's menu has a quick Flip screen action, on the PaperDIY only."""

    def setUp(self):
        self.header = read("src/activities/reader/EpubReaderMenuActivity.h")
        self.menu = read("src/activities/reader/EpubReaderMenuActivity.cpp")
        self.reader = read("src/activities/reader/EpubReaderActivity.cpp")

    def test_the_action_exists_with_one_shared_toggle(self):
        self.assertIn("FLIP_SCREEN", self.header)
        self.assertIn("void toggle();", read("src/PaperDiyOrientationSettings.h"))
        self.assertIn("StrId valueLabel();", read("src/PaperDiyOrientationSettings.h"))

    def test_only_the_paperdiy_is_offered_it(self):
        add = re.search(r"if \(BoardConfig::isPaperDiy\(\)\) \{?\s*items\.push_back\(\{MenuAction::FLIP_SCREEN, StrId::STR_FLIP_SCREEN\}\);", self.menu)
        self.assertIsNotNone(add, "the PaperDIY-only Flip screen item is missing from buildMenuItems")

    def test_the_list_menu_flips_in_place(self):
        block = self.menu.split("selectedAction == MenuAction::FLIP_SCREEN", 1)[1].split("return;", 1)[0]
        self.assertIn("paperdiy_orientation::toggle()", block)
        self.assertIn("action == MenuAction::FLIP_SCREEN", self.menu)  # its row shows the current choice
        self.assertIn("paperdiy_orientation::valueLabel()", self.menu)

    def test_the_toolbar_menu_flips_in_place_too(self):
        row = self.reader.split("case MA::FLIP_SCREEN:", 2)
        self.assertGreaterEqual(len(row), 3, "the More panel needs a value case and an action case")
        self.assertIn("paperdiy_orientation::valueLabel()", row[1])
        self.assertIn("paperdiy_orientation::toggle()", row[2])

    def test_the_result_handler_leaves_it_to_the_menu(self):
        # Both menus flip in place, so the confirm handler must list it with the other in-place actions
        # (a no-op case) and must not treat it as a leaf action that closes the menu.
        confirm = self.reader.split("void EpubReaderActivity::onReaderMenuConfirm", 1)[1].split("\nunsigned long ", 1)[0]
        group = re.search(r"((?:\s*case EpubReaderMenuActivity::MenuAction::\w+:)+)\s*(?://[^\n]*\s*)*break;", confirm)
        in_place = [m for m in re.finditer(r"((?:case EpubReaderMenuActivity::MenuAction::\w+:\s*)+)(?://[^\n]*\s*)*break;", confirm)]
        self.assertTrue(any("FLIP_SCREEN" in m.group(1) and "NIGHT_MODE" in m.group(1) for m in in_place))
        self.assertIsNotNone(group)

    def test_the_two_override_markers_name_a_reason(self):
        # The complexity gate accepts "complexity-allow: <reason>"; the owner approved it for these two
        # upstream functions only (a Flip screen case in the menu switches, the PaperDIY hook in the main loop).
        for source, anchor in (("src/activities/reader/EpubReaderActivity.cpp", "void EpubReaderActivity::onReaderMenuConfirm"),
                               ("src/activities/reader/EpubReaderActivity.cpp", "void EpubReaderActivity::activateMoreRow"),
                               ("src/main.cpp", "void loop()")):
            with self.subTest(function=anchor):
                body = read(source).split(anchor, 1)[1][:600]
                self.assertRegex(body, r"complexity-allow: \S+ .{20,}")


class EveryWifiScreenEndsItself(unittest.TestCase):
    """Wi-Fi is on only while the owner uses it (SPEC-draft.md, R2). File Transfer and Calibre Connect both run a web
    server, so both must end their session after the idle limit (src/network/SyncSession.h, host tested)."""

    def test_calibre_connect_uses_the_session_timer(self):
        header = read("src/activities/network/CalibreConnectActivity.h")
        source = read("src/activities/network/CalibreConnectActivity.cpp")
        self.assertIn("SyncSession session;", header)
        self.assertIn("session.start(millis());", source)
        check = source.split("void CalibreConnectActivity::endSessionIfIdle(", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("session.noteActivity(webServer->lastActivityMs());", check)
        self.assertIn("session.setBusy(webServer->uploadInProgress(),", check)
        self.assertIn("session.expired(now)", check)
        self.assertIn("exitRequested = true;", check)
        loop = source.split("void CalibreConnectActivity::loop()", 1)[1]
        self.assertIn("endSessionIfIdle(", loop)

    def test_file_transfer_still_does(self):
        source = read("src/activities/network/CrossPointWebServerActivity.cpp")
        self.assertIn("session.expired(now)", source)


class LoanTimeSyncLeavesTheRadioOff(unittest.TestCase):
    """A cancelled or failed loan-time sync used to leave Wi-Fi on (the restart that normally cleans up is skipped
    on the PaperDIY), against SPEC R2."""

    body = read("src/activities/reader/EpubReaderActivity.cpp").split("void EpubReaderActivity::beginLoanTimeSync()", 1)[1].split(
        "\n}\n", 1
    )[0]

    def test_a_cancel_turns_the_radio_off_before_leaving(self):
        cancel = self.body.split("result.isCancelled", 1)[1].split("return;", 1)[0]
        self.assertIn("WiFi.mode(WIFI_OFF);", cancel)

    def test_a_failed_sync_turns_the_radio_off_before_the_retry_popup(self):
        failed = self.body.split("if (!synced) {", 1)[1].split("loadFailurePopup", 1)[0]
        self.assertIn("WiFi.mode(WIFI_OFF);", failed)


class UpdateRefusesOnALowBattery(unittest.TestCase):
    """Writing an image takes minutes of Wi-Fi and flash writes: a flat battery must not start it. The rule is
    host tested (UpdatePolicyTest); this guards that the install step still asks it, before it downloads anything."""

    body = read("src/activities/settings/OtaUpdateActivity.cpp").split("void OtaUpdateActivity::runUpdateInstall()", 1)[1].split(
        "\n}\n", 1
    )[0]

    def test_the_install_asks_the_policy_before_it_downloads(self):
        self.assertIn("update_policy::canInstall(", self.body)
        self.assertLess(self.body.index("update_policy::canInstall("), self.body.index("installUpdate("))

    def test_a_refusal_stops_the_install(self):
        refusal = self.body.split("Verdict::BatteryTooLow", 1)[1].split("installUpdate(", 1)[0]
        self.assertIn("return;", refusal)
        self.assertIn("state = FAILED", refusal)

    def test_usb_power_is_passed_to_the_policy(self):
        self.assertIn("gpio.isUsbConnected()", self.body.split("installUpdate(", 1)[0])


class SdUpdateRefusesOnALowBattery(unittest.TestCase):
    """The SD-card update writes the same flash as the network one, so it needs the same battery rule (SPEC R4:
    "Updates are refused on low battery unless USB power is present")."""

    body = read("src/activities/settings/SdFirmwareUpdateActivity.cpp").split(
        "void SdFirmwareUpdateActivity::performUpdate()", 1
    )[1].split("\n}\n", 1)[0]

    def test_it_asks_the_policy_before_it_writes(self):
        self.assertIn("update_policy::canInstall(", self.body)
        self.assertLess(self.body.index("update_policy::canInstall("), self.body.index("flashFromSdPath("))

    def test_a_refusal_fails_with_the_battery_message_and_does_not_write(self):
        refusal = self.body.split("Verdict::BatteryTooLow", 1)[1].split("flashFromSdPath(", 1)[0]
        self.assertIn("STR_UPDATE_BATTERY_LOW", refusal)
        self.assertIn("state = State::FAILED", refusal)
        self.assertIn("return;", refusal)

    def test_usb_power_is_passed_to_the_policy(self):
        self.assertIn("gpio.isUsbConnected()", self.body.split("flashFromSdPath(", 1)[0])


class DeadPanelDoesNotHang(unittest.TestCase):
    """If the panel supply cannot be switched on, LovyanGFX ignores the failed bus init and a later refresh waits
    for a completion that never comes. The driver must skip every draw instead (a source guard: the LovyanGFX
    driver cannot be built for the host)."""

    text = read("freeink-sdk/libs/display/FreeInkDisplay/src/driver/LgfxEpdDriver.cpp")

    def test_a_failed_prepare_marks_the_panel_unusable(self):
        init = self.text.split("bool init() override {", 1)[1].split("\n  }\n", 1)[0]
        self.assertIn("g_panelUsable = false;", init)
        self.assertLess(init.index("g_panelUsable = false;"), init.index("lgfx::Bus_EPD::init()"))

    def test_every_draw_path_checks_it(self):
        push = self.text.split("void pushCanvas(", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("!g_panelUsable", push)
        clean = self.text.split("void normalizeForCleanBank()", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("!g_panelUsable", clean)

    def test_sleep_is_not_sent_to_a_bus_that_never_started(self):
        sleeps = [line for line in self.text.splitlines() if "g_dev.sleep()" in line]
        self.assertTrue(sleeps)
        for line in sleeps:
            self.assertIn("g_panelUsable", line)


class UpdateTellsWhyItWasRefused(unittest.TestCase):
    """A size or hash refusal must not look like a network error."""

    text = read("src/activities/settings/OtaUpdateActivity.cpp")

    def test_the_integrity_error_has_its_own_detail_line(self):
        helper = self.text.split("static const char* failureDetail(", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("case OtaUpdater::INTEGRITY_ERROR:", helper)
        self.assertIn("STR_UPDATE_DOES_NOT_MATCH", helper)
        self.assertRegex(read("lib/I18n/translations/english.yaml"), r"(?m)^STR_UPDATE_DOES_NOT_MATCH: ")

    def test_the_failed_screen_uses_the_helper(self):
        self.assertIn("failedDetail = failureDetail(res);", self.text)


class UpdatePathsRefuseUntaggedImages(unittest.TestCase):
    """Guards for glue the host cannot run: both install paths must act on the scanner's verdict."""

    def test_the_network_update_checks_the_verdict_before_it_commits(self):
        ota = read("src/network/OtaUpdater.cpp")
        verdict = ota.index("tagScanner.verdictAfter(")
        self.assertLess(verdict, ota.index("esp_ota_end("))
        self.assertLess(verdict, ota.index("esp_ota_set_boot_partition("))
        self.assertIn("Verdict::Accept", ota)

    def test_the_sd_update_checks_the_verdict_too(self):
        flasher = read("src/network/FirmwareFlasher.cpp")
        self.assertIn("tagScanner.verdict()", flasher)
        self.assertIn("Verdict::Accept", flasher)


class StatusLed(unittest.TestCase):
    def test_the_level_is_given_to_the_hal_every_frame(self):
        # HalGPIO remembers the level and retries a failed write, so the caller must not
        # cache it too: a cached level would hide the retry for ever.
        runtime = read("src/PaperDiyControlsRuntime.cpp")
        self.assertIn("gpio.setStatusLed(out.ledOn);", runtime)
        self.assertNotIn("ledLevel", runtime)

    def test_the_hal_writes_the_led_through_the_tested_writer(self):
        # The change-only write and the slow retry are StatusLedWriter's job (host tested in
        # test/paperdiy_controls/StatusLedWriterTest.cpp); the HAL must go through it and add no state of its own.
        hal = read("lib/hal/HalGPIO.cpp")
        body = hal.split("bool HalGPIO::setStatusLed", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("statusLed.set(on, millis(),", body)
        self.assertIn("freeink::paperdiy::setStatusLed(level)", body)
        self.assertNotIn("static ", body)

    def test_the_led_goes_out_before_the_power_is_cut(self):
        power = read("lib/hal/HalPowerManager.cpp")
        body = power.split("void HalPowerManager::startDeepSleep(", 1)[1]
        led = body.index("setStatusLed(false)")
        shutdown = body.index("requestPm1Shutdown();")
        self.assertLess(led, shutdown)

    def test_the_sequencer_is_a_firmware_header(self):
        self.assertTrue((ROOT / "src/util/LedSequencer.h").is_file())
        self.assertNotIn("InputManager/include", read("platformio.simulator.ini"))


class RadioStaysOffUntilTheBatteryQuestionIsAnswered(unittest.TestCase):
    """startWifiSelectionForResult asks first when the battery is low. Nothing may turn the radio on before it."""

    def test_update_and_font_screens_do_not_start_wifi_before_the_selection(self):
        for path, enter in (
            ("src/activities/settings/OtaUpdateActivity.cpp", "void OtaUpdateActivity::onEnter()"),
            ("src/activities/settings/FontDownloadActivity.cpp", "void FontDownloadActivity::onEnter()"),
        ):
            with self.subTest(path=path):
                body = read(path).split(enter, 1)[1].split("\n}\n", 1)[0]
                self.assertIn("startWifiSelectionForResult(", body)
                before = body.split("startWifiSelectionForResult(", 1)[0]
                self.assertNotIn("WiFi.mode(", before)
                self.assertNotIn("WiFi.begin(", before)


class SessionActivityStartsAtTheSessionStart(unittest.TestCase):
    """SyncSession compares times with a wrap-safe signed difference. A last-activity time of 0 that never gets
    set looks newer than a session started after 2^31 ms of uptime, and would end that session at once."""

    def test_the_server_marks_activity_when_it_starts(self):
        text = read("src/network/CrossPointWebServer.cpp")
        body = text.split("void CrossPointWebServer::begin(GfxRenderer& renderer) {", 1)[1].split("\n}\n", 1)[0]
        # At the function's own indentation: the middleware lambdas above call it too, at a deeper one.
        self.assertIn("\n  noteActivity();", body.split("server->begin();", 1)[0])


class LockAlsoStopsTheBluetoothRemote(unittest.TestCase):
    """SPEC R6: a locked device ignores its keys and the screen does not change. The mask lives in HalGPIO, which
    a Bluetooth remote never goes through, so the page turner's delivery must look at the lock itself."""

    def test_remote_actions_are_not_delivered_while_the_input_is_masked(self):
        body = read("src/main.cpp").split("bool deliver(const bleturner::Action action) {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("gpio.isInputMasked()", body)
        self.assertLess(body.index("gpio.isInputMasked()"), body.index("switch (action)"))

    def test_the_hal_exposes_the_mask(self):
        self.assertIn("bool isInputMasked() const", read("lib/hal/HalGPIO.h"))


if __name__ == "__main__":
    unittest.main()
