"""Check that every PM1 transfer on the PaperDIY holds the I2C bus lock.

Why a source check: arduino-esp32 3.3.11 Wire locks only setup calls (Wire.cpp: setPins, begin,
setBufferSize), not the beginTransmission, write, endTransmission sequence. The main loop polls
the power button through the PM1 while the render task can read the battery through the same
bus, so a transfer must not be interleaved with another. The lock itself is a FreeRTOS mutex that
the host cannot exercise, so this reads the sources to make sure it is not dropped.

Run: python3 test/test_paperdiy_bus_safety.py
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE = ROOT / "freeink-sdk" / "libs" / "hardware" / "BoardConfig" / "include"


def functions(text):
    """(name, body) of each top-level inline function, found by brace matching."""
    found = []
    for match in re.finditer(r"^inline [^\n(]*?(\w+)\([^)]*\)[^{;\n]*\{", text, re.MULTILINE):
        depth, index = 1, match.end()
        while depth and index < len(text):
            depth += {"{": 1, "}": -1}.get(text[index], 0)
            index += 1
        found.append((match.group(1), text[match.end() : index]))
    return found


class M5Pm1TransfersTakeTheBusLock(unittest.TestCase):
    text = (INCLUDE / "M5Pm1.h").read_text(encoding="utf-8")

    def test_every_function_that_touches_the_wire_takes_the_lock(self):
        touching = [(n, b) for n, b in functions(self.text) if "Wire." in b]
        self.assertGreaterEqual(len(touching), 4, "the parser should find the transfer helpers")
        for name, body in touching:
            with self.subTest(function=name):
                self.assertIn("I2cBusLock", body)

    def test_a_read_modify_write_is_one_locked_unit(self):
        by_name = dict(functions(self.text))
        for name in ("updateReg", "updateRegChecked"):
            with self.subTest(function=name):
                self.assertIn("I2cBusLock", by_name[name])


class TheLockIsOnForThePaperDiy(unittest.TestCase):
    def test_the_lock_is_compiled_in_for_this_board(self):
        text = (INCLUDE / "I2cBusLock.h").read_text(encoding="utf-8")
        condition = re.findall(r"^#if defined\(ESP_PLATFORM\).*$", text, re.MULTILINE)
        self.assertTrue(condition)
        for line in condition:
            self.assertIn("FREEINK_DEVICE_PAPERDIY", line)

    def test_bring_up_turns_it_on_before_a_second_task_exists(self):
        text = (INCLUDE / "PaperDiyBoard.h").read_text(encoding="utf-8")
        self.assertIn("enableI2cBusLock()", text.split("inline bool ensureBooted()", 1)[1])

    def test_bring_up_itself_is_one_locked_unit(self):
        # ensureBooted() is called by the main task (power button, LED) and by the render task (battery reads), and
        # its state (what is done, the one-time LED clear, the log schedule) is plain data. The lock is recursive,
        # so taking it around the whole function is safe.
        text = (INCLUDE / "PaperDiyBoard.h").read_text(encoding="utf-8")
        body = text.split("inline bool ensureBooted() {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("const I2cBusLock lock;", body)
        self.assertLess(body.index("const I2cBusLock lock;"), body.index("bringUpState()"))


if __name__ == "__main__":
    unittest.main()
