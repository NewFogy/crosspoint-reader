#!/usr/bin/env python3
"""Assemble the browser flasher site: page, manifest and the factory image.

  build_site.py --version 0.1.0 --factory-bin firmware.factory.bin --out site/

The page uses esp-web-tools, which writes the image at offset 0 over WebSerial.
That is only safe for a full factory image (bootloader, partition table and app
together), so anything else is refused: an app-only image written at 0 would
leave the board unbootable. Browsers cannot download GitHub release files
directly (no CORS headers), so the image is copied next to the page.
"""

import argparse
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parents[1] / "docs" / "flasher" / "index.html"

ESP_IMAGE_MAGIC = 0xE9
# Source: ESP-IDF esp_app_format.h, ESP_CHIP_ID_ESP32S3 = 0x0009; the chip id is a little-endian
# 16-bit value at byte 12 of an image header (the firmware reads it the same way in OtaUpdater.cpp).
CHIP_ID_OFFSET = 12
CHIP_ID_ESP32S3 = 0x0009
# Source: ESP-IDF esp_flash_partitions.h, ESP_PARTITION_MAGIC = 0x50AA, stored little-endian; the
# partition table sits at 0x8000 in the factory layout (partitions.csv, nvs at 0x9000 after it).
PARTITION_TABLE_OFFSET = 0x8000
PARTITION_MAGIC = b"\xaa\x50"
# Source: src/network/FirmwareBoardTag.cpp, "CROSSPOINT-BOARD-V1:" CROSSPOINT_BOARD_NAME ";".
BOARD_TAG = b"CROSSPOINT-BOARD-V1:paperdiy;"
APP_OFFSET = 0x10000  # the app starts here in the factory layout
MIN_IMAGE_BYTES = APP_OFFSET + 0x1000
MAX_IMAGE_BYTES = 16 * 1024 * 1024  # the flash size of the board
VERSION_PATTERN = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._+-]{0,63}$")
DEVICE = "paperdiy"
CHIP_FAMILY = "ESP32-S3"


class SiteError(ValueError):
    pass


def check_version(version):
    if not VERSION_PATTERN.match(version):
        raise SiteError(f"version {version!r} has characters that are not allowed in a file name")
    return version


def check_factory_image(data):
    """Raise SiteError unless data looks like a merged factory image for the 16 MB board."""
    if len(data) < MIN_IMAGE_BYTES:
        raise SiteError(
            f"image is {len(data)} bytes; a factory image holds a bootloader, partitions and the app "
            f"(at least {MIN_IMAGE_BYTES} bytes). Use firmware.factory.bin, not firmware.bin."
        )
    if len(data) > MAX_IMAGE_BYTES:
        raise SiteError(f"image is {len(data)} bytes, larger than the {MAX_IMAGE_BYTES} byte flash")
    if data[0] != ESP_IMAGE_MAGIC:
        raise SiteError("no bootloader image at offset 0")
    if data[APP_OFFSET] != ESP_IMAGE_MAGIC:
        raise SiteError(f"no app image at offset 0x{APP_OFFSET:X}; this is not a factory image")
    for name, offset in (("bootloader", 0), ("app", APP_OFFSET)):
        chip = int.from_bytes(data[offset + CHIP_ID_OFFSET : offset + CHIP_ID_OFFSET + 2], "little")
        if chip != CHIP_ID_ESP32S3:
            raise SiteError(f"the {name} is for chip id 0x{chip:04X}, not the ESP32-S3 (0x{CHIP_ID_ESP32S3:04X})")
    if data[PARTITION_TABLE_OFFSET : PARTITION_TABLE_OFFSET + 2] != PARTITION_MAGIC:
        raise SiteError(f"no partition table at offset 0x{PARTITION_TABLE_OFFSET:X}")
    if BOARD_TAG not in data:
        raise SiteError(f"the image has no board tag {BOARD_TAG.decode()}; it is not a PaperDIY build")


def manifest(version, image_name):
    return {
        "name": "CrossPoint for PaperDIY",
        "version": version,
        "new_install_prompt_erase": False,
        "builds": [{"chipFamily": CHIP_FAMILY, "parts": [{"path": image_name, "offset": 0}]}],
    }


def build_site(version, factory_bin, out_dir, page=PAGE):
    check_version(version)
    data = Path(factory_bin).read_bytes()
    check_factory_image(data)
    if not Path(page).is_file():
        raise SiteError(f"flasher page not found: {page}")

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    image_name = f"crosspoint-{version}-{DEVICE}.factory.bin"
    shutil.copyfile(page, out / "index.html")
    (out / image_name).write_bytes(data)
    (out / "manifest.json").write_text(json.dumps(manifest(version, image_name), indent=2) + "\n", encoding="utf-8")
    digest = hashlib.sha256(data).hexdigest()
    (out / "sha256sums.txt").write_text(f"{digest}  {image_name}\n", encoding="utf-8")
    return out


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", required=True)
    parser.add_argument("--factory-bin", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv[1:])
    try:
        out = build_site(args.version, args.factory_bin, args.out)
    except (SiteError, OSError) as error:
        print(f"flasher site: {error}", file=sys.stderr)
        return 1
    print(f"flasher site written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
