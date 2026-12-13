"""Tests for scripts/flasher/build_site.py and the flasher page.

Run: python3 -m unittest discover -s test/flasher -p 'test_*.py'
"""

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "flasher" / "build_site.py"
PAGE = ROOT / "docs" / "flasher" / "index.html"
sys.path.insert(0, str(ROOT / "scripts" / "flasher"))

import build_site  # noqa: E402


TAG = b"CROSSPOINT-BOARD-V1:paperdiy;"


def factory_image(size=0x20000, tag=TAG, chip=0x0009, table=True):
    """A stand-in for a merged image: an ESP32-S3 bootloader header at 0 (chip id at byte 12), a
    partition table at 0x8000 (magic AA 50), an app header at 0x10000 and the board tag in the app."""
    data = bytearray(size)
    for offset in (0, 0x10000):
        data[offset] = 0xE9
        data[offset + 12 : offset + 14] = chip.to_bytes(2, "little")
    if table:
        data[0x8000:0x8002] = b"\xaa\x50"
    if tag:
        data[0x10020 : 0x10020 + len(tag)] = tag
    return bytes(data)


def app_only_image(size=0x300000):
    data = bytearray(size)
    data[0] = 0xE9  # an app image starts with the same magic byte, but nothing sits at 0x10000
    return bytes(data)


class CheckFactoryImageTest(unittest.TestCase):
    def test_accepts_a_factory_image(self):
        build_site.check_factory_image(factory_image())

    def test_refuses_an_app_only_image(self):
        with self.assertRaisesRegex(build_site.SiteError, "not a factory image"):
            build_site.check_factory_image(app_only_image())

    def test_refuses_a_tiny_file(self):
        with self.assertRaisesRegex(build_site.SiteError, "firmware.factory.bin"):
            build_site.check_factory_image(b"\xe9" + bytes(100))

    def test_refuses_an_empty_file(self):
        with self.assertRaises(build_site.SiteError):
            build_site.check_factory_image(b"")

    def test_refuses_an_image_without_a_bootloader_magic(self):
        data = bytearray(factory_image())
        data[0] = 0x00
        with self.assertRaisesRegex(build_site.SiteError, "offset 0"):
            build_site.check_factory_image(bytes(data))

    def test_refuses_an_image_larger_than_the_flash(self):
        data = bytearray(build_site.MAX_IMAGE_BYTES + 1)
        data[0] = 0xE9
        data[0x10000] = 0xE9
        with self.assertRaisesRegex(build_site.SiteError, "larger"):
            build_site.check_factory_image(bytes(data))

    def test_refuses_an_image_for_another_chip(self):
        # ESP32-S3 is chip id 0x0009 (esp_app_format.h, ESP_CHIP_ID_ESP32S3). 0x0005 is the ESP32-C3.
        with self.assertRaisesRegex(build_site.SiteError, "chip"):
            build_site.check_factory_image(factory_image(chip=0x0005))

    def test_refuses_an_app_for_another_chip_even_with_a_good_bootloader(self):
        data = bytearray(factory_image())
        data[0x10000 + 12 : 0x10000 + 14] = (0x0005).to_bytes(2, "little")
        with self.assertRaisesRegex(build_site.SiteError, "chip"):
            build_site.check_factory_image(bytes(data))

    def test_refuses_an_image_with_no_partition_table(self):
        # The table is at 0x8000 and starts with the magic bytes AA 50 (esp_flash_partitions.h).
        with self.assertRaisesRegex(build_site.SiteError, "partition table"):
            build_site.check_factory_image(factory_image(table=False))

    def test_refuses_an_image_with_no_board_tag(self):
        with self.assertRaisesRegex(build_site.SiteError, "board tag"):
            build_site.check_factory_image(factory_image(tag=None))

    def test_refuses_an_image_tagged_for_another_board(self):
        with self.assertRaisesRegex(build_site.SiteError, "board tag"):
            build_site.check_factory_image(factory_image(tag=b"CROSSPOINT-BOARD-V1:x4;"))

    def test_the_smallest_valid_image_is_accepted(self):
        build_site.check_factory_image(factory_image(build_site.MIN_IMAGE_BYTES))


class CheckVersionTest(unittest.TestCase):
    def test_accepts_release_and_candidate_versions(self):
        for version in ("0.1.0", "1.2.3-rc", "2.0.0-rc+abc1234", "dev_1"):
            with self.subTest(version=version):
                self.assertEqual(build_site.check_version(version), version)

    def test_refuses_anything_that_could_escape_a_file_name_or_the_page(self):
        for version in ("", "../x", "a/b", "a b", "<script>", "v1;rm", "-lead", "x" * 65, "a\nb"):
            with self.subTest(version=version):
                with self.assertRaises(build_site.SiteError):
                    build_site.check_version(version)


class BuildSiteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.image = self.dir / "firmware.factory.bin"
        self.image.write_bytes(factory_image())
        self.out = self.dir / "site"

    def test_writes_the_page_manifest_image_and_checksum(self):
        build_site.build_site("0.1.0", self.image, self.out)
        names = sorted(p.name for p in self.out.iterdir())
        self.assertEqual(names, ["crosspoint-0.1.0-paperdiy.factory.bin", "index.html", "manifest.json", "sha256sums.txt"])

    def test_manifest_points_at_the_image_at_offset_zero(self):
        build_site.build_site("0.1.0", self.image, self.out)
        manifest = json.loads((self.out / "manifest.json").read_text())
        self.assertEqual(manifest["version"], "0.1.0")
        self.assertFalse(manifest["new_install_prompt_erase"])
        (build,) = manifest["builds"]
        self.assertEqual(build["chipFamily"], "ESP32-S3")
        (part,) = build["parts"]
        self.assertEqual(part["offset"], 0)
        self.assertTrue((self.out / part["path"]).is_file())
        self.assertEqual((self.out / part["path"]).read_bytes(), self.image.read_bytes())

    def test_checksum_matches_the_copied_image(self):
        build_site.build_site("0.1.0", self.image, self.out)
        line = (self.out / "sha256sums.txt").read_text().strip()
        digest, name = line.split("  ")
        self.assertEqual(digest, hashlib.sha256(self.image.read_bytes()).hexdigest())
        self.assertTrue((self.out / name).is_file())

    def test_a_refused_image_writes_nothing(self):
        self.image.write_bytes(app_only_image())
        with self.assertRaises(build_site.SiteError):
            build_site.build_site("0.1.0", self.image, self.out)
        self.assertFalse(self.out.exists())

    def test_a_refused_version_writes_nothing(self):
        with self.assertRaises(build_site.SiteError):
            build_site.build_site("../evil", self.image, self.out)
        self.assertFalse(self.out.exists())

    def test_output_is_identical_every_time(self):
        build_site.build_site("0.1.0", self.image, self.out)
        first = {p.name: p.read_bytes() for p in self.out.iterdir()}
        build_site.build_site("0.1.0", self.image, self.out)
        self.assertEqual(first, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_missing_page_is_reported(self):
        with self.assertRaisesRegex(build_site.SiteError, "page not found"):
            build_site.build_site("0.1.0", self.image, self.out, page=self.dir / "nope.html")


class CommandLineTest(unittest.TestCase):
    def run_cli(self, image, version="0.1.0"):
        with tempfile.TemporaryDirectory() as tmp:
            return subprocess.run(
                [sys.executable, str(SCRIPT), "--version", version, "--factory-bin", str(image), "--out", str(Path(tmp) / "site")],
                capture_output=True,
                text=True,
                check=False,
            )

    def test_success_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "f.bin"
            image.write_bytes(factory_image())
            self.assertEqual(self.run_cli(image).returncode, 0)

    def test_refusal_exits_one_with_the_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "f.bin"
            image.write_bytes(app_only_image())
            result = self.run_cli(image)
            self.assertEqual(result.returncode, 1)
            self.assertIn("not a factory image", result.stderr)

    def test_missing_file_exits_one(self):
        self.assertEqual(self.run_cli("/no/such/file.bin").returncode, 1)


class PageTest(unittest.TestCase):
    page = PAGE.read_text(encoding="utf-8")

    def test_uses_the_manifest_the_script_writes(self):
        self.assertIn('manifest="manifest.json"', self.page)

    def test_pins_the_installer_script_to_an_exact_version(self):
        match = re.search(r"esp-web-tools@([^/]+)/", self.page)
        self.assertIsNotNone(match)
        self.assertRegex(match.group(1), r"^\d+\.\d+\.\d+$")

    def test_tells_the_owner_how_to_enter_download_mode(self):
        # M5PM1 datasheet, BTN_CFG (0x49): the chip's long press is 2 s from the factory and 4 s with
        # this firmware, so five seconds works for both. Nothing we read says the LED blinks.
        self.assertIn("5 seconds", self.page)
        self.assertNotIn("LED blinks", self.page)

    def test_explains_the_browser_requirement(self):
        self.assertIn("Chrome or Edge", self.page)


class WorkflowTest(unittest.TestCase):
    """The workflow cannot run here, so check that what it points at exists and agrees with the script."""

    text = (ROOT / ".github" / "workflows" / "flasher.yml").read_text(encoding="utf-8")

    def test_parses_as_yaml_with_the_expected_jobs(self):
        import yaml

        data = yaml.safe_load(self.text)
        self.assertEqual(set(data["jobs"]), {"build", "attach", "deploy"})

    def test_referenced_scripts_exist(self):
        for path in set(re.findall(r"(scripts/[\w./-]+\.py)", self.text)):
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file())

    def test_builds_the_paperdiy_release_envs(self):
        for env in ("paperdiy-gh_release", "paperdiy-gh_release_rc"):
            with self.subTest(env=env):
                self.assertIn(env, self.text)
                self.assertTrue(re.search(rf"^\[env:{re.escape(env)}\]", (ROOT / "platformio.ini").read_text(), re.M))

    def test_uploads_the_file_name_the_script_writes(self):
        self.assertIn("crosspoint-*-paperdiy.factory.bin", self.text)
        name = f"crosspoint-0.1.0-{build_site.DEVICE}.factory.bin"
        import fnmatch

        self.assertTrue(fnmatch.fnmatch(name, "crosspoint-*-paperdiy.factory.bin"))

    def workflow(self):
        import yaml

        return yaml.safe_load(self.text)

    def test_the_workflow_as_a_whole_can_only_read(self):
        self.assertEqual(self.workflow()["permissions"], {"contents": "read"})

    def test_each_job_asks_only_for_what_it_needs(self):
        jobs = self.workflow()["jobs"]
        self.assertEqual(jobs["build"].get("permissions", {"contents": "read"}), {"contents": "read"})
        self.assertEqual(jobs["attach"]["permissions"], {"contents": "write"})
        self.assertEqual(jobs["deploy"]["permissions"], {"pages": "write", "id-token": "write"})

    def test_only_a_published_release_attaches_or_deploys(self):
        jobs = self.workflow()["jobs"]
        self.assertIn("github.event_name == 'release'", jobs["attach"]["if"])
        self.assertIn("github.event_name == 'release'", jobs["deploy"]["if"])

    def test_a_prerelease_never_reaches_the_public_page(self):
        deploy_if = self.workflow()["jobs"]["deploy"]["if"]
        self.assertIn("!github.event.release.prerelease", deploy_if)

    def test_a_dry_run_can_be_started_by_hand_and_publishes_nothing(self):
        data = self.workflow()
        triggers = data.get("on", data.get(True))
        inputs = triggers["workflow_dispatch"]["inputs"]
        self.assertEqual(inputs["dry_run"]["default"], True)
        self.assertIn("tag", inputs)
        self.assertEqual(self.workflow()["jobs"]["attach"]["needs"], "build")

    def test_the_site_is_kept_as_an_artifact_for_inspection(self):
        self.assertIn("actions/upload-artifact@", self.text)

    def test_the_read_only_build_job_does_not_call_the_pages_api(self):
        # configure-pages talks to the Pages API, which a contents:read job may not do; the site is only packed here.
        build_steps = self.workflow()["jobs"]["build"]["steps"]
        used = [step.get("uses", "") for step in build_steps]
        self.assertFalse(any(u.startswith("actions/configure-pages") for u in used))

    def test_a_release_tagged_as_a_candidate_never_reaches_the_public_page(self):
        # The environment (the rc build) is chosen from the tag name, so the page decision must use the same fact.
        deploy_if = self.workflow()["jobs"]["deploy"]["if"]
        self.assertIn("contains(github.event.release.tag_name, 'rc')", deploy_if)

    def test_the_installer_tool_is_pinned(self):
        self.assertNotIn('version: "latest"', self.text)
        self.assertRegex(self.text, r'version: "\d+\.\d+\.\d+"')

    def test_a_tag_that_is_not_a_version_stops_the_build(self):
        self.assertIn("^v?[0-9]+\\.[0-9]+\\.[0-9]+(rc[0-9]*)?$", self.text)

    def test_the_prerelease_environment_follows_the_tag_name(self):
        # A dry run has no release object, so the tag decides. release.yml publishes a prerelease as <version>rc.
        self.assertIn("contains(", self.text)
        self.assertNotIn("github.event.release.prerelease && 'paperdiy-gh_release_rc'", self.text)

    def test_strips_the_v_from_the_tag_like_the_release_workflow(self):
        self.assertIn('${RELEASE_TAG#v}', self.text)
        self.assertIn('${RELEASE_TAG#v}', (ROOT / ".github" / "workflows" / "release.yml").read_text())


if __name__ == "__main__":
    unittest.main()
