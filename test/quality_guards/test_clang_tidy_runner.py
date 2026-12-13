"""Tests for scripts/quality/run_clang_tidy.py (needs `pip install clang-tidy`).

Run: python3 -m unittest discover -s test/quality_guards -p 'test_*.py'
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "quality" / "run_clang_tidy.py"
sys.path.insert(0, str(ROOT / "scripts" / "quality"))

import run_clang_tidy  # noqa: E402

CLEAN = "int add(int a, int b) { return a + b; }\n"
# bugprone-use-after-move: reading a moved-from vector.
BUGGY = """#include <utility>
#include <vector>
int broken() {
  std::vector<int> a{1, 2, 3};
  std::vector<int> b = std::move(a);
  return static_cast<int>(a.size() + b.size());
}
"""

CONFIG = "Checks: '-*,bugprone-use-after-move'\nWarningsAsErrors: '*'\n"


def tidy_available():
    try:
        run_clang_tidy.find_clang_tidy()
        return True
    except RuntimeError:
        return False


class SelectionTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve()
        (self.repo / "a.cpp").write_text(CLEAN)
        (self.repo / "b.cpp").write_text(CLEAN)
        (self.repo / "c.h").write_text("int x;\n")

    def test_splits_known_and_unknown_sources(self):
        known = {self.repo / "a.cpp"}
        selected, skipped = run_clang_tidy.select(["a.cpp", "b.cpp"], known, self.repo)
        self.assertEqual(selected, [self.repo / "a.cpp"])
        self.assertEqual(skipped, [self.repo / "b.cpp"])

    def test_headers_and_other_files_are_ignored(self):
        selected, skipped = run_clang_tidy.select(["c.h", "notes.md"], set(), self.repo)
        self.assertEqual((selected, skipped), ([], []))

    def test_deleted_files_are_ignored(self):
        selected, skipped = run_clang_tidy.select(["gone.cpp"], set(), self.repo)
        self.assertEqual((selected, skipped), ([], []))

    def test_database_resolves_relative_entries(self):
        build = self.repo / "build"
        build.mkdir()
        (build / "compile_commands.json").write_text(
            json.dumps([{"directory": str(self.repo), "file": "a.cpp", "command": "c++ -c a.cpp"}])
        )
        self.assertEqual(run_clang_tidy.load_database(build), {self.repo / "a.cpp"})

    def test_missing_database_is_an_error(self):
        with self.assertRaises(RuntimeError):
            run_clang_tidy.load_database(self.repo / "nowhere")


@unittest.skipUnless(tidy_available(), "clang-tidy is not installed")
class EndToEndTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name).resolve()
        (self.repo / ".clang-tidy").write_text(CONFIG)
        (self.repo / "clean.cpp").write_text(CLEAN)
        (self.repo / "buggy.cpp").write_text(BUGGY)
        (self.repo / "unlisted.cpp").write_text(BUGGY)
        build = self.repo / "build"
        build.mkdir()
        entries = [
            {"directory": str(self.repo), "file": str(self.repo / name), "command": f"c++ -std=c++17 -c {name}"}
            for name in ("clean.cpp", "buggy.cpp")
        ]
        (build / "compile_commands.json").write_text(json.dumps(entries))

    def run_tool(self, *files):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--repo",
                str(self.repo),
                "--build-dir",
                str(self.repo / "build"),
                "--files",
                *files,
            ],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_clean_file_passes(self):
        result = self.run_tool("clean.cpp")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_bug_fails_the_run(self):
        result = self.run_tool("buggy.cpp")
        self.assertEqual(result.returncode, 1)
        self.assertIn("bugprone-use-after-move", result.stdout + result.stderr)

    def test_file_outside_the_database_is_skipped_not_analysed(self):
        result = self.run_tool("unlisted.cpp")
        self.assertEqual(result.returncode, 0)
        self.assertIn("skipped", result.stdout)

    def test_the_run_says_how_many_files_it_checked_and_how_many_it_could_not(self):
        # A changed file that is not in the host build is not analysed. That is by design (firmware-only code is
        # covered by the compiler's warnings, docs/paperdiy.md, Quality checks), but it must be visible.
        result = self.run_tool("clean.cpp", "unlisted.cpp")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("analysed 1, not in the host build 1", result.stdout)

    def test_the_summary_is_also_printed_when_nothing_could_be_analysed(self):
        result = self.run_tool("unlisted.cpp")
        self.assertIn("analysed 0, not in the host build 1", result.stdout)

    def test_no_changed_sources_is_a_pass(self):
        result = self.run_tool("readme.md")
        self.assertEqual(result.returncode, 0)

    def test_missing_database_is_a_tool_error(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--build-dir", "nowhere", "--files", "clean.cpp"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
