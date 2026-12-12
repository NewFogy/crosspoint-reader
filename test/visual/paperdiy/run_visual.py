#!/usr/bin/env python3
"""Screenshot regression test for the PaperDIY profile.

Runs the desktop simulator (pio run -e simulator_paperdiy) through scripted
sessions and compares each screenshot with golden/<name>.png.

  run_visual.py [--binary PATH] [--artifacts DIR] [--update] [--max-diff-pixels N]

--update rewrites the golden images from the current output. Review them before
committing. Failures leave <name>.actual.png and <name>.diff.png in --artifacts.
"""

import argparse
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from visual_lib import SESSION_ENV, SESSIONS, compare, load_rgb, run_session  # noqa: E402

GOLDEN = HERE / "golden"
DEFAULT_BINARY = HERE.parents[2] / ".pio" / "build" / "simulator_paperdiy" / "program"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--artifacts", default=None, help="where to leave actual and diff images")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--max-diff-pixels", type=int, default=0)
    args = parser.parse_args(argv[1:])

    binary = Path(args.binary)
    if not binary.is_file():
        print(f"simulator binary not found: {binary}\nBuild it with: pio run -e simulator_paperdiy", file=sys.stderr)
        return 2

    artifacts = Path(args.artifacts) if args.artifacts else Path(tempfile.mkdtemp(prefix="paperdiy-visual-"))
    artifacts.mkdir(parents=True, exist_ok=True)
    GOLDEN.mkdir(exist_ok=True)

    failures = 0
    for session, steps in SESSIONS.items():
        try:
            shots = run_session(binary, steps, artifacts / session, extra_env=SESSION_ENV.get(session))
        except (RuntimeError, OSError) as error:
            print(f"FAIL session {session}: {error}", file=sys.stderr)
            failures += 1
            continue
        for shot in shots:
            name = shot.stem
            actual = load_rgb(shot)
            golden_path = GOLDEN / f"{name}.png"
            if args.update:
                actual.save(golden_path)
                print(f"updated {golden_path.name}")
                continue
            if not golden_path.is_file():
                print(f"FAIL {name}: no golden image (run with --update and review it)", file=sys.stderr)
                failures += 1
                continue
            ok, message, diff = compare(actual, load_rgb(golden_path), args.max_diff_pixels)
            if ok:
                print(f"ok   {name}: {message}")
                continue
            actual.save(artifacts / f"{name}.actual.png")
            if diff is not None:
                diff.save(artifacts / f"{name}.diff.png")
            print(f"FAIL {name}: {message} -> {artifacts}", file=sys.stderr)
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
