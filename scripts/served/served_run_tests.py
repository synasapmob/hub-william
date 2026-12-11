#!/usr/bin/env python3
"""Runs the Python tests of the repository, one folder at a time.

A test sits beside what it tests: in the folder of a tool or of an extension in contributors/, beside the nginx templates in infra/, beside install.sh in the API. `unittest
discover` does not go down into a folder that is not a package: from the top it finds no test and says OK. So each folder that holds a *_test.py is run by its own discover, and
a folder where no test ran is a failure, so that a test that is not found cannot pass unseen.

    python3 scripts/served/served_run_tests.py [-v] [folder ...]      (no folder: all of them)
"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEARCH = ("contributors", "infra", "apps/api", "scripts")  # where the tests are
SKIP = {"node_modules", "target", "build", ".git", ".venv", "__pycache__", "provider-catalogue"}  # the catalogue has its own command: pnpm catalogue:test


def test_folders():
    """Every folder under SEARCH that holds a *_test.py, sorted."""
    folders = []

    for top in SEARCH:
        for here, directories, names in os.walk(ROOT / top):
            directories[:] = [name for name in directories if name not in SKIP]

            if any(re.fullmatch(r".*_test\.py", name) for name in names):
                folders.append(Path(here))

    return sorted(folders)


def run_folder(folder, verbose=False, show=True):
    """Run the tests of a folder with this Python: (how many ran, whether it passed). No test that ran is no pass."""
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")  # a folder of contributors/ is bundled and published: it is left as it is
    command = [sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-p", "*_test.py", *(["-v"] if verbose else [])]
    result = subprocess.run(command, capture_output=True, text=True, env=environment)
    ran = re.search(r"^Ran (\d+) test", result.stderr, re.MULTILINE)
    count = int(ran.group(1)) if ran else 0
    passed = result.returncode == 0 and count > 0

    if show and (not passed or verbose):
        print(result.stdout + result.stderr)

    return count, passed


def main(arguments):
    verbose = "-v" in arguments
    chosen = [ROOT / argument for argument in arguments if argument != "-v"]
    folders = chosen or test_folders()
    failed = []
    total = 0

    for folder in folders:
        count, passed = run_folder(folder, verbose)
        total += count

        print(f"{'ok  ' if passed else 'FAIL'} {count:4d} tests  {folder.relative_to(ROOT)}", flush=True)

        if not passed:
            failed.append(folder)

    print(f"{total} tests in {len(folders)} folders under {sys.version.split()[0]}: {'all passed' if not failed else str(len(failed)) + ' folder(s) failed'}")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
