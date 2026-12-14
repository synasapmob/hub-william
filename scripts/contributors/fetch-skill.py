#!/usr/bin/env python3
"""Vendor the skills of contributors that live in a repository of their own.

A skill is copied into `contributors/<owner>/skills/<category>/<skill>/` so that
the site can publish and zip it (`scripts/vite/catalog-endpoint.ts`). Run this
again when upstream moves, and the folder follows: files that are new appear,
files that changed are replaced, and files that are gone are removed, so nobody
has to find them by hand. The sources are listed in `sources.json`.

What is not copied: hidden files, symlinks, images, audio and video (the
repository keeps no binary), and what a source lists under `exclude`. The folder
`preview/` is the site's own and is left alone, and `SOURCE.md` says which commit
the folder was last made from.

    fetch-skill.py                      update every source to its default branch
    fetch-skill.py --check              say which sources are behind, change nothing
    fetch-skill.py owner/skill --ref v2 update one source to a branch, tag or commit
    fetch-skill.py --dry-run            say what would change, change nothing
    fetch-skill.py --force              copy again even when the commit is the one recorded
"""

import argparse
import fnmatch
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
SOURCES = Path(__file__).with_name("sources.json")
SOURCE_FILE = "SOURCE.md"
# The site's own files of a skill: the page reads them, the zip does not carry them.
KEPT = ("preview",)
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif", ".ico", ".mp3", ".wav", ".ogg", ".mp4", ".webm", ".mov"}
IGNORED_FOLDERS = {"node_modules", "__pycache__"}


def wanted(path, exclude=()):
    """Whether a file of the repository, by its path in it, is copied."""
    parts = path.split("/")

    if any(part.startswith(".") or part in IGNORED_FOLDERS for part in parts):
        return False
    if Path(path).suffix.lower() in MEDIA:
        return False

    return not any(fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(parts[-1], pattern) for pattern in exclude)


def files_of(archive, exclude=()):
    """The files to copy out of the tarball of a repository, by path, without the folder it unpacks into.

    A file is its bytes and whether it is executable, which a script of the skill must stay."""
    files = {}

    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as tar:
        for member in tar.getmembers():
            # A symlink is not followed: the build would publish what it points at twice.
            if not member.isfile():
                continue

            path = member.name.split("/", 1)[1] if "/" in member.name else ""

            if path and wanted(path, exclude):
                files[path] = (tar.extractfile(member).read(), bool(member.mode & 0o100))

    return files


def source_text(name, source, commit):
    left_out = ", ".join(["hidden files", "symlinks", "images, audio and video", *(f"`{pattern}`" for pattern in source.get("exclude", []))])

    return (
        f"# Source of {name}\n\n"
        "Vendored by `scripts/contributors/fetch-skill.py`. Do not edit it by hand: run `pnpm contributors:fetch`\n"
        "to bring it up to date, and the files that changed upstream change here.\n\n"
        f"- Repository: https://github.com/{source['repository']}\n"
        f"- Commit: `{commit}`\n"
        f"- License: {source['license']} (`LICENSE`, unmodified)\n"
        f"- Left out: {left_out}.\n"
        "- Kept as it is here: `preview/`, which the site reads and the zip does not carry.\n"
    )


def recorded_commit(destination):
    """The commit a folder was last made from, as its `SOURCE.md` says."""
    try:
        text = (destination / SOURCE_FILE).read_text(encoding="utf-8")
    except FileNotFoundError:
        return None

    found = re.search(r"^- Commit: `([0-9a-f]{40})`", text, re.MULTILINE)

    return found.group(1) if found else None


def existing_files(destination):
    """The files of a folder that this script owns, by path."""
    owned = {}

    if not destination.is_dir():
        return owned

    for path in sorted(destination.rglob("*")):
        relative = path.relative_to(destination).as_posix()

        if path.is_file() and relative.split("/")[0] not in KEPT:
            owned[relative] = (path.read_bytes(), bool(path.stat().st_mode & 0o100))

    return owned


def plan(destination, files):
    """What changes in a folder to make it the files: what is added, replaced and removed."""
    current = existing_files(destination)

    return {
        "added": sorted(set(files) - set(current)),
        "changed": sorted(path for path in files if path in current and files[path] != current[path]),
        "removed": sorted(set(current) - set(files)),
    }


def apply(destination, files, changes):
    for path in changes["removed"]:
        (destination / path).unlink()

    for path in changes["added"] + changes["changed"]:
        target = destination / path
        content, executable = files[path]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        target.chmod(0o755 if executable else 0o644)

    # A folder with nothing left in it is a folder upstream no longer has.
    for folder in sorted((p for p in destination.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        if not any(folder.iterdir()):
            folder.rmdir()


def request(url, accept=None):
    headers = {"User-Agent": "hub-william-fetch-skill"}

    if accept:
        headers["Accept"] = accept
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]

    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
        return response.read()


def resolve(repository, ref):
    """The commit a branch, a tag or a commit of a repository is, so that what is copied is one commit and not a moving name."""
    try:
        sha = request(f"https://api.github.com/repos/{repository}/commits/{ref}", "application/vnd.github.sha").decode().strip()
    except OSError:
        # The API limits a reader without a token; git does not.
        listed = subprocess.run(["git", "ls-remote", f"https://github.com/{repository}.git", ref], capture_output=True, text=True, check=True).stdout
        sha = listed.split("\t")[0]

    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise SystemExit(f"{repository}: {ref!r} is not a commit, a branch or a tag of it.")

    return sha


def download(repository, commit):
    return request(f"https://codeload.github.com/{repository}/tar.gz/{commit}")


def summary(changes):
    return f"{len(changes['added'])} added, {len(changes['changed'])} changed, {len(changes['removed'])} removed"


def update(name, source, ref, check, dry_run, force=False, resolve=resolve, download=download):
    """Bring one source up to date. Returns whether it was behind."""
    destination = ROOT / source["destination"]
    commit = resolve(source["repository"], ref)
    behind = recorded_commit(destination) != commit

    if check or (not behind and not dry_run and not force):
        print(f"{name}: {'behind, upstream is at ' + commit[:7] if behind else 'up to date at ' + commit[:7]}")

        return behind

    files = files_of(download(source["repository"], commit), source.get("exclude", []))
    files[SOURCE_FILE] = (source_text(name, source, commit).encode(), False)
    changes = plan(destination, files)
    print(f"{name}: {summary(changes)} (commit {commit[:7]}, {len(files)} files, {sum(len(content) for content, _ in files.values()) // 1024} KiB)")

    if dry_run:
        for kind in ("added", "changed", "removed"):
            for path in changes[kind][:20]:
                print(f"  {kind}: {path}")

            if len(changes[kind]) > 20:
                print(f"  {kind}: ... and {len(changes[kind]) - 20} more")
    else:
        apply(destination, files, changes)

    return behind


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="sources as <owner>/<skill>; all of them when none is named")
    parser.add_argument("--ref", default="HEAD", help="a branch, tag or commit; the default branch when not given")
    parser.add_argument("--check", action="store_true", help="say which sources are behind and exit 1 if any is; change nothing")
    parser.add_argument("--dry-run", action="store_true", help="say what would change; change nothing")
    parser.add_argument("--force", action="store_true", help="copy again even when the commit is the one recorded, such as after a change of what is left out")
    args = parser.parse_args(argv)

    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    unknown = [name for name in args.names if name not in sources]

    if unknown:
        raise SystemExit(f"unknown source: {', '.join(unknown)}. Known: {', '.join(sources)}")

    behind = [update(name, sources[name], args.ref, args.check, args.dry_run, args.force) for name in args.names or sources]

    return 1 if args.check and any(behind) else 0


if __name__ == "__main__":
    sys.exit(main())
