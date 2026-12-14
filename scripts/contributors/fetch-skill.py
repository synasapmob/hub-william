#!/usr/bin/env python3
"""Vendor the skills of contributors that live in a repository of their own.

A skill is copied into `contributors/<owner>/skills/<category>/<skill>/` so that
the site can publish and zip it (`scripts/vite/catalog-endpoint.ts`). Run this
again when upstream moves, and the folder follows: files that are new appear,
files that changed are replaced, and files that are gone are removed, so nobody
has to find them by hand. The sources are listed in `sources.json`.

A source that is a library of references (a folder of cards, each a recipe with its own clip) can say so with `library`: the script then writes the
index the pages read, `gallery/api/library.json`, from the cards it has just copied, so that it follows upstream like the rest.

A source whose repository is not a skill yet (it has no `SKILL.md`) can say what to add with `overlay`: a folder of this repository whose files are copied
over the vendored ones, so the skill has the file it lacks and still follows upstream. The index of a library can also be made from a data file of
the repository (`library.data`) when it has no folder of cards.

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
# The index of a library of references, which the pages read (`skills-shots-service.ts`); it is made here when upstream does not have one.
LIBRARY_FILE = "gallery/api/library.json"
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


def frontmatter(text):
    """The `key: value` lines between the two `---` of a markdown file, by key. A value is the rest of the line, unquoted if it is wholly in quotes."""
    head = text.split("\n---", 1)[0].removeprefix("---").strip("\n")
    fields = {}

    for line in head.split("\n"):
        found = re.match(r"^([^\s:]+):\s*(.*)$", line)

        if found:
            value = found.group(2).strip()

            if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'" and value[0] not in value[1:-1]:
                value = value[1:-1]

            fields[found.group(1)] = value

    return fields


def library_index(files, library):
    """The index of a library of references, from its cards: `gallery/api/library.json`, as the pages read it.

    A card is `<cards>/<name>.md`; its fields are the ones its frontmatter names in `fields`, and what the English file of the same name has (`english`)
    replaces the summary and the use. A card that lacks a field, or is in a category the source does not name, stops the script and is named."""
    if "data" in library:
        return films_index(files, library)

    folder = library["cards"].rstrip("/") + "/"
    fields = library["fields"]
    categories = library["categories"]
    cards = []

    for path in sorted(files):
        if not (path.startswith(folder) and path.endswith(".md") and "/" not in path[len(folder):]):
            continue

        name = path[len(folder):-3]
        card = frontmatter(files[path][0].decode("utf-8"))
        english = files.get(f"{library['english'].rstrip('/')}/{name}.md") if library.get("english") else None
        translated = frontmatter(english[0].decode("utf-8")) if english else {}
        missing = [field for field in fields.values() if not card.get(field)]

        if missing:
            raise SystemExit(f"{path} has no {', '.join(missing)} in its frontmatter.")
        if card[fields["category"]] not in categories:
            raise SystemExit(f"{path} is in the category {card[fields['category']]!r}, which `library.categories` does not name.")

        cards.append({
            "name": name,
            "category": categories[card[fields["category"]]]["id"],
            "summary": translated.get("title") or card[fields["summary"]],
            "use": translated.get("usage") or card[fields["use"]],
            "duration": card[fields["duration"]],
            "energy": card[fields["energy"]],
            "source": path,
            "styles": [{"key": name}],
        })

    if not cards:
        raise SystemExit(f"{folder} has no card.")

    index = {
        "generatedBy": "scripts/contributors/fetch-skill.py",
        "categories": {value["id"]: {"en": value["en"]} for value in categories.values()},
        "cards": cards,
    }

    return (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()


def overlay_files(source):
    """The files of this repository that a source adds to its folder, by path in it: a folder of `ROOT`, as `overlay` names it."""
    folder = ROOT / source["overlay"]

    if not folder.is_dir():
        raise SystemExit(f"{source['overlay']} is not a folder of this repository.")

    return {
        path.relative_to(folder).as_posix(): (path.read_bytes(), bool(path.stat().st_mode & 0o100))
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


def films_index(files, library):
    """The index of a library whose references are listed by a data file of the repository, `window.X = [ … ]`, one object each.

    Each field of a card is a template over the keys of the object (`{name_en} — {about_en}`). A reference that lacks a key, or whose `source` is not
    a file of the repository, stops the script and is named."""
    path = library["data"]

    if path not in files:
        raise SystemExit(f"{path} is not in the repository.")

    text = files[path][0].decode("utf-8")

    try:
        films = json.loads(text[text.index("["): text.rindex("]") + 1])
    except ValueError as cause:
        raise SystemExit(f"{path} has no list I can read: {cause}") from cause

    templates = library["fields"]
    category = library["category"]
    cards = []

    for film in films:
        try:
            card = {field: template.format(**film) for field, template in templates.items()}
        except KeyError as cause:
            raise SystemExit(f"{path}: {film.get('slug', film)!r} has no {cause} for the fields of `library`.") from cause

        if card["source"] not in files:
            raise SystemExit(f"{path}: {card['name']} names {card['source']}, which is not in the repository.")

        cards.append({
            "name": card["name"],
            "category": category["id"],
            "summary": card["summary"],
            "use": card["use"],
            "duration": card["duration"],
            "energy": card["energy"],
            "source": card["source"],
            "styles": [{"key": card["key"]}],
        })

    if not cards:
        raise SystemExit(f"{path} lists nothing.")

    index = {
        "generatedBy": "scripts/contributors/fetch-skill.py",
        "categories": {category["id"]: {"en": category["en"]}},
        "cards": sorted(cards, key=lambda card: card["name"]),
    }

    return (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode()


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
        + (
            f"- Made here: `{LIBRARY_FILE}`, the index of its cards, from `{source['library'].get('cards') or source['library']['data']}`; not upstream's.\n"
            if source.get("library")
            else ""
        )
        + (
            f"- Added by this repository, not upstream's: {', '.join(f'`{path}`' for path in sorted(overlay_files(source)))} (from `{source['overlay']}`).\n"
            if source.get("overlay")
            else ""
        )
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
    if source.get("overlay"):
        for path, entry in overlay_files(source).items():
            if path in files:
                print(f"{name}: {path} of the overlay replaces the one of upstream")

            files[path] = entry

    if source.get("library"):
        files[LIBRARY_FILE] = (library_index(files, source["library"]), False)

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
