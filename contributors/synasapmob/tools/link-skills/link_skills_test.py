"""Exercise the skills link scripts against a temporary home, never the real one."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile


REPOSITORY = Path(__file__).resolve().parents[4]
CONTRIBUTOR = REPOSITORY / "contributors" / "synasapmob"
SKILLS = CONTRIBUTOR / "skills"
LINK = CONTRIBUTOR / "tools" / "link-skills" / "link.sh"
UNLINK = CONTRIBUTOR / "tools" / "link-skills" / "unlink.sh"
# A skill sits in a category folder: skills/<category>/<skill>/SKILL.md.
SKILL_FOLDERS = {path.parent.name: path.parent for path in SKILLS.glob("*/*/SKILL.md")}
SKILL_NAMES = sorted(SKILL_FOLDERS)

# The shared rules as they shipped before link.sh kept a record of what it installed.
LEGACY_RULES = """# Global agent rules

Rules that every agent follows in every session.

## Memory

- Never save memory on your own initiative. Do not write to `AGENTS.md`, to notes files,
  or to any memory store unless the task itself requires it.
- When you learn something worth keeping, do not save it. Add one short notice at the very
  end of your reply: what you learned, where you would save it, and ask whether to keep it.
- Save only after the user agrees. If they decline, drop it and do not propose it again.
"""


def run(script, home, *args, **env):
    environment = {
        key: value
        for key, value in os.environ.items()
        if key not in ("AGENTS_HOME", "HUB_WILLIAM_ORIGIN")
    }
    environment["HOME"] = str(home)
    environment.update({key: str(value) for key, value in env.items()})
    return subprocess.run(
        ["bash", str(script), *args],
        env=environment,
        capture_output=True,
        text=True,
    )


def write_zip(target):
    """Write the zip the catalogue publishes: repository-relative entries."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w") as archive:
        for path in sorted(SKILLS.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(REPOSITORY).as_posix())
    return target


class LinkSkillsTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name) / "home"
        self.home.mkdir()
        self.agents = self.home / ".agents"

    def link(self, *args, **env):
        result = run(LINK, self.home, "--path", str(SKILLS), *args, **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_the_published_skills_are_the_ones_installed(self):
        self.assertEqual(
            SKILL_NAMES,
            [
                "frontend-convention",
                "linear-task-scope",
                "mock-data",
                "cli-conventions",
            ],
        )

    def test_a_skill_name_is_used_once_because_the_install_is_flat(self):
        names = [path.parent.name for path in SKILLS.glob("*/*/SKILL.md")]

        self.assertEqual(len(names), len(set(names)))

    def test_installs_skills_and_rules_into_agents_home(self):
        self.link()

        for name in SKILL_NAMES:
            self.assertEqual(
                (self.agents / "skills" / name / "SKILL.md").read_text(),
                (SKILL_FOLDERS[name] / "SKILL.md").read_text(),
            )
        self.assertEqual(
            (self.agents / "AGENTS.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )
        self.assertFalse((self.agents / "skills" / "rules").exists())
        for category in {folder.parent.name for folder in SKILL_FOLDERS.values()}:
            self.assertFalse((self.agents / "skills" / category).exists(), category)

    def test_links_only_where_an_agent_does_not_read_agents_home(self):
        for folder in (".claude", ".codex", ".dsh"):
            (self.home / folder).mkdir()

        self.link()

        agents_rules = str(self.agents / "AGENTS.md")
        for name in SKILL_NAMES:
            # Claude Code ignores ~/.agents, so it gets its own skill links.
            link = self.home / ".claude" / "skills" / name
            self.assertEqual(os.readlink(link), str(self.agents / "skills" / name))
            # Codex and DSH read ~/.agents/skills, so linking would only repeat it.
            self.assertFalse((self.home / ".codex" / "skills" / name).exists())
            self.assertFalse((self.home / ".dsh" / "skills" / name).exists())
        self.assertEqual(os.readlink(self.home / ".claude" / "CLAUDE.md"), agents_rules)
        # Codex reads its rules from ~/.codex; DSH reads ~/.agents/AGENTS.md.
        self.assertEqual(os.readlink(self.home / ".codex" / "AGENTS.md"), agents_rules)
        self.assertFalse((self.home / ".dsh" / "AGENTS.md").exists())

    def test_agents_that_are_not_installed_get_no_folder(self):
        self.link()

        for folder in (".claude", ".codex", ".dsh", ".gemini"):
            self.assertFalse((self.home / folder).exists())

    def test_links_agy_into_its_own_global_folders(self):
        (self.home / ".gemini" / "config").mkdir(parents=True)

        self.link()

        for name in SKILL_NAMES:
            link = self.home / ".gemini" / "config" / "skills" / name
            self.assertEqual(os.readlink(link), str(self.agents / "skills" / name))
        self.assertEqual(
            os.readlink(self.home / ".gemini" / "AGENTS.md"),
            str(self.agents / "AGENTS.md"),
        )

    def test_running_twice_changes_nothing(self):
        self.link()
        self.link()

        self.assertFalse((self.agents / ".backups").exists())
        self.assertFalse((self.agents / "AGENTS.hub-william.md").exists())

    def test_the_preview_folder_of_a_skill_is_for_the_site_and_is_not_installed(self):
        self.link()

        for name in SKILL_NAMES:
            self.assertFalse((self.agents / "skills" / name / "preview").exists(), name)

    def test_a_skill_with_a_preview_folder_is_installed_without_it_and_is_not_changed_by_it(self):
        source = Path(self.directory.name) / "skills" / "devops" / "demo"
        (source / "preview").mkdir(parents=True)
        (source / "SKILL.md").write_text("---\nname: demo\ndescription: Demo.\n---\n\n# Demo\n")
        (source / "references").mkdir()
        (source / "references" / "preview").mkdir()
        (source / "references" / "preview" / "kept.md").write_text("a reference named preview\n")
        (source / "preview" / "preview.json").write_text('{"video":"https://example.com/demo.mp4"}')

        for _ in range(2):
            result = run(LINK, self.home, "--path", str(source.parents[1]))
            self.assertEqual(result.returncode, 0, result.stderr)

        installed = self.agents / "skills" / "demo"
        self.assertTrue((installed / "SKILL.md").is_file())
        self.assertFalse((installed / "preview").exists())
        self.assertTrue((installed / "references" / "preview" / "kept.md").is_file())
        self.assertFalse((self.agents / ".backups").exists())

    def test_a_changed_skill_is_backed_up_outside_the_skills_folder(self):
        self.link()
        (self.agents / "skills" / "mock-data" / "SKILL.md").write_text("mine")

        self.link()

        backups = list((self.agents / ".backups").glob("*/mock-data/SKILL.md"))
        self.assertEqual([path.read_text() for path in backups], ["mine"])
        self.assertEqual(
            (self.agents / "skills" / "mock-data" / "SKILL.md").read_text(),
            (SKILL_FOLDERS["mock-data"] / "SKILL.md").read_text(),
        )

    def test_your_own_skills_and_rules_are_never_overwritten(self):
        (self.agents / "skills" / "mine").mkdir(parents=True)
        (self.agents / "skills" / "mine" / "SKILL.md").write_text("mine")
        (self.agents / "AGENTS.md").write_text("my rules")

        self.link()

        self.assertEqual((self.agents / "skills" / "mine" / "SKILL.md").read_text(), "mine")
        self.assertEqual((self.agents / "AGENTS.md").read_text(), "my rules")
        self.assertEqual(
            (self.agents / "AGENTS.hub-william.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )

    def link_from(self, source, **env):
        result = run(LINK, self.home, "--path", str(source), **env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def skills_with_rules(self, rules):
        """A copy of the Skills folder whose shared rules read `rules`."""
        copy = Path(self.directory.name) / "older" / "skills"
        shutil.copytree(SKILLS, copy)
        (copy / "rules" / "AGENTS.md").write_text(rules)
        return copy

    def test_linking_again_updates_rules_you_have_not_edited(self):
        self.link_from(self.skills_with_rules("old rules\n"))
        self.assertEqual((self.agents / "AGENTS.md").read_text(), "old rules\n")

        result = self.link()

        self.assertEqual(
            (self.agents / "AGENTS.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )
        backups = list((self.agents / ".backups").glob("*/AGENTS.md"))
        self.assertEqual([path.read_text() for path in backups], ["old rules\n"])
        self.assertIn("updated " + str(self.agents / "AGENTS.md"), result.stdout)
        self.assertFalse((self.agents / "AGENTS.hub-william.md").exists())

    def test_rules_you_edited_after_installing_are_kept(self):
        self.link_from(self.skills_with_rules("old rules\n"))
        (self.agents / "AGENTS.md").write_text("old rules\nmine\n")

        self.link()

        self.assertEqual((self.agents / "AGENTS.md").read_text(), "old rules\nmine\n")
        self.assertEqual(
            (self.agents / "AGENTS.hub-william.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )
        self.assertFalse((self.agents / ".backups").exists())

    def test_rules_from_before_the_record_existed_are_updated(self):
        self.agents.mkdir()
        (self.agents / "AGENTS.md").write_text(LEGACY_RULES)

        self.link()

        self.assertEqual(
            (self.agents / "AGENTS.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )
        backups = list((self.agents / ".backups").glob("*/AGENTS.md"))
        self.assertEqual([path.read_text() for path in backups], [LEGACY_RULES])

    def test_the_legacy_hash_in_link_sh_is_the_hash_of_that_copy(self):
        self.assertIn(hashlib.sha256(LEGACY_RULES.encode()).hexdigest(), LINK.read_text())

    def test_a_symlinked_rules_file_is_kept(self):
        mine = Path(self.directory.name) / "my-rules.md"
        mine.write_text(LEGACY_RULES)
        self.agents.mkdir()
        (self.agents / "AGENTS.md").symlink_to(mine)

        self.link()

        self.assertTrue((self.agents / "AGENTS.md").is_symlink())
        self.assertEqual(mine.read_text(), LEGACY_RULES)

    def test_a_copy_left_beside_the_rules_is_removed_once_they_are_updated(self):
        self.agents.mkdir()
        (self.agents / "AGENTS.md").write_text(LEGACY_RULES)
        shipped = (SKILLS / "rules" / "AGENTS.md").read_text()
        (self.agents / "AGENTS.hub-william.md").write_text(shipped)

        self.link()

        self.assertFalse((self.agents / "AGENTS.hub-william.md").exists())

    def test_an_existing_agent_file_is_left_as_it_is(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "CLAUDE.md").write_text("mine")

        result = self.link()

        self.assertEqual((self.home / ".claude" / "CLAUDE.md").read_text(), "mine")
        self.assertIn("@" + str(self.agents / "AGENTS.md"), result.stdout)

    def test_refuses_to_write_through_a_symlinked_skills_folder(self):
        elsewhere = Path(self.directory.name) / "elsewhere"
        elsewhere.mkdir()
        self.agents.mkdir()
        (self.agents / "skills").symlink_to(elsewhere)

        result = run(LINK, self.home, "--path", str(SKILLS))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("symlink", result.stderr)
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_a_path_installs_from_your_own_zip_and_fetches_nothing(self):
        mine = write_zip(Path(self.directory.name) / "Downloads" / "skills.zip")

        result = run(
            LINK, self.home, "--path=" + str(mine), HUB_WILLIAM_ORIGIN="file:///nowhere"
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in SKILL_NAMES:
            self.assertTrue((self.agents / "skills" / name / "SKILL.md").is_file())

    def test_a_path_can_be_the_folder_you_unzipped_it_into(self):
        mine = write_zip(Path(self.directory.name) / "skills.zip")
        unzipped = Path(self.directory.name) / "unzipped"
        with zipfile.ZipFile(mine) as archive:
            archive.extractall(unzipped)

        result = run(LINK, self.home, "--path=" + str(unzipped))

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in SKILL_NAMES:
            self.assertTrue((self.agents / "skills" / name / "SKILL.md").is_file())

    def test_the_zip_of_one_skill_installs_that_skill_alone(self):
        skill = SKILL_FOLDERS["mock-data"]
        mine = Path(self.directory.name) / "Downloads" / "mock-data.zip"
        mine.parent.mkdir(parents=True)
        with zipfile.ZipFile(mine, "w") as archive:
            for path in sorted(skill.rglob("*")):
                if path.is_file():
                    archive.write(path, (Path(skill.name) / path.relative_to(skill)).as_posix())

        result = run(LINK, self.home, "--path=" + str(mine))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(path.name for path in (self.agents / "skills").iterdir()), ["mock-data"])

    def test_a_path_can_be_given_as_a_separate_argument(self):
        result = run(LINK, self.home, "--path", str(SKILLS))

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.agents / "AGENTS.md").is_file())

    def test_a_leading_tilde_in_the_path_means_your_home(self):
        write_zip(self.home / "Downloads" / "skills.zip")

        result = run(LINK, self.home, "--path=~/Downloads/skills.zip")

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in SKILL_NAMES:
            self.assertTrue((self.agents / "skills" / name / "SKILL.md").is_file())

    def test_a_path_that_does_not_exist_stops_without_installing(self):
        result = run(LINK, self.home, "--path=" + str(self.home / "missing.zip"))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not found", result.stderr)
        self.assertFalse(self.agents.exists())

    def test_a_file_that_is_not_a_zip_stops_without_installing(self):
        notes = self.home / "notes.txt"
        notes.write_text("hello")

        result = run(LINK, self.home, "--path=" + str(notes))

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a SKILL.md, a folder or a zip file", result.stderr)
        self.assertFalse(self.agents.exists())

    def test_unlink_removes_what_was_installed_and_nothing_else(self):
        (self.home / ".claude").mkdir()
        (self.home / ".codex").mkdir()
        (self.home / ".gemini" / "config").mkdir(parents=True)
        (self.agents / "skills" / "mine").mkdir(parents=True)
        (self.agents / "skills" / "mine" / "SKILL.md").write_text("mine")
        self.link()

        result = run(UNLINK, self.home)

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in SKILL_NAMES:
            self.assertFalse((self.agents / "skills" / name).exists())
            self.assertFalse((self.home / ".codex" / "skills" / name).is_symlink())
            self.assertTrue(
                list((self.agents / ".backups").glob("*/" + name + "/SKILL.md"))
            )
        self.assertFalse((self.home / ".claude" / "CLAUDE.md").is_symlink())
        self.assertFalse((self.home / ".claude" / "skills" / SKILL_NAMES[0]).is_symlink())
        self.assertFalse((self.home / ".codex" / "AGENTS.md").is_symlink())
        self.assertFalse((self.home / ".gemini" / "AGENTS.md").is_symlink())
        self.assertFalse(
            (self.home / ".gemini" / "config" / "skills" / SKILL_NAMES[0]).is_symlink()
        )
        self.assertTrue((self.agents / "AGENTS.md").is_file())
        self.assertEqual((self.agents / "skills" / "mine" / "SKILL.md").read_text(), "mine")
        self.assertFalse((self.agents / ".hub-william-skills").exists())

    def test_unlink_with_nothing_installed_is_harmless(self):
        result = run(UNLINK, self.home)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nothing to remove", result.stdout)


def make_skill(root, owner, category, name, description="Does a thing.", front=None):
    """Write a skill the way the repository files it: contributors/<owner>/skills/<category>/<name>."""
    folder = root / "contributors" / owner / "skills" / category / name
    folder.mkdir(parents=True)
    head = front if front is not None else f"name: {name}\ndescription: {description}"
    (folder / "SKILL.md").write_text(f"---\n{head}\n---\n\n# {name}\n")
    return folder


def publish(root, site):
    """Write what the build publishes for the skills under root: catalog/skills.tsv, the zip of each skill (skills/@<owner>/<skill>.zip) with its folder at the top, and the shared rules (skills/@synasapmob/rules/AGENTS.md)."""
    rows = []
    for skill_md in sorted(root.glob("contributors/*/skills/*/*/SKILL.md")):
        folder = skill_md.parent
        owner, category, name = folder.parents[2].name, folder.parent.name, folder.name
        archive = site / "skills" / f"@{owner}" / f"{name}.zip"
        archive.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive, "w") as bundle:
            for path in sorted(folder.rglob("*")):
                if path.is_file():
                    bundle.write(path, (Path(name) / path.relative_to(folder)).as_posix())
        rows.append(f"@{owner}/{name}\t{category}\tDoes a thing.")
    (site / "catalog").mkdir(parents=True, exist_ok=True)
    (site / "catalog" / "skills.tsv").write_text("\n".join(rows) + "\n")
    rules = site / "skills" / "@synasapmob" / "rules" / "AGENTS.md"
    rules.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(SKILLS / "rules" / "AGENTS.md", rules)


NO_CLASH = (
    ("synasapmob", "frontend", "mock-data"),
    ("synasapmob", "devops", "cli-conventions"),
    ("alice", "devops", "deploy"),
    ("alice", "devops", "lint"),
)
CLASH = NO_CLASH + (("bob", "devops", "deploy"),)


class HubSkillsTest(unittest.TestCase):
    """Install from Hub William by what the Skills page calls a skill, from a site built the way the build builds it."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.agents = self.home / ".agents"
        self.sites = 0

    def hub(self, skills=NO_CLASH):
        self.sites += 1
        repo = self.base / f"repo{self.sites}"
        site = self.base / f"site{self.sites}"
        for owner, category, name in skills:
            make_skill(repo, owner, category, name)
        publish(repo, site)
        return site

    def link(self, site, *args):
        return run(LINK, self.home, *args, HUB_WILLIAM_ORIGIN=site.as_uri())

    def installed(self):
        skills = self.agents / "skills"
        return sorted(path.name for path in skills.iterdir()) if skills.exists() else []

    def manifest(self):
        return sorted((self.agents / ".hub-william-skills").read_text().splitlines())

    def assertRefused(self, result, *words):
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for word in words:
            self.assertIn(word, result.stderr)

    def test_lists_what_hub_william_has_and_installs_nothing(self):
        result = self.link(self.hub(), "--list")

        self.assertEqual(result.returncode, 0, result.stderr)
        for full in ("@synasapmob/mock-data", "@alice/deploy", "@alice/lint"):
            self.assertIn(full, result.stdout)
        self.assertFalse(self.agents.exists())

    def test_a_skill_is_asked_for_by_its_owner_and_its_name(self):
        result = self.link(self.hub(), "@synasapmob/mock-data")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["mock-data"])
        self.assertTrue((self.agents / "skills" / "mock-data" / "SKILL.md").is_file())
        self.assertEqual(self.manifest(), ["mock-data\tsynasapmob"])

    def test_asking_for_one_skill_leaves_the_shared_rules_alone(self):
        self.link(self.hub(), "@synasapmob/mock-data")

        self.assertFalse((self.agents / "AGENTS.md").exists())

    def test_several_skills_of_different_contributors_in_one_command(self):
        result = self.link(self.hub(), "@synasapmob/mock-data", "@alice/deploy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "mock-data"])
        self.assertEqual(self.manifest(), ["deploy\talice", "mock-data\tsynasapmob"])

    def test_a_contributor_is_asked_for_as_at_owner_and_only_theirs_are_installed(self):
        result = self.link(self.hub(), "@alice")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "lint"])

    def test_asking_twice_for_the_same_skill_installs_it_once(self):
        result = self.link(self.hub(), "@alice", "@alice/deploy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "lint"])

    def test_without_a_skill_it_installs_every_skill_of_hub_william_and_the_shared_rules(self):
        result = self.link(self.hub())

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "lint", "mock-data", "cli-conventions"])
        self.assertEqual(
            (self.agents / "AGENTS.md").read_text(),
            (SKILLS / "rules" / "AGENTS.md").read_text(),
        )

    def test_a_name_without_its_owner_is_refused(self):
        result = self.link(self.hub(), "deploy")

        self.assertRefused(result, "owner/skill")
        self.assertFalse(self.agents.exists())

    def test_a_skill_or_a_contributor_without_its_at_is_refused_with_the_way_to_ask_for_it(self):
        site = self.hub()

        result = self.link(site, "synasapmob/mock-data")

        self.assertRefused(result, 'needs its @', "@synasapmob/mock-data")
        self.assertFalse(self.agents.exists())

        result = self.link(site, "alice")

        self.assertRefused(result, "@owner/skill")
        self.assertFalse(self.agents.exists())

    def test_the_list_names_every_skill_with_its_at(self):
        result = self.link(self.hub(), "--list")

        names = [line.split()[0] for line in result.stdout.splitlines()]
        self.assertEqual(names, ["@alice/deploy", "@alice/lint", "@synasapmob/cli-conventions", "@synasapmob/mock-data"])

    def test_what_hub_william_does_not_have_is_refused_and_nothing_is_installed(self):
        site = self.hub()

        for request, word in (
            ("@alice/nope", "no skill @alice/nope"),
            ("@carol", "no skills of @carol"),
            ("@alice/deploy/extra", "owner/skill"),
            ("@", "contributor"),
            ("../x/y", "owner/skill"),
        ):
            result = self.link(site, "@synasapmob/mock-data", request)

            self.assertRefused(result, word)
            self.assertFalse(self.agents.exists(), request)

    def test_two_skills_with_one_name_in_one_command_stop_it_before_anything_is_installed(self):
        result = self.link(self.hub(CLASH), "@synasapmob/mock-data", "@alice/deploy", "@bob/deploy")

        self.assertRefused(result, 'cannot inject two skills named "deploy" at once', "@alice/deploy and @bob/deploy", "Nothing was installed")
        self.assertFalse(self.agents.exists())

    def test_installing_every_skill_stops_when_two_contributors_have_one_name(self):
        result = self.link(self.hub(CLASH))

        self.assertRefused(result, 'cannot inject two skills named "deploy" at once')
        self.assertFalse(self.agents.exists())

    def test_a_contributor_with_no_clash_can_still_be_asked_for_on_a_site_that_has_one(self):
        result = self.link(self.hub(CLASH), "@bob", "@alice/lint")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "lint"])

    def test_a_name_installed_from_one_contributor_is_not_taken_by_another(self):
        site = self.hub(CLASH)
        self.link(site, "@alice/deploy")
        before = (self.agents / "skills" / "deploy" / "SKILL.md").read_text()

        result = self.link(site, "@bob/deploy", "@synasapmob/mock-data")

        self.assertRefused(result, 'cannot inject "deploy" from @bob', "already installed from @alice", "unlink.sh deploy", "Nothing was installed")
        self.assertEqual((self.agents / "skills" / "deploy" / "SKILL.md").read_text(), before)
        self.assertEqual(self.installed(), ["deploy"])
        self.assertEqual(self.manifest(), ["deploy\talice"])

    def test_the_name_can_be_taken_once_the_first_is_removed_with_unlink(self):
        site = self.hub(CLASH)
        self.link(site, "@alice/deploy", "@alice/lint")

        removed = run(UNLINK, self.home, "deploy")
        result = self.link(site, "@bob/deploy")

        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["deploy", "lint"])
        self.assertEqual(self.manifest(), ["deploy\tbob", "lint\talice"])

    def test_the_same_contributors_skill_is_updated_with_the_old_copy_kept(self):
        site = self.hub()
        self.link(site, "@alice/deploy")
        installed = self.agents / "skills" / "deploy" / "SKILL.md"
        installed.write_text(installed.read_text() + "\nedited by me\n")

        result = self.link(site, "@alice/deploy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("edited by me", installed.read_text())
        self.assertTrue(list((self.agents / ".backups").glob("*/deploy/SKILL.md")))

    def test_what_an_earlier_link_installed_with_no_source_counts_as_synasapmob(self):
        site = self.hub()
        (self.agents / "skills" / "lint").mkdir(parents=True)
        (self.agents / "skills" / "lint" / "SKILL.md").write_text("old")
        (self.agents / ".hub-william-skills").write_text("lint\n")

        result = self.link(site, "@alice/lint")

        self.assertRefused(result, "already installed from @synasapmob")
        self.assertEqual((self.agents / "skills" / "lint" / "SKILL.md").read_text(), "old")

    def test_a_download_that_fails_leaves_your_skills_as_they_were(self):
        site = self.hub()
        (site / "skills" / "@alice" / "lint.zip").unlink()

        result = self.link(site, "@synasapmob/mock-data", "@alice/lint")

        self.assertRefused(result, "could not download")
        self.assertFalse(self.agents.exists())

    def test_a_zip_that_names_its_skill_differently_is_refused(self):
        site = self.hub()
        archive = site / "skills" / "@alice" / "lint.zip"
        archive.unlink()
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.writestr("lint/SKILL.md", "---\nname: other\ndescription: x\n---\n")

        result = self.link(site, "@alice/lint")

        self.assertRefused(result, "named differently")
        self.assertFalse(self.agents.exists())

    def test_unlink_with_a_name_removes_that_skill_alone_and_leaves_the_rules(self):
        site = self.hub()
        self.link(site)

        result = run(UNLINK, self.home, "@alice/deploy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["lint", "mock-data", "cli-conventions"])
        self.assertEqual(self.manifest(), ["lint\talice", "mock-data\tsynasapmob", "cli-conventions\tsynasapmob"])
        self.assertTrue((self.agents / "AGENTS.md").is_file())
        self.assertTrue(list((self.agents / ".backups").glob("*/deploy/SKILL.md")))

    def test_unlink_says_when_a_name_was_not_installed_by_link(self):
        self.link(self.hub(), "@alice/lint")

        result = run(UNLINK, self.home, "nope")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("nope was not installed by link.sh", result.stdout)
        self.assertEqual(self.installed(), ["lint"])

    def test_unlink_removes_what_an_earlier_link_installed_with_no_source(self):
        (self.agents / "skills" / "lint").mkdir(parents=True)
        (self.agents / "skills" / "lint" / "SKILL.md").write_text("old")
        (self.agents / ".hub-william-skills").write_text("lint\n")

        result = run(UNLINK, self.home)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), [])


class OwnComputerSkillsTest(unittest.TestCase):
    """Install from a file, a folder or a zip on your own computer."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.base = Path(self.directory.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.agents = self.home / ".agents"

    def write(self, relative, text):
        path = self.base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def link(self, path, **env):
        return run(LINK, self.home, "--path=" + str(path), **env)

    def installed(self):
        skills = self.agents / "skills"
        return sorted(path.name for path in skills.iterdir()) if skills.exists() else []

    def test_one_md_file_is_a_skill_named_by_its_front_matter(self):
        note = self.write("notes/anything.md", "---\nname: my-skill\ndescription: Mine.\n---\n\n# Mine\n")

        result = self.link(note, HUB_WILLIAM_ORIGIN="file:///nowhere")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["my-skill"])
        self.assertEqual((self.agents / "skills" / "my-skill" / "SKILL.md").read_text(), note.read_text())
        self.assertEqual((self.agents / ".hub-william-skills").read_text(), "my-skill\tlocal\n")
        self.assertFalse((self.agents / "AGENTS.md").exists())

    def test_a_file_without_a_name_or_a_description_is_not_a_skill(self):
        for text, word in (
            ("---\ndescription: Mine.\n---\n\n# Mine\n", "has no name"),
            ("---\nname: mine\n---\n\n# Mine\n", "has no description"),
            ("# Mine\n\nNo front matter.\n", "has no name"),
            ("---\nname: ../evil\ndescription: x\n---\n", "is named"),
            ("---\nname: a/b\ndescription: x\n---\n", "is named"),
            ("---\nname: .hidden\ndescription: x\n---\n", "is named"),
        ):
            note = self.write("bad.md", text)

            result = self.link(note)

            self.assertNotEqual(result.returncode, 0, text)
            self.assertIn(word, result.stderr)
            self.assertFalse(self.agents.exists(), text)

    def test_a_folder_that_is_a_skill_is_installed_under_its_name(self):
        self.write("one/SKILL.md", "---\nname: one-skill\ndescription: One.\n---\n")
        self.write("one/references/notes.md", "kept\n")

        result = self.link(self.base / "one")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["one-skill"])
        self.assertTrue((self.agents / "skills" / "one-skill" / "references" / "notes.md").is_file())

    def test_a_folder_of_skills_installs_each_under_its_own_name_wherever_it_is_filed(self):
        self.write("mine/a/SKILL.md", "---\nname: a-skill\ndescription: A.\n---\n")
        self.write("mine/devops/b/SKILL.md", "---\nname: b-skill\ndescription: B.\n---\n")

        result = self.link(self.base / "mine")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.installed(), ["a-skill", "b-skill"])

    def test_one_invalid_skill_in_a_folder_stops_it_before_anything_is_installed(self):
        self.write("mine/a/SKILL.md", "---\nname: a-skill\ndescription: A.\n---\n")
        self.write("mine/b/SKILL.md", "---\ndescription: No name.\n---\n")

        result = self.link(self.base / "mine")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("has no name", result.stderr)
        self.assertFalse(self.agents.exists())

    def test_two_skills_with_one_name_in_a_folder_stop_it_before_anything_is_installed(self):
        self.write("mine/a/SKILL.md", "---\nname: same\ndescription: A.\n---\n")
        self.write("mine/b/SKILL.md", "---\nname: same\ndescription: B.\n---\n")

        result = self.link(self.base / "mine")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn('cannot inject two skills named "same" at once', result.stderr)
        self.assertFalse(self.agents.exists())

    def test_your_own_copy_replaces_a_skill_that_is_there_and_keeps_the_old_one(self):
        (self.agents / "skills" / "mine").mkdir(parents=True)
        (self.agents / "skills" / "mine" / "SKILL.md").write_text("old")
        self.write("mine/SKILL.md", "---\nname: mine\ndescription: New.\n---\n")

        result = self.link(self.base / "mine")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("description: New.", (self.agents / "skills" / "mine" / "SKILL.md").read_text())
        self.assertEqual(
            list((self.agents / ".backups").glob("*/mine/SKILL.md"))[0].read_text(),
            "old",
        )

    def test_a_zip_of_the_site_keeps_its_contributor_as_where_it_came_from(self):
        mine = write_zip(self.base / "skills.zip")

        result = self.link(mine)

        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = (self.agents / ".hub-william-skills").read_text().splitlines()
        self.assertEqual(manifest, [name + "\tsynasapmob" for name in SKILL_NAMES])

    def test_a_path_takes_no_skill_names_and_a_list_takes_nothing_else(self):
        note = self.write("a.md", "---\nname: a\ndescription: A.\n---\n")

        for args in (
            ["--path=" + str(note), "synasapmob/mock-data"],
            ["--list", "synasapmob/mock-data"],
            ["--list", "--path=" + str(note)],
        ):
            result = run(LINK, self.home, *args)

            self.assertNotEqual(result.returncode, 0, args)
            self.assertFalse(self.agents.exists(), args)


if __name__ == "__main__":
    unittest.main()
