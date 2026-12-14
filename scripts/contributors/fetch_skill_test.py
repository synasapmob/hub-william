import importlib.util
import io
import json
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


LIBRARY = {
    "cards": "references/cards",
    "english": "gallery/i18n/en",
    "fields": {"summary": "一句话", "use": "适用", "duration": "时长", "energy": "能量", "category": "类别"},
    "categories": {"强调": {"id": "emphasis", "en": "Emphasis"}, "运镜": {"id": "camera", "en": "Camera moves"}},
}


def card(category="强调", extra=""):
    return f"---\nname: x\n一句话: 一笔画圈\n适用: \"就是这一点\"式的指认\n时长: 约3s\n能量: 中\n类别: {category}\n{extra}---\n\n## 意图\n".encode()


class LibraryIndexTest(unittest.TestCase):
    def files(self, **cards):
        return {f"references/cards/{name}.md": (content, False) for name, content in cards.items()}

    def test_makes_the_index_of_the_cards_in_the_order_of_the_categories_with_the_english_of_each(self):
        files = self.files(ring=card(), push=card("运镜"))
        files["gallery/i18n/en/ring.md"] = ("---\nname: ring\ntitle: One stroke circles the phrase\nusage: When the narration singles out one phrase\n---\n".encode(), False)
        files["references/cards/notes/draft.md"] = (b"not a card: it is in a folder", False)
        index = json.loads(fetch.library_index(files, LIBRARY))

        self.assertEqual(list(index["categories"]), ["emphasis", "camera"])
        self.assertEqual(index["categories"]["camera"], {"en": "Camera moves"})
        self.assertEqual([entry["name"] for entry in index["cards"]], ["push", "ring"])
        ring = index["cards"][1]
        self.assertEqual(ring["category"], "emphasis")
        # The English file replaces the summary and the use; the rest stays as the card says it.
        self.assertEqual((ring["summary"], ring["use"]), ("One stroke circles the phrase", "When the narration singles out one phrase"))
        self.assertEqual((ring["duration"], ring["energy"]), ("约3s", "中"))
        self.assertEqual(ring["source"], "references/cards/ring.md")
        self.assertEqual(ring["styles"], [{"key": "ring"}])
        # With no English file the card is read as it is, and a quote that opens the sentence is not taken for the quotes of the value.
        push = index["cards"][0]
        self.assertEqual((push["summary"], push["use"]), ("一笔画圈", "\"就是这一点\"式的指认"))

    def test_is_the_same_bytes_each_time(self):
        files = self.files(ring=card(), push=card("运镜"))

        self.assertEqual(fetch.library_index(files, LIBRARY), fetch.library_index(dict(reversed(list(files.items()))), LIBRARY))

    def test_names_the_card_that_lacks_a_field_or_is_in_a_category_it_does_not_know_and_a_folder_with_no_card(self):
        with self.assertRaisesRegex(SystemExit, "references/cards/a.md has no 能量"):
            fetch.library_index(self.files(a=card().replace("能量: 中\n".encode(), b"")), LIBRARY)
        with self.assertRaisesRegex(SystemExit, "references/cards/a.md is in the category '转场'"):
            fetch.library_index(self.files(a=card("转场")), LIBRARY)
        with self.assertRaisesRegex(SystemExit, "has no card"):
            fetch.library_index({"README.md": (b"x", False)}, LIBRARY)

    def test_a_source_with_a_library_gets_its_index_and_says_so_in_source_md(self):
        source = {**SOURCE, "library": LIBRARY}
        upstream = {**UPSTREAM, "references/cards/ring.md": card(), "references/cards/push.md": card("运镜")}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            with mock.patch.object(fetch, "ROOT", root), mock.patch("builtins.print"):
                fetch.update("alice/motion-kit", source, "HEAD", False, False, resolve=lambda repository, ref: COMMIT, download=lambda repository, ref: tarball(upstream))

            destination = root / source["destination"]

            self.assertEqual(len(json.loads((destination / "gallery/api/library.json").read_text())["cards"]), 2)
            self.assertIn("Made here: `gallery/api/library.json`", (destination / "SOURCE.md").read_text())


FILMS = {
    "category": {"id": "films", "en": "Films"},
    "data": "site/data.js",
    "fields": {"name": "{slug}", "summary": "{name_en} — {about_en}", "use": "{how_en}", "duration": "{dur} s · {fps} fps", "energy": "{w}×{h}", "source": "{promptFile}", "key": "{slug}"},
}


def films(*slugs, **drop):
    entries = [
        {"slug": slug, "name_en": slug.title(), "about_en": "About " + slug, "how_en": "How " + slug, "dur": 10, "fps": 24, "w": 1920, "h": 1080, "promptFile": f"prompts/{slug}.md"}
        for slug in slugs
    ]
    entries = [{key: value for key, value in entry.items() if key not in drop} for entry in entries]
    files = {"site/data.js": (("// generated\nwindow.FILMS = " + json.dumps(entries) + ";\n").encode(), False)}
    files.update({f"prompts/{slug}.md": (b"# prompt", False) for slug in slugs})

    return files


class FilmsIndexTest(unittest.TestCase):
    def test_makes_the_index_from_a_data_file_with_a_template_for_each_field(self):
        index = json.loads(fetch.library_index(films("b-style", "a-style"), FILMS))

        self.assertEqual(index["categories"], {"films": {"en": "Films"}})
        self.assertEqual([card["name"] for card in index["cards"]], ["a-style", "b-style"])
        self.assertEqual(
            index["cards"][0],
            {
                "name": "a-style",
                "category": "films",
                "summary": "A-Style — About a-style",
                "use": "How a-style",
                "duration": "10 s · 24 fps",
                "energy": "1920×1080",
                "source": "prompts/a-style.md",
                "styles": [{"key": "a-style"}],
            },
        )

    def test_names_what_is_wrong_with_the_data_file(self):
        with self.assertRaisesRegex(SystemExit, "site/data.js is not in the repository"):
            fetch.library_index({}, FILMS)
        with self.assertRaisesRegex(SystemExit, "'a' has no 'how_en'"):
            fetch.library_index(films("a", how_en=None), FILMS)
        with self.assertRaisesRegex(SystemExit, "names prompts/a.md, which is not in the repository"):
            fetch.library_index({"site/data.js": films("a")["site/data.js"]}, FILMS)
        with self.assertRaisesRegex(SystemExit, "has no list I can read"):
            fetch.library_index({"site/data.js": (b"window.FILMS = nothing", False)}, FILMS)
        with self.assertRaisesRegex(SystemExit, "lists nothing"):
            fetch.library_index(films(), FILMS)


class OverlayTest(unittest.TestCase):
    def source(self, overlay):
        return {**SOURCE, "overlay": overlay}

    def test_adds_the_files_of_a_folder_of_this_repository_and_says_so_in_source_md(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "overlays/kit").mkdir(parents=True)
            (root / "overlays/kit/SKILL.md").write_text("---\nname: kit\n---\n")
            source = self.source("overlays/kit")
            upstream = {key: value for key, value in UPSTREAM.items() if key != "SKILL.md"}

            with mock.patch.object(fetch, "ROOT", root), mock.patch("builtins.print") as printed:
                fetch.update("alice/motion-kit", source, "HEAD", False, False, resolve=lambda repository, ref: COMMIT, download=lambda repository, ref: tarball(upstream))

            destination = root / source["destination"]

            self.assertEqual((destination / "SKILL.md").read_text(), "---\nname: kit\n---\n")
            self.assertIn("Added by this repository, not upstream's: `SKILL.md`", (destination / "SOURCE.md").read_text())
            self.assertFalse(any("replaces" in str(call) for call in printed.call_args_list))

            # A file upstream has too is replaced, and the run says so.
            with mock.patch.object(fetch, "ROOT", root), mock.patch("builtins.print") as printed:
                fetch.update("alice/motion-kit", source, "HEAD", False, False, True, resolve=lambda repository, ref: COMMIT, download=lambda repository, ref: tarball(UPSTREAM))

            self.assertEqual((destination / "SKILL.md").read_text(), "---\nname: kit\n---\n")
            self.assertTrue(any("SKILL.md of the overlay replaces the one of upstream" in str(call) for call in printed.call_args_list))

    def test_stops_when_the_folder_is_not_there(self):
        with tempfile.TemporaryDirectory() as directory, mock.patch.object(fetch, "ROOT", Path(directory)):
            with self.assertRaisesRegex(SystemExit, "overlays/missing is not a folder of this repository"):
                fetch.overlay_files(self.source("overlays/missing"))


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
