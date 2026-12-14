import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location("fetch_skill", Path(__file__).with_name("fetch-skill.py"))
fetch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fetch)

COMMIT = "a" * 40
NEWER = "b" * 40
SOURCE = {"repository": "alice/motion-kit", "destination": "contributors/alice/skills/video/motion-kit", "license": "MIT", "exclude": ["README_*.md"]}


def tarball(files, symlinks=None, top="motion-kit-" + COMMIT, executable=("scripts/run.sh",)):
    """A tarball as GitHub makes it: everything in a folder named after the repository and the commit."""
    buffer = io.BytesIO()

    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for path, content in files.items():
            info = tarfile.TarInfo(f"{top}/{path}")
            info.size = len(content)
            info.mode = 0o755 if path in executable else 0o644
            tar.addfile(info, io.BytesIO(content))

        for path, target in (symlinks or {}).items():
            info = tarfile.TarInfo(f"{top}/{path}")
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)

    return buffer.getvalue()


UPSTREAM = {
    "SKILL.md": b"---\nname: motion-kit\n---\n",
    "LICENSE": b"MIT",
    "README.md": b"# Motion kit",
    "README_CN.md": b"# translated",
    "references/shots/camera/orbit.md": b"orbit",
    "demos/orbit/Orbit.tsx": b"export {}",
    "scripts/run.sh": b"#!/bin/sh",
    "assets/logo.png": b"\x89PNG",
    "assets/sound.mp3": b"ID3",
    ".github/workflows/ci.yml": b"on: push",
    ".gitignore": b"node_modules",
    "node_modules/pkg/index.js": b"x",
}


class WantedTest(unittest.TestCase):
    def test_copies_text_and_leaves_out_media_hidden_files_and_what_a_source_excludes(self):
        self.assertTrue(fetch.wanted("SKILL.md"))
        self.assertTrue(fetch.wanted("demos/orbit/Orbit.tsx"))
        self.assertTrue(fetch.wanted("assets/logo.svg"))
        for path in ["assets/logo.PNG", "a/b.mp3", "clip.webm", ".github/ci.yml", "a/.env", "node_modules/x.js", "a/__pycache__/x.py"]:
            self.assertFalse(fetch.wanted(path), path)
        self.assertFalse(fetch.wanted("README_CN.md", ["README_*.md"]))
        self.assertFalse(fetch.wanted("package-lock.json", ["package-lock.json"]))
        self.assertTrue(fetch.wanted("README.md", ["README_*.md"]))


class FilesOfTest(unittest.TestCase):
    def test_strips_the_folder_the_tarball_unpacks_into_and_does_not_follow_a_symlink(self):
        files = fetch.files_of(tarball(UPSTREAM, {"workbench/demosrc": "../demos"}), SOURCE["exclude"])

        self.assertEqual(
            sorted(files),
            ["LICENSE", "README.md", "SKILL.md", "demos/orbit/Orbit.tsx", "references/shots/camera/orbit.md", "scripts/run.sh"],
        )
        self.assertEqual(files["references/shots/camera/orbit.md"], (b"orbit", False))
        self.assertEqual(files["scripts/run.sh"], (b"#!/bin/sh", True))


class PlanTest(unittest.TestCase):
    def test_says_what_is_added_changed_and_removed_and_leaves_the_preview_of_the_site_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory)
            (destination / "references/shots/camera").mkdir(parents=True)
            (destination / "preview").mkdir()
            (destination / "SKILL.md").write_bytes(b"old")
            (destination / "LICENSE").write_bytes(b"MIT")
            (destination / "gone.md").write_bytes(b"removed upstream")
            (destination / "references/shots/camera/old.md").write_bytes(b"removed upstream")
            (destination / "preview/preview.json").write_text("{}")

            files = {"SKILL.md": (b"new", False), "LICENSE": (b"MIT", False), "references/shots/camera/orbit.md": (b"orbit", False), "run.sh": (b"#!/bin/sh", True)}
            changes = fetch.plan(destination, files)

            self.assertEqual(changes["added"], ["references/shots/camera/orbit.md", "run.sh"])
            self.assertEqual(changes["changed"], ["SKILL.md"])
            self.assertEqual(changes["removed"], ["gone.md", "references/shots/camera/old.md"])

            fetch.apply(destination, files, changes)

            self.assertEqual((destination / "SKILL.md").read_bytes(), b"new")
            self.assertEqual((destination / "references/shots/camera/orbit.md").read_bytes(), b"orbit")
            self.assertFalse((destination / "gone.md").exists())
            self.assertFalse((destination / "references/shots/camera/old.md").exists())
            self.assertEqual((destination / "preview/preview.json").read_text(), "{}")
            # A script stays executable, and a change of that alone is a change.
            self.assertTrue((destination / "run.sh").stat().st_mode & 0o100)
            self.assertFalse((destination / "SKILL.md").stat().st_mode & 0o100)
            self.assertEqual(fetch.plan(destination, files), {"added": [], "changed": [], "removed": []})
            (destination / "run.sh").chmod(0o644)
            self.assertEqual(fetch.plan(destination, files)["changed"], ["run.sh"])


class UpdateTest(unittest.TestCase):
    def run_update(self, root, commit, check=False, dry_run=False):
        downloaded = []

        def download(repository, ref):
            downloaded.append(ref)

            return tarball(UPSTREAM, top="motion-kit-" + ref)

        with mock.patch.object(fetch, "ROOT", root), mock.patch("builtins.print"):
            behind = fetch.update("alice/motion-kit", SOURCE, "HEAD", check, dry_run, resolve=lambda repository, ref: commit, download=download)

        return behind, downloaded

    def test_vendors_a_skill_records_its_commit_and_does_nothing_when_it_is_up_to_date(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / SOURCE["destination"]

            self.assertEqual(self.run_update(root, COMMIT), (True, [COMMIT]))
            self.assertTrue((destination / "SKILL.md").is_file())
            self.assertFalse((destination / "assets/logo.png").exists())
            self.assertEqual(fetch.recorded_commit(destination), COMMIT)
            source = (destination / "SOURCE.md").read_text()
            self.assertIn("https://github.com/alice/motion-kit", source)
            self.assertIn("License: MIT", source)

            # Up to date: nothing is downloaded.
            self.assertEqual(self.run_update(root, COMMIT), (False, []))

            # Unless it is asked for again, as after a change of what is left out.
            with mock.patch.object(fetch, "ROOT", root), mock.patch("builtins.print"):
                fetch.update("alice/motion-kit", SOURCE, "HEAD", False, False, True, resolve=lambda repository, ref: COMMIT, download=lambda repository, ref: tarball(UPSTREAM))

    def test_follows_upstream_when_it_moves(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / SOURCE["destination"]
            self.run_update(root, COMMIT)
            (destination / "stale.md").write_text("no longer upstream")
            (destination / "preview").mkdir()
            (destination / "preview/preview.json").write_text("{}")

            self.assertEqual(self.run_update(root, NEWER), (True, [NEWER]))
            self.assertEqual(fetch.recorded_commit(destination), NEWER)
            self.assertFalse((destination / "stale.md").exists())
            self.assertEqual((destination / "preview/preview.json").read_text(), "{}")

    def test_check_and_dry_run_change_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / SOURCE["destination"]

            self.assertEqual(self.run_update(root, COMMIT, check=True), (True, []))
            self.assertFalse(destination.exists())
            self.assertEqual(self.run_update(root, COMMIT, dry_run=True), (True, [COMMIT]))
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
