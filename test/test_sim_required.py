"""Tests for test/sim_required.py: a missing simulator must fail in CI, not skip silently.

Run: python3 test/test_sim_required.py
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_required  # noqa: E402


class Dummy(unittest.TestCase):
    def test_it_runs(self):
        pass


class SkipOnlyOutsideCi(unittest.TestCase):
    def decorated(self, binary):
        return sim_required.skip_unless_built(binary, "build it first")(type("T", (Dummy,), {}))

    def test_a_missing_binary_skips_on_a_developer_machine(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("REQUIRE_SIM", None)
            cls = self.decorated(Path(tempfile.gettempdir()) / "no-such-simulator-binary")
            self.assertTrue(getattr(cls, "__unittest_skip__", False))

    def test_a_missing_binary_does_not_skip_in_ci(self):
        with mock.patch.dict(os.environ, {"REQUIRE_SIM": "1"}):
            cls = self.decorated(Path(tempfile.gettempdir()) / "no-such-simulator-binary")
            self.assertFalse(getattr(cls, "__unittest_skip__", False))

    def test_a_present_binary_never_skips(self):
        with tempfile.NamedTemporaryFile() as binary:
            for value in ("1", ""):
                with mock.patch.dict(os.environ, {"REQUIRE_SIM": value}):
                    self.assertFalse(getattr(self.decorated(Path(binary.name)), "__unittest_skip__", False))


class TheEndToEndFilesUseIt(unittest.TestCase):
    def test_no_file_skips_silently_on_its_own(self):
        for name in ("paperdiy_controls_e2e", "paperdiy_orientation_e2e", "sync_session_e2e", "low_battery_sync_e2e",
                     "web_settings_e2e", "web_layout_e2e", "ws_upload_e2e"):
            with self.subTest(file=name):
                text = (Path(__file__).resolve().parent / f"{name}.py").read_text()
                self.assertIn("skip_unless_built", text)
                self.assertNotIn("skipUnless(binary_path()", text)
                self.assertNotIn(".binary_path().is_file()", text)


if __name__ == "__main__":
    unittest.main()
