#!/usr/bin/env python3
"""Run clang-tidy on the changed files that a compile database knows how to build.

Firmware-only sources (they need the ESP toolchain) are not in a host database, so
they are reported as skipped instead of being analysed with guessed flags.

Usage:
  run_clang_tidy.py --build-dir <dir> --base <rev>
  run_clang_tidy.py --build-dir <dir> --staged
  run_clang_tidy.py --build-dir <dir> --files a.cpp b.cpp

<dir> must hold compile_commands.json (cmake -DCMAKE_EXPORT_COMPILE_COMMANDS=ON).
The checks and options come from the repository's .clang-tidy.
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE_SUFFIXES = (".c", ".cc", ".cpp", ".cxx")


def run_git(args, cwd):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def load_database(build_dir):
    database_path = Path(build_dir) / "compile_commands.json"
    if not database_path.is_file():
        raise RuntimeError(f"{database_path} not found; configure with -DCMAKE_EXPORT_COMPILE_COMMANDS=ON")
    entries = json.loads(database_path.read_text(encoding="utf-8"))
    known = set()
    for entry in entries:
        path = Path(entry["file"])
        if not path.is_absolute():
            path = Path(entry["directory"]) / path
        known.add(path.resolve())
    return known


def changed_files(args):
    if args.files:
        return list(args.files)
    if args.staged:
        names = run_git(["diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"], args.repo)
    else:
        names = run_git(["diff", "--name-only", "--diff-filter=ACMR", "-z", f"{args.base}...HEAD"], args.repo)
    return [name for name in names.split("\0") if name]


def select(changed, known, repo):
    """Split changed files into (analysable, skipped). Headers are covered through their sources."""
    selected, skipped = [], []
    for name in changed:
        if not name.endswith(SOURCE_SUFFIXES):
            continue
        path = (Path(repo) / name).resolve()
        if not path.is_file():
            continue
        (selected if path in known else skipped).append(path)
    return selected, skipped


def find_clang_tidy():
    local = Path(sys.executable).parent / "clang-tidy"
    if local.is_file():
        return str(local)
    found = shutil.which("clang-tidy")
    if not found:
        raise RuntimeError("clang-tidy not found; pip install clang-tidy")
    return found


def sysroot_args():
    """On macOS the standard library headers live in the SDK, which clang-tidy does not find alone."""
    if sys.platform != "darwin":
        return []
    result = subprocess.run(["xcrun", "--show-sdk-path"], capture_output=True, text=True, check=False)
    path = result.stdout.strip()
    return [f"--extra-arg=-isysroot{path}"] if result.returncode == 0 and path else []


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--build-dir", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--base")
    mode.add_argument("--staged", action="store_true")
    mode.add_argument("--files", nargs="+")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--config", help="path to a .clang-tidy file (default: <repo>/.clang-tidy)")
    args = parser.parse_args(argv[1:])

    try:
        known = load_database(args.build_dir)
        selected, skipped = select(changed_files(args), known, args.repo)
        tidy = find_clang_tidy()
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2

    for path in skipped:
        print(f"clang-tidy: skipped (not in the compile database): {path}")
    print(f"clang-tidy: analysed {len(selected)}, not in the host build {len(skipped)}")
    if not selected:
        print("clang-tidy: no analysable files changed")
        return 0

    config = args.config or str(Path(args.repo).resolve() / ".clang-tidy")
    command = [tidy, "-p", args.build_dir, f"--config-file={config}", "--quiet", *sysroot_args(), *map(str, selected)]
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
