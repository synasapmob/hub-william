"""Tests for auto-gplx-windows.ps1 and the script that packs it.

PowerShell is not needed for most of them: the script is read as text. The checks that run its functions need PowerShell 7 (pwsh)
and are skipped without it; the script itself is meant for Windows PowerShell 5.1 and newer, which these tests do not run.
"""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile


FRONTEND_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = FRONTEND_ROOT / "public"
INSTALLER = PUBLIC / "auto-gplx-windows.ps1"
PACKER = FRONTEND_ROOT / "scripts" / "installers" / "package-auto-gplx-windows.sh"
CHECKS = Path(__file__).resolve().parent / "windows_installer_checks.ps1"


def listed_files():
    line = re.search(r"^\$Files = @\((.*)\)$", INSTALLER.read_text(), re.MULTILINE).group(1)

    return re.findall(r'"([^"]+)"', line)


def strip_strings_and_comments(text):
    """The script without what is between quotes and without comments, to count its brackets. (It has no here-strings.)"""
    out = []
    index = 0
    quote = None

    while index < len(text):
        char = text[index]

        if quote:
            if char == "`" and quote == '"':
                index += 2

                continue

            if char == quote:
                if text[index + 1 : index + 2] == quote:  # '' or "" inside a string is a quote
                    index += 2

                    continue

                quote = None
        elif char in "'\"":
            quote = char
        elif char == "#":
            while index < len(text) and text[index] != "\n":
                index += 1

            continue
        else:
            out.append(char)

        index += 1

    return "".join(out)


class ScriptTest(unittest.TestCase):
    def setUp(self):
        self.text = INSTALLER.read_text(encoding="utf-8")

    def test_it_is_ascii_only(self):
        # Windows PowerShell 5.1 reads a file without a byte order mark in the code page of the system: other characters break it
        self.assertEqual([char for char in self.text if ord(char) > 127], [])

    def test_the_brackets_and_quotes_are_balanced(self):
        code = strip_strings_and_comments(self.text)
        stack = []
        pairs = {")": "(", "]": "[", "}": "{"}

        for line_number, line in enumerate(code.splitlines(), 1):
            for char in line:
                if char in "([{":
                    stack.append((char, line_number))
                elif char in ")]}":
                    self.assertTrue(stack and stack[-1][0] == pairs[char], f"unbalanced {char} on line {line_number}")

                    stack.pop()

        self.assertEqual(stack, [], "a bracket is never closed")

    def test_it_never_exits_the_window_of_the_person(self):
        self.assertEqual(re.findall(r"^\s*exit\b", self.text, re.MULTILINE), [])  # it throws instead, and run as a download that would close the console

    def test_it_does_not_run_downloaded_text_or_change_the_execution_policy(self):
        self.assertNotIn("Invoke-Expression", self.text)
        self.assertNotIn("Set-ExecutionPolicy", self.text)

    def test_it_starts_with_its_parameters_so_it_can_be_run_as_a_downloaded_script_block(self):
        code = re.sub(r"^\s*#.*$", "", self.text, flags=re.MULTILINE).strip()

        self.assertTrue(code.startswith("param("))

    def test_it_installs_nothing_when_it_is_dot_sourced(self):
        self.assertIn('if ($MyInvocation.InvocationName -ne ".")', self.text)

    def test_every_installed_file_is_published(self):
        files = listed_files()

        self.assertIn("qt_app.py", files)
        self.assertIn("windows_system.py", files)
        self.assertIn("requirements-windows.txt", files)

        for name in files:
            self.assertTrue((PUBLIC / "auto-gplx" / name).is_file(), f"{name} is installed but not published")

    def test_every_module_the_app_imports_from_its_folder_is_installed_and_none_of_the_other_systems(self):
        installed = {name[:-3] for name in listed_files() if name.endswith(".py")}
        shipped = {path.stem for path in (PUBLIC / "auto-gplx").glob("*.py")}
        pending = ["qt_app"]
        needed = set()

        while pending:
            module = pending.pop()

            if module in needed:
                continue

            needed.add(module)

            for imported in re.findall(r"^\s*(?:from|import) (\w+)", (PUBLIC / "auto-gplx" / f"{module}.py").read_text(), re.MULTILINE):
                if imported in shipped and imported not in ("linux_system", "uinput_system", "mac_system"):  # the ones for the other systems
                    pending.append(imported)

        self.assertEqual(needed - installed, set())
        self.assertNotIn("linux_system", installed)
        self.assertNotIn("uinput_system", installed)
        self.assertNotIn("mac_system", installed)

    def test_the_windows_modules_do_not_import_what_only_linux_has(self):
        for name in ("windows_system", "qt_app", "engine", "key_sequence", "click_timing", "click_sound", "app_state"):
            source = (PUBLIC / "auto-gplx" / f"{name}.py").read_text()

            for linux_only in ("fcntl", "Xlib"):
                self.assertFalse(re.search(rf"^(?:from|import) {linux_only}\b", source, re.MULTILINE), f"{name} imports {linux_only} at the top")

    def test_the_python_packages_are_the_one_it_needs(self):
        requirements = (PUBLIC / "auto-gplx" / "requirements-windows.txt").read_text()

        self.assertIn("PySide6-Essentials", requirements)
        self.assertNotIn("xlib", requirements.lower())

    def test_it_installs_for_the_person_and_not_for_the_machine(self):
        self.assertIn("LOCALAPPDATA", self.text)
        self.assertNotIn("ProgramFiles", self.text)
        self.assertNotIn("-Verb RunAs", self.text)

    def test_the_linux_installer_does_not_list_the_windows_file(self):
        self.assertNotIn("windows_system", (PUBLIC / "auto-gplx-linux.sh").read_text())


@unittest.skipUnless(shutil.which("pwsh"), "needs PowerShell 7 (pwsh)")
class PowerShellTest(unittest.TestCase):
    def test_its_functions_do_what_they_say_against_stand_ins(self):
        result = subprocess.run(["pwsh", "-NoProfile", "-File", str(CHECKS), "-Public", str(PUBLIC)], capture_output=True, text=True, timeout=240)

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("FAIL", result.stdout)
        self.assertIn("PASS the script parses", result.stdout)


class PackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        result = subprocess.run(["bash", str(PACKER), cls.temp.name], capture_output=True, text=True, timeout=60)

        assert result.returncode == 0, result.stderr

        cls.path = Path(cls.temp.name) / "auto-gplx-windows.zip"

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_it_holds_the_installer_the_files_and_a_readme_and_nothing_else(self):
        with zipfile.ZipFile(self.path) as archive:
            names = {name for name in archive.namelist() if not name.endswith("/")}

        expected = {"auto-gplx-windows/install.ps1", "auto-gplx-windows/install.cmd", "auto-gplx-windows/README.txt", *(f"auto-gplx-windows/files/{name}" for name in listed_files())}

        self.assertEqual(names, expected)

    def test_a_double_click_on_install_cmd_runs_the_installer_and_keeps_the_window_open(self):
        with zipfile.ZipFile(self.path) as archive:
            command = archive.read("auto-gplx-windows/install.cmd").decode("ascii")

        self.assertIn('powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"', command)  # next to itself, wherever it is unpacked
        self.assertTrue(command.rstrip().endswith("pause"))
        self.assertTrue(command.replace("\r\n", "").count("\n") == 0, "every line of a .cmd ends with CRLF")  # no bare LF

    def test_the_readme_says_to_double_click_install_cmd(self):
        with zipfile.ZipFile(self.path) as archive:
            readme = archive.read("auto-gplx-windows/README.txt").decode("ascii")

        self.assertIn("Double click install.cmd", readme)

    def test_the_files_in_it_are_the_published_ones(self):
        with zipfile.ZipFile(self.path) as archive:
            for name in listed_files():
                self.assertEqual(archive.read(f"auto-gplx-windows/files/{name}"), (PUBLIC / "auto-gplx" / name).read_bytes(), name)

            self.assertEqual(archive.read("auto-gplx-windows/install.ps1"), INSTALLER.read_bytes())

    def test_it_carries_no_path_or_name_of_the_machine_that_made_it(self):
        mine = {str(Path.home()), Path.home().name}
        mine.discard("")

        with zipfile.ZipFile(self.path) as archive:
            for info in archive.infolist():
                self.assertEqual(info.extra, b"", info.filename)  # the extra fields are where zip keeps who owns a file

                if not info.is_dir():
                    content = archive.read(info).decode("utf-8", "replace")

                    for secret in mine:
                        self.assertNotIn(secret, content, info.filename)

                    self.assertNotIn("/Users/", content, info.filename)


if __name__ == "__main__":
    unittest.main()
