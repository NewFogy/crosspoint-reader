"""Tests for scripts/quality/sync_quality_tools.py: the SDK and simulator copies of the quality scripts are made
from the firmware repository's, so they cannot drift apart.

Run: python3 -m unittest discover -s test/quality_guards -p 'test_*.py'
"""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "quality"))

import sync_quality_tools  # noqa: E402


def make_targets(folder):
    sdk = Path(folder) / "sdk"
    sim = Path(folder) / "sim"
    (sdk / "tools" / "quality").mkdir(parents=True)
    (sim / "tools" / "quality").mkdir(parents=True)
    return sdk, sim


class SyncTest(unittest.TestCase):
    def test_a_sync_writes_every_shared_script_to_both_copies(self):
        with tempfile.TemporaryDirectory() as folder:
            sdk, sim = make_targets(folder)
            self.assertEqual(sync_quality_tools.main(["--sdk", str(sdk), "--sim", str(sim)]), 0)
            for target in (sdk, sim):
                for name in ("attribution_rules.py", "check_commit_msg.py", "check_no_ai_markers.py"):
                    self.assertTrue((target / "tools" / "quality" / name).is_file(), name)
            # the complexity gate is the SDK's only
            self.assertTrue((sdk / "tools" / "quality" / "check_complexity.py").is_file())
            self.assertFalse((sim / "tools" / "quality" / "check_complexity.py").exists())

    def test_each_copy_skips_its_own_scripts_folder_only(self):
        with tempfile.TemporaryDirectory() as folder:
            sdk, sim = make_targets(folder)
            sync_quality_tools.main(["--sdk", str(sdk), "--sim", str(sim)])
            for target in (sdk, sim):
                text = (target / "tools" / "quality" / "check_no_ai_markers.py").read_text()
                self.assertIn('SKIP_PREFIXES = ("licenses/", "tools/quality/")', text)
                self.assertNotIn("scripts/quality/", text)

    def test_the_other_scripts_are_copied_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            sdk, sim = make_targets(folder)
            sync_quality_tools.main(["--sdk", str(sdk), "--sim", str(sim)])
            for name in ("attribution_rules.py", "check_commit_msg.py"):
                self.assertEqual((sdk / "tools/quality" / name).read_bytes(), (ROOT / "scripts/quality" / name).read_bytes())

    def test_check_passes_after_a_sync_and_fails_on_drift(self):
        with tempfile.TemporaryDirectory() as folder:
            sdk, sim = make_targets(folder)
            sync_quality_tools.main(["--sdk", str(sdk), "--sim", str(sim)])
            self.assertEqual(sync_quality_tools.main(["--check", "--sdk", str(sdk), "--sim", str(sim)]), 0)
            drifted = sim / "tools" / "quality" / "check_commit_msg.py"
            drifted.write_text(drifted.read_text() + "\n# local edit\n")
            self.assertEqual(sync_quality_tools.main(["--check", "--sdk", str(sdk), "--sim", str(sim)]), 1)

    def test_check_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            sdk, sim = make_targets(folder)
            sync_quality_tools.main(["--check", "--sdk", str(sdk), "--sim", str(sim)])
            self.assertEqual(list((sdk / "tools" / "quality").iterdir()), [])

    def test_a_missing_target_folder_is_an_error(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotEqual(sync_quality_tools.main(["--sdk", str(Path(folder) / "nope")]), 0)

    def test_the_sdk_in_this_checkout_is_in_step(self):
        sdk = ROOT / "freeink-sdk"
        if not (sdk / "tools" / "quality").is_dir():
            self.skipTest("SDK submodule not checked out")
        self.assertEqual(sync_quality_tools.main(["--check", "--sdk", str(sdk)]), 0)


if __name__ == "__main__":
    unittest.main()
