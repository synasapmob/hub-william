"""The files the site serves at its root, and where each is in the repository: read from scripts/served/served-site-files.json, the file that the build of the frontend
reads too, so a test looks for a file where the site gets it from."""
import json
import shutil
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]
MANIFEST = REPOSITORY / "scripts" / "served" / "served-site-files.json"


def skipped(parts):
    """What a folder of the repository does not give to the site: dotfiles and what Python leaves behind."""
    return any(part.startswith(".") or part == "__pycache__" for part in parts) or parts[-1].endswith(".pyc")


def listed():
    """[(address, path)] as the manifest lists them, folders expanded: the same address twice is kept twice, for a test to find."""
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    found = []

    for address, source in files.items():
        path = REPOSITORY / source

        if address.endswith("/"):
            found += [(address + inside.relative_to(path).as_posix(), inside) for inside in sorted(path.rglob("*")) if inside.is_file() and not skipped(inside.relative_to(path).parts)]
        else:
            found.append((address, path))

    return found


def served():
    """{address: path of the file}"""
    return dict(listed())


def materialize(directory):
    """The site as it is served, in `directory`: each file at its address (copied)."""
    for address, path in listed():
        target = Path(directory) / address

        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)

    return Path(directory)
