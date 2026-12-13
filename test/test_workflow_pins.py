"""Every GitHub Action and the simulator checkout in CI is pinned to an exact commit.

A tag such as `actions/checkout@v6` can be moved later by whoever owns that repository, and the next CI run
would then run their new code with this repository's token. A 40-character commit hash cannot be moved.
Each pin carries a `# <tag>` comment so a person can see which release it is.

Run: python3 test/test_workflow_pins.py
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = (ROOT / ".github/workflows", ROOT / "freeink-sdk/.github/workflows")
USES = re.compile(r"^\s*-?\s*uses:\s*(?P<ref>\S+)(?P<rest>.*)$")
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
TAG_COMMENT = re.compile(r"^\s*#\s*v?\d")


def workflow_files():
    return sorted(path for folder in FOLDERS if folder.is_dir() for path in folder.glob("*.yml"))


class WorkflowsArePinned(unittest.TestCase):
    def test_there_are_workflows_to_check(self):
        self.assertTrue(workflow_files())

    def test_every_action_is_pinned_to_a_commit_with_its_tag_in_a_comment(self):
        for path in workflow_files():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                found = USES.match(line)
                if not found or found["ref"].startswith("./"):
                    continue
                where = f"{path.relative_to(ROOT)}:{number}"
                self.assertRegex(found["ref"], PINNED, f"{where}: pin to a commit hash")
                self.assertRegex(found["rest"], TAG_COMMENT, f"{where}: add the release tag as a comment")

    def test_the_simulator_checkout_is_pinned_to_a_commit(self):
        text = (ROOT / ".github/workflows/quality.yml").read_text(encoding="utf-8")
        block = text.split("repository: NewFogy/crosspoint-simulator", 1)[1].split("path:", 1)[0]
        self.assertRegex(block, r"ref:\s*[0-9a-f]{40}\b")


class PinCheckerSelfTest(unittest.TestCase):
    def test_a_tag_is_not_a_pin(self):
        self.assertIsNone(PINNED.match("actions/checkout@v6"))

    def test_a_commit_is_a_pin(self):
        self.assertTrue(PINNED.match("actions/checkout@" + "a" * 40))

    def test_a_short_hash_is_not_a_pin(self):
        self.assertIsNone(PINNED.match("actions/checkout@" + "a" * 39))


if __name__ == "__main__":
    unittest.main()
