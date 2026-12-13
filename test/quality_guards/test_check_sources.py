"""Tests for scripts/quality/check_sources.py, the guard that every hardware constant
names where it comes from (docs: freeink-sdk/docs/m5stack-paperdiy-support.md, Sources).

Run: python3 -m unittest discover -s test/quality_guards -p 'test_*.py'
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "quality"))

import check_sources  # noqa: E402


def missing(text):
    return [number for number, _ in check_sources.find_untagged(text.splitlines())]


class FindUntaggedTest(unittest.TestCase):
    def test_a_constant_with_no_tag_is_reported(self):
        self.assertEqual(missing("constexpr uint8_t REG_PWR_CFG = 0x06;"), [1])

    def test_a_tag_on_the_same_line_is_enough(self):
        self.assertEqual(missing("constexpr uint8_t REG_PWR_CFG = 0x06;  // Source: M5Unified M5PM1_Class.inl:21"), [])

    def test_a_comment_block_above_covers_the_group_below_it(self):
        text = "\n".join(
            [
                "// Source: M5PM1 datasheet, register map",
                "constexpr uint8_t REG_A = 0x01;",
                "constexpr uint8_t REG_B = 0x02;",
            ]
        )
        self.assertEqual(missing(text), [])

    def test_a_blank_line_ends_the_group(self):
        text = "\n".join(
            [
                "// Source: M5PM1 datasheet",
                "constexpr uint8_t REG_A = 0x01;",
                "",
                "constexpr uint8_t REG_B = 0x02;",
            ]
        )
        self.assertEqual(missing(text), [4])

    def test_preprocessor_lines_and_comments_do_not_end_a_group(self):
        text = "\n".join(
            [
                "// UNSOURCED: schematic page with the LED",
                "#ifndef FOO",
                "// more words",
                "constexpr int LED_PIN = 4;",
            ]
        )
        self.assertEqual(missing(text), [])

    def test_unsourced_counts_when_it_says_what_would_settle_it(self):
        self.assertEqual(missing("constexpr int KEY_A = 4;  // UNSOURCED: first flash item 3"), [])

    def test_an_empty_tag_does_not_count(self):
        self.assertEqual(missing("constexpr int KEY_A = 4;  // UNSOURCED:"), [1])
        self.assertEqual(missing("constexpr int KEY_A = 4;  // Source:   "), [1])

    def test_a_tag_in_an_unrelated_earlier_group_does_not_count(self):
        text = "\n".join(
            [
                "// Source: something",
                "int helper();",
                "constexpr int KEY_A = 4;",
            ]
        )
        self.assertEqual(missing(text), [3])

    def test_pin_defines_are_constants_too(self):
        self.assertEqual(missing("#define PAPERDIY_EP_D0 6"), [1])
        self.assertEqual(missing("// Source: M5GFX\n#define PAPERDIY_EP_D0 6"), [])

    def test_functions_and_lower_case_names_are_not_constants(self):
        text = "\n".join(
            [
                "inline bool readReg(uint8_t reg);",
                "constexpr bool leavesScreenAsItIs() { return true; }",
                "constexpr auto limit = 3;",
                "static constexpr uint8_t kLocal = 1;",
            ]
        )
        self.assertEqual(missing(text), [])


class MainTest(unittest.TestCase):
    def test_a_listed_file_that_does_not_exist_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotEqual(check_sources.main(["--root", folder, "--files", "nope.h"]), 0)

    def test_a_file_with_an_untagged_constant_fails_and_a_tagged_one_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "bad.h").write_text("constexpr int PIN_X = 3;\n")
            (root / "good.h").write_text("constexpr int PIN_X = 3;  // Source: owner spec R6\n")
            self.assertNotEqual(check_sources.main(["--root", folder, "--files", "bad.h"]), 0)
            self.assertEqual(check_sources.main(["--root", folder, "--files", "good.h"]), 0)

    def test_the_real_files_all_name_their_sources(self):
        self.assertEqual(check_sources.main(["--root", str(ROOT)]), 0)


if __name__ == "__main__":
    unittest.main()
