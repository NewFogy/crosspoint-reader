#!/usr/bin/env python3
"""Makes the SDK's and the simulator's copies of the quality scripts from this repository's.

The three repositories share the commit-message, attribution and complexity scripts, but each is cloned on its own,
so each needs its own files. Editing a copy lets them drift; this keeps one source. Only one line differs between
copies: the folders the attribution scan skips (a repository does not scan its own guard scripts).

  sync_quality_tools.py --sdk freeink-sdk [--sim ../crosspoint-simulator]     write the copies
  sync_quality_tools.py --check --sdk freeink-sdk [--sim ...]                 fail if a copy differs

The complexity gate goes to the SDK only (the simulator has none).
"""

import argparse
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SKIP_LINE = 'SKIP_PREFIXES = ("licenses/", "scripts/quality/", "test/quality_guards/")'
TARGET_SKIP_LINE = 'SKIP_PREFIXES = ("licenses/", "tools/quality/")'

SHARED = ("attribution_rules.py", "check_commit_msg.py", "check_no_ai_markers.py")
SDK_ONLY = ("check_complexity.py",)


def wanted(name):
    text = (SOURCE / name).read_text(encoding="utf-8")
    if name == "check_no_ai_markers.py":
        if SKIP_LINE not in text:
            raise SystemExit(f"{name}: the skip line this script rewrites is not there any more")
        text = text.replace(SKIP_LINE, TARGET_SKIP_LINE)
    return text


def targets(args):
    result = []
    if args.sdk:
        result.append((Path(args.sdk), SHARED + SDK_ONLY))
    if args.sim:
        result.append((Path(args.sim), SHARED))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sdk")
    parser.add_argument("--sim")
    parser.add_argument("--check", action="store_true", help="report drift, write nothing")
    args = parser.parse_args(argv)

    status = 0
    for repo, names in targets(args):
        folder = repo / "tools" / "quality"
        if not folder.is_dir():
            print(f"{folder}: no such folder", file=sys.stderr)
            status = 2
            continue
        for name in names:
            text = wanted(name)
            path = folder / name
            current = path.read_text(encoding="utf-8") if path.is_file() else None
            if current == text:
                continue
            if args.check:
                print(f"{path}: differs from scripts/quality/{name}", file=sys.stderr)
                status = max(status, 1)
            else:
                path.write_text(text, encoding="utf-8")
                print(f"wrote {path}")
    return status


if __name__ == "__main__":
    sys.exit(main())
