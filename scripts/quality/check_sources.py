#!/usr/bin/env python3
"""Fails when a hardware or timing constant does not say where it comes from.

The rule (freeink-sdk/docs/m5stack-paperdiy-support.md, "Sources"): a constant in the listed
files needs a `Source: <where>` or an `UNSOURCED: <what would settle it>` tag, either on its
own line or in the comment block directly above its group. A group is a run of constants,
comments and preprocessor lines with no blank line in between. The tag needs words after the
colon. This is deliberately dumb: it checks that a source is named, not that it is right.

Usage: check_sources.py [--root DIR] [--files FILE ...]
"""

import argparse
import re
import sys
from pathlib import Path

# The files whose constants are hardware facts, protocol facts or timings.
DEFAULT_FILES = (
    "freeink-sdk/libs/hardware/BoardConfig/include/M5Pm1.h",
    "freeink-sdk/libs/hardware/BoardConfig/include/PaperDiyBoard.h",
    "freeink-sdk/libs/hardware/BoardConfig/include/KeyDebounce.h",
    "freeink-sdk/libs/hardware/BoardConfig/include/PowerButtonTracker.h",
    "freeink-sdk/libs/hardware/BoardPaperDIY/include/BoardPaperDIY.h",
    "freeink-sdk/libs/display/FreeInkDisplay/include/PanelRotation.h",
    "freeink-sdk/libs/hardware/BoardPaperDIY/include/BoardPaperDIYPins.h",
    "lib/hal/UsbWake.h",
    "src/activities/reader/ReaderTimings.h",
    "src/network/BatteryPolicy.h",
    "src/util/ControlTimings.h",
    "src/util/LedSequencer.h",
)

CONSTANT = re.compile(r"^\s*(?:static\s+)?(?:inline\s+)?constexpr\b[^(){};]*?\b[A-Z][A-Z0-9_]+\s*=")
DEFINE = re.compile(r"^\s*#\s*define\s+(?:PAPERDIY_|FREEINK_M5PM1_)\w+\s")
TAG = re.compile(r"(?:Source|UNSOURCED):\s*\S")


def is_constant(line):
    return bool(CONSTANT.match(line) or DEFINE.match(line))


def has_tag(line):
    comment = line.find("//")
    return comment >= 0 and bool(TAG.search(line[comment:]))


def group_is_tagged(lines, index):
    """True when the constant on lines[index] or the comment block above it names a source."""
    if has_tag(lines[index]):
        return True
    for above in range(index - 1, -1, -1):
        text = lines[above].strip()
        if not text:
            return False
        if text.startswith("//"):
            if has_tag(text):
                return True
        elif not (text.startswith("#") or is_constant(text)):
            return False
        elif has_tag(text):
            return True
    return False


def find_untagged(lines):
    """Returns (line number, text) for each constant with no source tag."""
    return [(i + 1, line) for i, line in enumerate(lines) if is_constant(line) and not group_is_tagged(lines, i)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=str(Path(__file__).resolve().parents[2]))
    parser.add_argument("--files", nargs="*", default=list(DEFAULT_FILES))
    args = parser.parse_args(argv)

    failed = False
    for name in args.files:
        path = Path(args.root) / name
        if not path.is_file():
            print(f"{name}: listed file does not exist", file=sys.stderr)
            failed = True
            continue
        for number, line in find_untagged(path.read_text().splitlines()):
            print(f"{name}:{number}: no 'Source:' or 'UNSOURCED:' for: {line.strip()}", file=sys.stderr)
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
