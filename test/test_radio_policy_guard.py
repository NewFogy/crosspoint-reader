"""Guard for the PaperDIY radio rule: Wi-Fi comes on only inside a screen the owner opened (SPEC-draft.md, R2).

The rule itself is tested where it can be (NetworkPolicy, SyncSession, the end-to-end tests). What can quietly break
is a new line of code that turns the radio on from somewhere nobody looked at. So every place that calls
`WiFi.begin(` or `WiFi.mode(WIFI_STA|WIFI_AP)` is listed here. Adding a new one means adding it to the list on
purpose, with the reason, and checking that it is reachable only from a screen the owner opened.

Run: python3 test/test_radio_policy_guard.py
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CALL = re.compile(
    r"WiFi\.begin\(|WiFi\.mode\(WIFI_(?:STA|AP)|WiFi\.softAP\(|WiFi\.reconnect\(|WiFi\.scanNetworks\(|"
    r"esp_wifi_start\(|esp_wifi_init\("
)
WIFI_ON = re.compile(r"WiFi\.begin\(|WiFi\.mode\(")

# file -> why it may turn the radio on (each is reachable only from a screen the owner opened, unless it says otherwise)
ALLOWED = {
    "src/activities/network/CrossPointWebServerActivity.cpp": "File Transfer: the owner opened it (hotspot or join)",
    "src/activities/network/WifiSelectionActivity.cpp": "the Wi-Fi list: the owner opened a screen that needs the network",
    "src/activities/settings/FontDownloadActivity.cpp": "font download screen",
    "src/activities/settings/OtaUpdateActivity.cpp": "update screen",
    "freeink-sdk/libs/network/NearbyTransfer/src/NearbyTransfer.cpp": "an SDK library this firmware does not use "
    "(test_nothing_uses_the_nearby_transfer_library keeps it that way)",
    "src/main.cpp": "the sleep-time join (compiled out of the paperdiy builds by CROSSPOINT_NO_BACKGROUND_NETWORK) "
    "and the silent restart into Join Network",
}


def callers():
    found = {}
    for folder in ("src", "lib", "freeink-sdk/libs"):
        for path in (ROOT / folder).rglob("*"):
            if path.suffix not in (".cpp", ".h") or ".generated" in path.name:
                continue
            count = len(CALL.findall(path.read_text(encoding="utf-8", errors="replace")))
            if count:
                found[str(path.relative_to(ROOT))] = count
    return found


class RadioStaysUnderTheOwnersControl(unittest.TestCase):
    def test_only_listed_files_turn_the_radio_on(self):
        unexpected = sorted(set(callers()) - set(ALLOWED))
        self.assertEqual(unexpected, [], "new code turns Wi-Fi on; list it in ALLOWED with the reason")

    def test_the_list_has_no_stale_entries(self):
        stale = sorted(set(ALLOWED) - set(callers()))
        self.assertEqual(stale, [], "these files no longer turn Wi-Fi on; remove them from ALLOWED")

    def test_nothing_uses_the_nearby_transfer_library(self):
        # It switches Wi-Fi on by itself; it is allowed above only because no code of ours reaches it.
        users = []
        for folder in ("src", "lib"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix in (".cpp", ".h") and "NearbyTransfer" in path.read_text(encoding="utf-8", errors="replace"):
                    users.append(str(path.relative_to(ROOT)))
        self.assertEqual(users, [])

    def test_the_serial_test_hooks_are_not_in_a_paperdiy_build(self):
        # CROSSPOINT_SERIAL_TEST_HOOKS adds a serial command that starts Wi-Fi (src/main.cpp, CMD:WIFI).
        policy = (ROOT / "platformio.ini").read_text(encoding="utf-8")
        for env in re.findall(r"^\[env:(paperdiy[\w-]*)\]", policy, re.MULTILINE):
            section = policy.split(f"[env:{env}]", 1)[1].split("\n[", 1)[0]
            self.assertNotIn("CROSSPOINT_SERIAL_TEST_HOOKS", section, env)

    def test_the_sleep_time_join_asks_the_policy_first(self):
        main = (ROOT / "src/main.cpp").read_text(encoding="utf-8")
        body = main.split("static bool joinWifiForSleep(", 1)[1].split("\n}\n", 1)[0]
        policy = body.index("network_policy::backgroundNetworkAllowed()")
        for call in CALL.finditer(body):
            self.assertLess(policy, call.start(), "the policy check must come before any call that starts the radio")

    def test_every_paperdiy_env_compiles_the_background_join_out(self):
        text = (ROOT / "platformio.ini").read_text(encoding="utf-8")
        self.assertIn("-DCROSSPOINT_NO_BACKGROUND_NETWORK=1", text.split("[paperdiy_policy]", 1)[1].split("\n[", 1)[0])


class WebServerStaysSameOrigin(unittest.TestCase):
    """The cross-origin switch must be the only way the web server turns CORS on (SPEC-draft.md, R2)."""

    def setUp(self):
        self.server = (ROOT / "src/network/CrossPointWebServer.cpp").read_text(encoding="utf-8")

    def test_cors_headers_are_only_enabled_behind_the_policy(self):
        for call in re.finditer(r"enableCORS\(", self.server):
            before = self.server[max(0, call.start() - 120) : call.start()]
            self.assertIn("cors_policy::allowCrossOrigin()", before)

    def test_the_preflight_answer_is_only_given_behind_the_policy(self):
        body = self.server.split("void CrossPointWebServer::handleNotFound() const {", 1)[1].split("\n}\n", 1)[0]
        options = body.index("HTTP_OPTIONS")
        self.assertIn("cors_policy::allowCrossOrigin()", body[max(0, options - 80) : options + 80])


class BluetoothStaysUnderTheOwnersControl(unittest.TestCase):
    """The Bluetooth page turner is an owner feature, off until the owner turns it on (docs/paperdiy.md)."""

    def test_only_the_page_turner_module_starts_the_bluetooth_radio(self):
        # The SDK's BleKeyboardHost is the one thing that brings the stack up; the module is its only user.
        users = set()
        for folder in ("src", "lib"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix not in (".cpp", ".h") or "test" in path.parts:
                    continue
                if re.search(r"BleKeyboardHost::getInstance|NimBLEDevice::init|nimble_port_init", path.read_text(errors="replace")):
                    users.add(path.relative_to(ROOT).as_posix())
        self.assertEqual(users, {"lib/BlePageTurner/src/SdkRadio.cpp"})

    def test_the_page_turner_is_off_in_a_fresh_settings_file(self):
        header = (ROOT / "lib/BlePageTurner/include/BlePageTurner.h").read_text(encoding="utf-8")
        config = header.split("struct Config {", 1)[1].split("};", 1)[0]
        self.assertIn("uint8_t enabled = 0;", config)

    def test_sleep_stops_the_radio_before_anything_else_in_the_sleep_path(self):
        main = (ROOT / "src/main.cpp").read_text(encoding="utf-8")
        body = main.split("bleturner::beforeSleep(", 1)
        self.assertEqual(len(body), 2, "beforeSleep must be called once in main.cpp")
        before, after = body
        self.assertNotRegex(before.rsplit("deepSleepInProgress = true;", 1)[-1], WIFI_ON)
        self.assertIn("deliverSleepPluginEvents(bluetoothStopped)", after)

    def test_the_owner_guide_says_it_is_off_until_turned_on(self):
        docs = (ROOT / "docs/paperdiy.md").read_text(encoding="utf-8")
        self.assertRegex(docs, r"(?s)Bluetooth page turner.{0,200}off until")


if __name__ == "__main__":
    unittest.main()
