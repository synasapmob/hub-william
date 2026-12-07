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
        self.assertFalse(self.home.exists())

    def test_missing_command_line_tools_are_explained(self):
        result = self.run_installer(command_line_tools=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn("xcode-select --install", result.stderr)
        self.assertFalse(self.home.exists())

    def test_failed_download_names_the_file_and_installs_nothing(self):
        result = self.run_installer("--url=https://example.test/", curl_status=22)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not download https://example.test/auto-gplx/autogplx.py", result.stderr)
        self.assertFalse(self.apps.exists())

    def test_every_downloaded_file_is_published(self):
        script = INSTALLER.read_text()
        listed = re.search(r"for file in ([^;]+); do", script)

        self.assertIsNotNone(listed)

        for name in listed.group(1).split():
            self.assertTrue((PUBLIC / "auto-gplx" / name).is_file(), f"{name} is downloaded but not published")

    def test_published_setup_builds_the_app_the_installer_installs(self):
        script = INSTALLER.read_text()
        setup = (PUBLIC / "auto-gplx" / "setup.py").read_text()
        app_name = re.search(r'^APP_NAME="([^"]+)"', script, re.MULTILINE).group(1)
        identifier = re.search(r'^IDENTIFIER="([^"]+)"', script, re.MULTILINE).group(1)

        self.assertIn(f'name="{app_name}"', setup)
        self.assertIn(f'"CFBundleIdentifier": "{identifier}"', setup)
        self.assertIn('app=["autogplx.py"]', setup)

    def test_script_never_asks_for_administrator_rights(self):
        self.assertNotIn("sudo", INSTALLER.read_text())


if __name__ == "__main__":
    unittest.main()
