"""Tests for the auto-gplx.sh installer.

The installer builds a macOS app, so these tests do not build anything. They run
the script with stand-ins for the system commands it calls and check what it
refuses, what it reports, and that every file it downloads is published.
"""

import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import unittest


FRONTEND_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = FRONTEND_ROOT / "public"
INSTALLER = PUBLIC / "auto-gplx.sh"


def stand_in(directory, name, body):
    """Write an executable shell script called `name` into `directory`."""
    path = Path(directory) / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


class AutoGplxInstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.home = self.root / "home"
        self.apps = self.root / "apps"

    def run_installer(self, *arguments, system="Darwin", command_line_tools=True, curl_status=0):
        """Run the installer with a stand-in for each command that touches the system."""
        stand_in(self.bin, "uname", f"echo {system}")
        stand_in(self.bin, "xcode-select", f"exit {0 if command_line_tools else 1}")
        stand_in(self.bin, "curl", f"exit {curl_status}")
        python = stand_in(self.bin, "python3", "exit 0")
        environment = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.root),
            "AUTO_GPLX_HOME": str(self.home),
            "AUTO_GPLX_APPS": str(self.apps),
            "AUTO_GPLX_PYTHON": str(python),
        }

        return subprocess.run(
            ["bash", str(INSTALLER), *arguments],
            capture_output=True,
            env=environment,
            text=True,
            timeout=30,
        )

    def test_script_is_valid_bash(self):
        result = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_option_is_refused(self):
        result = self.run_installer("--nope")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown option: --nope", result.stderr)

    def test_other_systems_are_refused(self):
        result = self.run_installer(system="Linux")

        self.assertEqual(result.returncode, 1)
        self.assertIn("only runs on macOS", result.stderr)
        self.assertIn("auto-gplx-windows.ps1", result.stderr)  # and where to go instead: the Windows installer
        self.assertNotIn("linux", result.stderr.lower())
        self.assertFalse(self.home.exists())

    def test_missing_command_line_tools_are_explained(self):
        result = self.run_installer(command_line_tools=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn("xcode-select --install", result.stderr)
        self.assertFalse(self.home.exists())

    def test_failed_download_names_the_file_and_installs_nothing(self):
        result = self.run_installer("--url=https://example.test/", curl_status=22)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not download https://example.test/auto-gplx/qt_app.py", result.stderr)
        self.assertFalse(self.apps.exists())

    def test_every_downloaded_file_is_published(self):
        script = INSTALLER.read_text()
        listed = re.search(r"for file in ([^;]+); do", script)

        self.assertIsNotNone(listed)

        for name in listed.group(1).split():
            self.assertTrue((PUBLIC / "auto-gplx" / name).is_file(), f"{name} is downloaded but not published")

    def test_every_module_the_app_imports_from_its_folder_is_downloaded_and_none_of_the_other_systems(self):
        script = INSTALLER.read_text()
        downloaded = {name[:-3] for name in re.search(r"for file in ([^;]+); do", script).group(1).split() if name.endswith(".py")}
        shipped = {path.stem for path in (PUBLIC / "auto-gplx").glob("*.py")}
        others = ("windows_system",)  # the one for the other system
        pending = ["qt_app"]
        needed = set()

        while pending:
            module = pending.pop()

            if module in needed:
                continue

            needed.add(module)

            for imported in re.findall(r"^\s*(?:from|import) (\w+)", (PUBLIC / "auto-gplx" / f"{module}.py").read_text(), re.MULTILINE):
                if imported in shipped and imported not in others:
                    pending.append(imported)

        self.assertEqual(needed - downloaded, set())
        self.assertEqual(downloaded & set(others), set())

    def test_the_python_packages_are_those_of_a_qt_window_over_quartz(self):
        requirements = (PUBLIC / "auto-gplx" / "requirements-mac.txt").read_text()

        self.assertIn("PySide6-Essentials", requirements)
        self.assertIn("pyobjc-framework-Quartz", requirements)
        self.assertIn("pyobjc-framework-ApplicationServices", requirements)
        self.assertNotIn("Vision", requirements)  # nothing reads the screen any more

    def test_the_app_is_cut_down_to_the_parts_of_qt_it_uses_before_it_is_signed(self):
        script = INSTALLER.read_text()

        self.assertIn("prune_qt", script)
        self.assertLess(script.index('prune_qt "$BUILT_APP"'), script.index("codesign --force --sign"))

        for kept in ("QtCore", "QtGui", "QtWidgets", "QtDBus"):  # QtGui loads QtDBus: without it the window does not open
            self.assertIn(kept, script)

    def test_the_icon_of_the_app_is_made_before_the_build_and_the_build_uses_it(self):
        script = INSTALLER.read_text()
        setup = (PUBLIC / "auto-gplx" / "setup.py").read_text()
        made = re.search(r"make_icns\.py (\S+\.icns)", script)

        self.assertIsNotNone(made)
        self.assertIn("make_icns.py", re.search(r"for file in ([^;]+); do", script).group(1))  # it is downloaded
        self.assertIn(f'"iconfile": "{made.group(1)}"', setup)  # and what it makes is what the build takes
        self.assertLess(script.index("make_icns.py AutoGPLX.icns"), script.index("setup.py py2app"))

    def test_published_setup_builds_the_app_the_installer_installs(self):
        script = INSTALLER.read_text()
        setup = (PUBLIC / "auto-gplx" / "setup.py").read_text()
        app_name = re.search(r'^APP_NAME="([^"]+)"', script, re.MULTILINE).group(1)
        identifier = re.search(r'^IDENTIFIER="([^"]+)"', script, re.MULTILINE).group(1)

        self.assertIn(f'name="{app_name}"', setup)
        self.assertIn(f'"CFBundleIdentifier": "{identifier}"', setup)
        self.assertIn('app=["qt_app.py"]', setup)

    def test_script_never_asks_for_administrator_rights(self):
        self.assertNotIn("sudo", INSTALLER.read_text())


if __name__ == "__main__":
    unittest.main()
