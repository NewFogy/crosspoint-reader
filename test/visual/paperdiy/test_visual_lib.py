"""Tests for the screenshot harness (visual_lib.py). No simulator build needed.

Run: python3 -m unittest discover -s test/visual/paperdiy -p 'test_*.py'  (needs Pillow)
"""

import os
import stat
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import visual_lib  # noqa: E402


def solid(size=(20, 10), colour=(255, 255, 255)):
    return Image.new("RGB", size, colour)


class BuildEpubTest(unittest.TestCase):
    def test_book_is_identical_every_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.epub", Path(tmp) / "b.epub"
            visual_lib.build_epub(a)
            visual_lib.build_epub(b)
            self.assertEqual(a.read_bytes(), b.read_bytes())

    def test_mimetype_comes_first_and_is_stored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.epub"
            visual_lib.build_epub(path)
            with zipfile.ZipFile(path) as archive:
                first = archive.infolist()[0]
                self.assertEqual(first.filename, "mimetype")
                self.assertEqual(first.compress_type, zipfile.ZIP_STORED)
                self.assertEqual(archive.testzip(), None)
                self.assertIn("OEBPS/content.opf", archive.namelist())


class CompileScriptTest(unittest.TestCase):
    def test_ends_with_quit(self):
        script = visual_lib.compile_script([("wait", "Entering activity: Home")], "/out")
        self.assertTrue(script.endswith(":QUIT"))

    def test_times_restart_after_each_wait(self):
        steps = [("wait", "A"), ("key", "ENTER"), ("wait", "B"), ("key", "DOWN")]
        parts = visual_lib.compile_script(steps, "/out").split(";")
        self.assertEqual(parts[0], "0:WAIT:A")
        self.assertEqual(parts[1], f"{visual_lib.SETTLE_MS}:ENTER")
        self.assertEqual(parts[2], f"{2 * visual_lib.SETTLE_MS}:WAIT:B")
        self.assertEqual(parts[3], f"{visual_lib.SETTLE_MS}:DOWN")

    def test_screenshot_paths_are_absolute(self):
        script = visual_lib.compile_script([("shot", "one")], "/tmp/out")
        self.assertIn(":SHOT:/tmp/out/one.bmp", script)

    def test_unknown_step_is_rejected(self):
        with self.assertRaises(ValueError):
            visual_lib.compile_script([("jump", "x")], "/out")

    def test_no_script_contains_a_semicolon_in_a_pattern(self):
        for name, steps in visual_lib.SESSIONS.items():
            for kind, value in steps:
                with self.subTest(session=name, step=value):
                    if kind == "wait":
                        self.assertNotIn(";", value)

    def test_the_low_battery_popup_has_a_session_on_battery_power(self):
        self.assertIn("lowbattery", visual_lib.SESSIONS)
        env = visual_lib.SESSION_ENV["lowbattery"]
        self.assertEqual(env["CROSSPOINT_SIM_BATTERY"], "15")
        self.assertEqual(env["CROSSPOINT_SIM_USB"], "0")
        self.assertIn("10-low-battery-popup", visual_lib.shots_in(visual_lib.SESSIONS["lowbattery"]))

    def test_every_session_env_belongs_to_a_session(self):
        self.assertTrue(set(visual_lib.SESSION_ENV) <= set(visual_lib.SESSIONS))

    def test_every_shot_name_is_unique(self):
        names = [n for steps in visual_lib.SESSIONS.values() for n in visual_lib.shots_in(steps)]
        self.assertEqual(len(names), len(set(names)))


class CompareTest(unittest.TestCase):
    def test_identical_images_match(self):
        ok, message, diff = visual_lib.compare(solid(), solid())
        self.assertTrue(ok)
        self.assertIsNone(diff)
        self.assertIn("0 differing", message)

    def test_one_pixel_fails_by_default(self):
        changed = solid()
        changed.putpixel((3, 4), (0, 0, 0))
        ok, message, diff = visual_lib.compare(changed, solid())
        self.assertFalse(ok)
        self.assertIn("1 differing", message)
        self.assertEqual(diff.size, (20, 10))

    def test_diff_marks_the_changed_pixel_in_red(self):
        changed = solid()
        changed.putpixel((3, 4), (0, 0, 0))
        _, _, diff = visual_lib.compare(changed, solid())
        self.assertEqual(diff.getpixel((3, 4)), (255, 0, 0))
        self.assertNotEqual(diff.getpixel((0, 0)), (255, 0, 0))

    def test_tolerance_allows_small_differences(self):
        changed = solid()
        for x in range(5):
            changed.putpixel((x, 0), (0, 0, 0))
        self.assertTrue(visual_lib.compare(changed, solid(), max_diff_pixels=5)[0])
        self.assertFalse(visual_lib.compare(changed, solid(), max_diff_pixels=4)[0])

    def test_size_mismatch_fails_without_a_diff(self):
        ok, message, diff = visual_lib.compare(solid((20, 10)), solid((10, 20)))
        self.assertFalse(ok)
        self.assertIsNone(diff)
        self.assertIn("size", message)

    def test_a_faint_difference_still_counts(self):
        changed = solid()
        changed.putpixel((0, 0), (254, 255, 255))
        self.assertFalse(visual_lib.compare(changed, solid())[0])


FAKE_SIMULATOR = textwrap.dedent(
    """\
    #!{python}
    import os, re, sys
    from PIL import Image
    script = os.environ["CROSSPOINT_SIM_INPUT_SCRIPT"]
    sd = os.environ["CROSSPOINT_SIM_SD"]
    mode = os.environ.get("FAKE_MODE", "ok")
    assert os.environ["SDL_VIDEODRIVER"] == "dummy"
    assert os.environ["CROSSPOINT_SIM_SCREEN_TEXT"] == "1"
    assert os.path.isfile(os.path.join(sd, "books", "morning-train.epub"))
    assert os.path.realpath(os.getcwd()) == os.path.realpath(sd)
    print("fake simulator started")
    print("battery=" + os.environ.get("CROSSPOINT_SIM_BATTERY", "-"))
    if mode == "fail":
        sys.exit(3)
    for match in re.finditer(r"SHOT:([^;]+)", script):
        if mode == "skip-shots":
            break
        Image.new("RGB", (4, 4), "white").save(match.group(1), format="BMP")
    """
)


class RunSessionTest(unittest.TestCase):
    def make_binary(self, tmp):
        path = Path(tmp) / "fake-sim"
        path.write_text(FAKE_SIMULATOR.format(python=sys.executable))
        path.chmod(path.stat().st_mode | stat.S_IEXEC)
        return path

    def steps(self):
        return [("wait", "Entering activity: Home"), ("shot", "one"), ("key", "ENTER"), ("shot", "two")]

    def test_returns_every_screenshot_in_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            shots = visual_lib.run_session(self.make_binary(tmp), self.steps(), Path(tmp) / "out")
            self.assertEqual([s.name for s in shots], ["one.bmp", "two.bmp"])
            self.assertTrue(all(s.is_file() for s in shots))
            self.assertIn("fake simulator started", (Path(tmp) / "out" / "simulator.log").read_text())

    def test_extra_environment_reaches_the_simulator(self):
        with tempfile.TemporaryDirectory() as tmp:
            visual_lib.run_session(
                self.make_binary(tmp), self.steps(), Path(tmp) / "out", extra_env={"CROSSPOINT_SIM_BATTERY": "15"}
            )
            self.assertIn("battery=15", (Path(tmp) / "out" / "simulator.log").read_text())

    def test_without_extra_environment_the_battery_is_not_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            visual_lib.run_session(self.make_binary(tmp), self.steps(), Path(tmp) / "out")
            self.assertIn("battery=-", (Path(tmp) / "out" / "simulator.log").read_text())

    def test_a_relative_binary_path_still_works(self):
        # CI passes .pio/build/<env>/program. The simulator is started in another folder.
        with tempfile.TemporaryDirectory() as tmp:
            self.make_binary(tmp)
            previous = os.getcwd()
            os.chdir(tmp)
            self.addCleanup(os.chdir, previous)
            shots = visual_lib.run_session("fake-sim", self.steps(), Path(tmp) / "out")
            self.assertEqual([s.name for s in shots], ["one.bmp", "two.bmp"])

    def test_a_relative_output_folder_still_works(self):
        # CI passes --artifacts visual-artifacts. The simulator writes shots from another folder.
        with tempfile.TemporaryDirectory() as tmp:
            binary = self.make_binary(tmp)
            previous = os.getcwd()
            os.chdir(tmp)
            self.addCleanup(os.chdir, previous)
            shots = visual_lib.run_session(binary, self.steps(), "relative-out")
            self.assertEqual([s.name for s in shots], ["one.bmp", "two.bmp"])
            self.assertTrue(all(s.is_file() for s in shots))

    def test_nonzero_exit_is_an_error_that_names_the_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = self.make_binary(tmp)
            os.environ["FAKE_MODE"] = "fail"
            self.addCleanup(os.environ.pop, "FAKE_MODE", None)
            with self.assertRaisesRegex(RuntimeError, "exited with 3"):
                visual_lib.run_session(binary, self.steps(), Path(tmp) / "out")

    def test_missing_screenshots_are_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = self.make_binary(tmp)
            os.environ["FAKE_MODE"] = "skip-shots"
            self.addCleanup(os.environ.pop, "FAKE_MODE", None)
            with self.assertRaisesRegex(RuntimeError, "missing screenshots"):
                visual_lib.run_session(binary, self.steps(), Path(tmp) / "out")


if __name__ == "__main__":
    unittest.main()
