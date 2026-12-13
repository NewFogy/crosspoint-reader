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
CALL = re.compile(r"WiFi\.begin\(|WiFi\.mode\(WIFI_(?:STA|AP)")

# file -> why it may turn the radio on
ALLOWED = {
    "src/activities/network/CrossPointWebServerActivity.cpp": "File Transfer: the owner opened it (hotspot or join)",
    "src/activities/network/WifiSelectionActivity.cpp": "the Wi-Fi list: the owner opened a screen that needs the network",
    "src/activities/settings/FontDownloadActivity.cpp": "font download screen",
    "src/activities/settings/OtaUpdateActivity.cpp": "update screen",
    "src/main.cpp": "the sleep-time join (compiled out of the paperdiy builds by CROSSPOINT_NO_BACKGROUND_NETWORK) "
    "and the silent restart into Join Network",
}


def callers():
    found = {}
    for folder in ("src", "lib"):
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

    def test_the_sleep_time_join_asks_the_policy_first(self):
        main = (ROOT / "src/main.cpp").read_text(encoding="utf-8")
        body = main.split("static bool joinWifiForSleep(", 1)[1].split("\n}\n", 1)[0]
        policy = body.index("network_policy::backgroundNetworkAllowed()")
        for call in CALL.finditer(body):
            self.assertLess(policy, call.start(), "the policy check must come before any call that starts the radio")

    def test_every_paperdiy_env_compiles_the_background_join_out(self):
        text = (ROOT / "platformio.ini").read_text(encoding="utf-8")
        self.assertIn("-DCROSSPOINT_NO_BACKGROUND_NETWORK=1", text.split("[paperdiy_policy]", 1)[1].split("\n[", 1)[0])


if __name__ == "__main__":
    unittest.main()
