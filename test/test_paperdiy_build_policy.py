"""Check the build flags that make the PaperDIY firmware update from our own
releases and keep the radio off unless the owner opens a network screen.

The flags live in platformio.ini, where a refactor can drop them without any
compile error, so this reads the file and resolves ${section.option}
references and `extends` the way PlatformIO does.

Run: python3 test/test_paperdiy_build_policy.py
"""

import configparser
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPERDIY_ENVS = ("env:paperdiy", "env:paperdiy-gh_release", "env:paperdiy-gh_release_rc")
RELEASE_FLAG = '-DCROSSPOINT_RELEASE_REPO=\\"NewFogy/crosspoint-reader\\"'
NO_BACKGROUND_FLAG = "-DCROSSPOINT_NO_BACKGROUND_NETWORK=1"
REQUIRE_TAG_FLAG = "-DCROSSPOINT_REQUIRE_BOARD_TAG=1"
AVOID_RESTART_FLAG = "-DCROSSPOINT_AVOID_HEAP_RESTART=1"
LEAVE_SCREEN_FLAG = "-DCROSSPOINT_SLEEP_LEAVES_SCREEN=1"
REQUIRE_DIGEST_FLAG = "-DCROSSPOINT_REQUIRE_IMAGE_DIGEST=1"
CONFIRM_LATE_FLAG = "-DCROSSPOINT_CONFIRM_BOOT_LATE=1"
SAME_ORIGIN_FLAG = "-DCROSSPOINT_NO_CROSS_ORIGIN=1"
REFERENCE = re.compile(r"\$\{([^.}]+(?:\.[^.}]+)?)\.([^}]+)\}")


def load(path=ROOT / "platformio.ini"):
    parser = configparser.ConfigParser(interpolation=None, allow_no_value=True, comment_prefixes=(";", "#"))
    parser.optionxform = str
    parser.read(path, encoding="utf-8")
    return parser


def option(parser, section, name, _seen=()):
    """Value of an option with ${section.option} references expanded and `extends` followed."""
    if (section, name) in _seen:
        raise ValueError(f"reference loop at {section}.{name}")
    seen = _seen + ((section, name),)
    if parser.has_option(section, name):
        raw = parser.get(section, name)
    elif parser.has_option(section, "extends"):
        parent = parser.get(section, "extends").strip()
        return option(parser, parent if parent.startswith("env:") else parent, name, seen)
    else:
        return ""

    def expand(match):
        return option(parser, match.group(1), match.group(2), seen)

    return REFERENCE.sub(expand, raw)


def flags(parser, section):
    return option(parser, section, "build_flags").split()


class PaperDiyBuildPolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parser = load()

    def test_the_three_envs_exist(self):
        for env in PAPERDIY_ENVS:
            self.assertTrue(self.parser.has_section(env), env)

    def test_every_paperdiy_env_updates_from_our_releases(self):
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(RELEASE_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_keeps_the_radio_off_in_the_background(self):
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(NO_BACKGROUND_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_refuses_an_image_with_no_board_tag(self):
        # Spec R4: only an image tagged for the paperdiy is accepted.
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(REQUIRE_TAG_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_avoids_the_heap_cleanup_restart(self):
        # Owner decision: the device never restarts itself after a Wi-Fi session.
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(AVOID_RESTART_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_refuses_other_web_sites(self):
        # A page open in the phone's browser must not be able to call the device's web server.
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(SAME_ORIGIN_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_sleeps_without_drawing(self):
        # Owner decision: sleep keeps the previous screen as it is.
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(LEAVE_SCREEN_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_refuses_an_image_without_a_published_hash(self):
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(REQUIRE_DIGEST_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_confirms_an_update_only_after_a_good_boot(self):
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn(CONFIRM_LATE_FLAG, flags(self.parser, env))

    def test_every_paperdiy_env_selects_the_paperdiy_device(self):
        for env in PAPERDIY_ENVS:
            with self.subTest(env=env):
                self.assertIn("-DFREEINK_DEVICE_PAPERDIY=1", flags(self.parser, env))

    def test_release_envs_carry_a_version(self):
        for env in PAPERDIY_ENVS[1:]:
            with self.subTest(env=env):
                self.assertTrue(any(f.startswith("-DCROSSPOINT_VERSION=") for f in flags(self.parser, env)))

    def test_other_boards_keep_their_defaults(self):
        for section in self.parser.sections():
            if not section.startswith("env:") or section in PAPERDIY_ENVS:
                continue
            with self.subTest(env=section):
                joined = " ".join(flags(self.parser, section))
                self.assertNotIn("CROSSPOINT_RELEASE_REPO", joined)
                self.assertNotIn("CROSSPOINT_NO_BACKGROUND_NETWORK", joined)
                self.assertNotIn("CROSSPOINT_REQUIRE_BOARD_TAG", joined)
                self.assertNotIn("CROSSPOINT_AVOID_HEAP_RESTART", joined)
                self.assertNotIn("CROSSPOINT_SLEEP_LEAVES_SCREEN", joined)
                self.assertNotIn("CROSSPOINT_REQUIRE_IMAGE_DIGEST", joined)
                self.assertNotIn("CROSSPOINT_CONFIRM_BOOT_LATE", joined)
                self.assertNotIn("CROSSPOINT_NO_CROSS_ORIGIN", joined)


class ResolverTest(unittest.TestCase):
    """The resolver is the part of this test most likely to be wrong, so test it too."""

    def parse(self, text):
        parser = configparser.ConfigParser(interpolation=None, allow_no_value=True, comment_prefixes=(";", "#"))
        parser.optionxform = str
        parser.read_string(text)
        return parser

    def test_expands_a_section_reference(self):
        parser = self.parse("[shared]\nbuild_flags =\n  -DA=1\n[env:x]\nbuild_flags =\n  ${shared.build_flags}\n  -DB=2\n")
        self.assertEqual(flags(parser, "env:x"), ["-DA=1", "-DB=2"])

    def test_follows_extends_when_an_option_is_missing(self):
        parser = self.parse("[env:a]\nbuild_flags = -DA=1\n[env:b]\nextends = env:a\n")
        self.assertEqual(flags(parser, "env:b"), ["-DA=1"])

    def test_own_option_replaces_the_parents(self):
        parser = self.parse("[env:a]\nbuild_flags = -DA=1\n[env:b]\nextends = env:a\nbuild_flags = -DB=2\n")
        self.assertEqual(flags(parser, "env:b"), ["-DB=2"])

    def test_reference_loop_is_reported(self):
        parser = self.parse("[env:a]\nbuild_flags = ${env:a.build_flags}\n")
        with self.assertRaises(ValueError):
            flags(parser, "env:a")

    def test_dropping_the_flag_is_detected(self):
        parser = self.parse("[env:paperdiy]\nbuild_flags = -DFREEINK_DEVICE_PAPERDIY=1\n")
        self.assertNotIn(RELEASE_FLAG, flags(parser, "env:paperdiy"))


if __name__ == "__main__":
    unittest.main()
