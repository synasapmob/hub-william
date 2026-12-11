"""Tests for the auto-gplx.sh installer and the script that packs its app (package-auto-gplx-macos.sh).

The installer downloads a built macOS app, or with --build builds one, so these tests do not build anything. They run the script with stand-ins for
the system commands it calls and check what it refuses, what it installs and reports, and that every file it downloads is published.
"""

import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile


FRONTEND_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = FRONTEND_ROOT / "public"
INSTALLER = PUBLIC / "auto-gplx.sh"
PACKAGER = FRONTEND_ROOT / "scripts" / "installers" / "package-auto-gplx-macos.sh"
RELEASE_ZIP = "https://github.com/synasapmob/hub-william/releases/download/auto-gplx-macos/auto-gplx-macos.zip"


def stand_in(directory, name, body):
    """Write an executable shell script called `name` into `directory`."""
    path = Path(directory) / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def python_stand_in(directory, name, code):
    """The same, written in Python (the one that runs the test)."""
    path = Path(directory) / name
    path.write_text(f"#!{sys.executable}\n{code}\n")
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

    def test_missing_command_line_tools_are_explained_when_the_app_is_built(self):
        result = self.run_installer("--build", command_line_tools=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn("xcode-select --install", result.stderr)
        self.assertFalse(self.home.exists())

    def test_failed_download_of_the_source_names_the_file_and_installs_nothing(self):
        result = self.run_installer("--build", "--url=https://example.test/", curl_status=22)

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
        self.assertNotIn("sudo", PACKAGER.read_text())


class PrebuiltInstallTest(unittest.TestCase):
    """The default of the installer: the built app is downloaded, checked and installed. The system commands are stand-ins; the zip is a real one."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.fixtures = self.root / "fixtures"
        self.fixtures.mkdir()
        self.apps = self.root / "apps"
        self.opened = self.root / "opened"

    def publish(self, checksum=None):
        """Put auto-gplx-macos.zip, a zip with an app in it, and its checksum where the stand-in for curl finds them."""
        archive = self.fixtures / "auto-gplx-macos.zip"

        with zipfile.ZipFile(archive, "w") as zipped:
            zipped.writestr("Auto GPLX.app/Contents/Info.plist", "<plist/>")

        digest = checksum or hashlib.sha256(archive.read_bytes()).hexdigest()

        (self.fixtures / "auto-gplx-macos.zip.sha256").write_text(f"{digest}  auto-gplx-macos.zip\n")

    def run_installer(self, *arguments, signed=True, curl_works=True):
        # curl: `-o FILE URL` copies what is published under the name at the end of the address, and `URL` alone writes it out.
        stand_in(self.bin, "curl", f"""
            [ "{1 if curl_works else 0}" = 1 ] || exit 22
            out=""; url=""
            while [ $# -gt 0 ]; do case "$1" in -o) out="$2"; shift 2 ;; -*) shift ;; *) url="$1"; shift ;; esac; done
            file="{self.fixtures}/${{url##*/}}"
            [ -f "$file" ] || exit 22
            if [ -n "$out" ]; then cp "$file" "$out"; else cat "$file"; fi
        """)
        stand_in(self.bin, "uname", "echo Darwin")
        # The commands that a Mac has and the machine of a test may not: ditto, xattr, shasum and unzip (done with Python, which is here).
        stand_in(self.bin, "ditto", 'cp -R "$1" "$2"')
        stand_in(self.bin, "xattr", "exit 0")
        python_stand_in(self.bin, "shasum", "import hashlib, sys\nprint(hashlib.sha256(open(sys.argv[-1], 'rb').read()).hexdigest() + '  ' + sys.argv[-1])")
        python_stand_in(self.bin, "unzip", "import sys, zipfile\nzipfile.ZipFile(sys.argv[2]).extractall(sys.argv[4])")
        stand_in(self.bin, "codesign", f"exit {0 if signed else 1}")
        stand_in(self.bin, "pkill", "exit 1")
        stand_in(self.bin, "open", f'echo "$@" >>"{self.opened}"')
        environment = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.root), "AUTO_GPLX_APPS": str(self.apps)}

        return subprocess.run(["bash", str(INSTALLER), *arguments], capture_output=True, env=environment, text=True, timeout=30)

    def test_a_good_download_is_installed_and_opened_with_no_command_line_tools_and_no_python(self):
        self.publish()

        result = self.run_installer()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.apps / "Auto GPLX.app" / "Contents" / "Info.plist").is_file())
        self.assertIn("Installed:", result.stdout)
        self.assertIn(str(self.apps / "Auto GPLX.app"), self.opened.read_text())
        self.assertFalse((self.root / ".auto-gplx").exists())  # nothing was built: no folder of work

    def test_no_open_leaves_the_app_closed(self):
        self.publish()

        result = self.run_installer("--no-open")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.opened.exists())

    def test_a_download_that_does_not_match_its_checksum_is_not_installed(self):
        self.publish(checksum="0" * 64)

        result = self.run_installer()

        self.assertEqual(result.returncode, 1)
        self.assertIn("does not match its checksum", result.stderr)
        self.assertFalse(self.apps.exists())

    def test_an_app_that_is_not_signed_as_it_should_is_not_installed(self):
        self.publish()

        result = self.run_installer(signed=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn("not signed as it should be", result.stderr)
        self.assertFalse(self.apps.exists())

    def test_a_failed_download_names_the_address_and_installs_nothing(self):
        result = self.run_installer(curl_works=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn(f"Could not download {RELEASE_ZIP}", result.stderr)
        self.assertFalse(self.apps.exists())

    def test_the_zip_comes_from_the_release_of_the_app_for_macos_unless_another_address_is_given(self):
        self.assertIn(f'ZIP_URL="{RELEASE_ZIP}"', INSTALLER.read_text())

        self.publish()

        result = self.run_installer("--zip-url=https://example.test/other/auto-gplx-macos.zip", "--no-open")

        self.assertEqual(result.returncode, 0, result.stderr)  # the stand-in finds the file by its name


class PackagerTest(unittest.TestCase):
    def test_script_is_valid_bash(self):
        result = subprocess.run(["bash", "-n", str(PACKAGER)], capture_output=True, text=True)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_it_builds_with_the_installer_in_a_folder_of_its_own_and_packs_what_keeps_the_signature(self):
        script = PACKAGER.read_text()

        self.assertIn('bash "$PUBLIC/auto-gplx.sh" --build --source="$PUBLIC/auto-gplx" --no-open', script)
        self.assertIn('AUTO_GPLX_HOME="$WORK/home" AUTO_GPLX_APPS="$WORK/apps"', script)  # not ~/Applications, not ~/.auto-gplx
        self.assertIn("zip -q -r -y -X", script)  # the symlinks kept, no extra attributes: or the signature is not valid once unpacked
        self.assertIn('codesign --verify --deep --strict "$WORK/check/Auto GPLX.app"', script)  # and it is looked at unpacked


if __name__ == "__main__":
    unittest.main()
