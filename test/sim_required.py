"""Shared by the end-to-end tests that need the desktop simulator build.

On a developer machine a missing binary skips the test with a reason. In CI (REQUIRE_SIM=1) it must not: a test
that skips because the build step quietly broke looks like a pass. There the test runs, and fails when it
tries to start the missing program.
"""

import os
import unittest
from pathlib import Path


def skip_unless_built(binary, reason):
    if os.environ.get("REQUIRE_SIM") == "1":
        return lambda cls: cls
    return unittest.skipUnless(Path(binary).is_file(), reason)
