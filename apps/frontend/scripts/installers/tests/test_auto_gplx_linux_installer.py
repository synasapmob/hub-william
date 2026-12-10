"""Tests for auto-gplx-linux.sh and the script that packs it.

The installer installs a Python app with the system's package manager, so these tests do not install anything. They run the
script with stand-ins for the system commands it calls and check what it refuses, what it asks the system for, that every file
it installs is published, and that the packed file holds only the app.
"""

import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import tempfile
import unittest


FRONTEND_ROOT = Path(__file__).resolve().parents[3]
PUBLIC = FRONTEND_ROOT / "public"
INSTALLER = PUBLIC / "auto-gplx-linux.sh"
MAC_INSTALLER = PUBLIC / "auto-gplx.sh"
PACKER = FRONTEND_ROOT / "scripts" / "installers" / "package-auto-gplx-linux.sh"


def stand_in(directory, name, body):
    """Write an executable shell script called `name` into `directory`."""
    path = Path(directory) / name
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


def listed_files():
    return re.search(r"for file in ([^;]+); do", INSTALLER.read_text()).group(1).split()


class LinuxInstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.home = self.root / "home"
        self.calls = self.root / "calls.log"
        self.os_release = self.root / "os-release"
        self.os_release.write_text('PRETTY_NAME="Ubuntu 24.04 LTS"\nVERSION_CODENAME=noble\n')

    def run_installer(self, *arguments, system="Linux", python_ok=True, packages_installed=True, curl_status=0, with_apt=True,
                      apt_status=0, python_missing=False, extra_environment=None):
        """Run the installer with a stand-in for each command that touches the system."""
        stand_in(self.bin, "uname", f"echo {system}")
        stand_in(self.bin, "curl", f"exit {curl_status}")
        stand_in(self.bin, "dpkg", f"exit {0 if packages_installed else 1}")
        stand_in(self.bin, "id", "echo 1000")
        # a mirror that cannot be reached: the lines apt prints, and a failing exit
        stand_in(self.bin, "sudo", f'echo "sudo $*" >> "{self.calls}"; [ {apt_status} = 0 ] || echo "Err:1 http://vn.archive.ubuntu.com/ubuntu universe Unable to connect"; exit {apt_status}')
        stand_in(self.bin, "paplay", "exit 0")
        stand_in(self.bin, "espeak-ng", "exit 0")

        if with_apt:
            stand_in(self.bin, "apt-get", f'echo "apt-get $*" >> "{self.calls}"')

        python = self.root / "no-python" if python_missing else stand_in(self.bin, "python3", f"exit {0 if python_ok else 1}")
        environment = {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.root),
            "AUTO_GPLX_HOME": str(self.home),
            "AUTO_GPLX_BIN": str(self.root / "bin-out"),
            "AUTO_GPLX_MENU": str(self.root / "menu"),
            "AUTO_GPLX_PYTHON": str(python),
            "AUTO_GPLX_OS_RELEASE": str(self.os_release),
            **(extra_environment or {}),
        }

        return subprocess.run(["bash", str(INSTALLER), *arguments], capture_output=True, env=environment, text=True, timeout=30)

    def asked_the_system_for(self):
        return self.calls.read_text() if self.calls.exists() else ""

    def test_script_is_valid_bash(self):
        result = subprocess.run(["bash", "-n", str(INSTALLER)], capture_output=True, text=True)

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_option_is_refused(self):
        result = self.run_installer("--nope")

        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown option: --nope", result.stderr)

    def test_a_mac_is_sent_to_the_mac_installer(self):
        result = self.run_installer("--url=https://example.test", system="Darwin")

        self.assertEqual(result.returncode, 1)
        self.assertIn("only runs on Linux", result.stderr)
        self.assertIn("https://example.test/auto-gplx.sh", result.stderr)
        self.assertFalse(self.home.exists())

    def test_the_mac_installer_sends_linux_to_this_one(self):
        self.assertIn("auto-gplx-linux.sh", MAC_INSTALLER.read_text())

    def test_a_python_older_than_3_10_is_refused_and_nothing_is_installed(self):
        result = self.run_installer("--no-apt", python_ok=False)

        self.assertEqual(result.returncode, 1)
        self.assertIn("needs Python 3.10 or newer", result.stderr)
        self.assertFalse((self.root / "bin-out").exists())

    def test_what_the_system_lacks_is_installed_with_apt_and_a_password_when_not_root(self):
        result = self.run_installer("--url=https://example.test", packages_installed=False, curl_status=22)

        self.assertIn("Installing what the system lacks", result.stdout)
        self.assertRegex(self.asked_the_system_for(), r"sudo env DEBIAN_FRONTEND=noninteractive apt-get .* install -y .*libglib2\.0-0")
        self.assertIn("libxcb-cursor0", self.asked_the_system_for())

    def test_an_apt_that_fails_does_not_stop_the_install_and_the_official_archive_is_tried(self):
        result = self.run_installer("--url=https://example.test", packages_installed=False, curl_status=22, apt_status=100)

        self.assertIn("official archive", result.stdout)
        self.assertIn("nothing in your settings is changed", result.stdout)
        self.assertIn("Could not download", result.stderr)  # it went on past apt, to the source

        asked = self.asked_the_system_for()

        self.assertIn("install -y libglib2.0-0 libxcb-cursor0", asked)  # the whole list, by the settings of the system
        self.assertEqual(asked.count("Dir::Etc::sourcelist=/dev/null"), 1)  # then the official archive: its lists only (the update fails here)

    def test_without_python_and_with_apt_failing_it_stops_and_says_which_mirror(self):
        result = self.run_installer("--url=https://example.test", python_missing=True, packages_installed=False, apt_status=100)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Python 3 is not installed and could not be", result.stderr)
        self.assertIn("apt could not reach http://vn.archive.ubuntu.com", result.stderr)
        self.assertIn("Main server", result.stderr)
        self.assertFalse((self.root / "bin-out").exists())

    def test_on_wayland_a_udev_rule_and_the_uinput_module_are_set_up_and_the_person_is_told_what_it_allows(self):
        result = self.run_installer("--url=https://example.test", curl_status=22, extra_environment={"XDG_SESSION_TYPE": "wayland"})
        asked = self.asked_the_system_for()

        self.assertIn("sudo install -D -m 0644", asked)
        self.assertIn("/etc/udev/rules.d/61-auto-gplx.rules", asked)
        self.assertIn("/etc/modules-load.d/auto-gplx.conf", asked)
        self.assertIn("sudo modprobe uinput", asked)
        self.assertIn("sudo udevadm trigger", asked)
        self.assertIn("see which keys are pressed", result.stdout)  # what the rule also allows, said plainly
        self.assertIn("sudo rm /etc/udev/rules.d/61-auto-gplx.rules", result.stdout)  # and how to take it back
        self.assertIn("Could not download", result.stderr)  # it went on to the source

    def test_the_rule_is_for_uinput_and_the_keyboards_and_for_the_person_who_is_logged_in(self):
        rules = re.search(r"cat >\"\$rule\" <<'RULES'\n(.*?)\nRULES", INSTALLER.read_text(), re.DOTALL).group(1)

        self.assertIn('KERNEL=="uinput"', rules)
        self.assertIn('ENV{ID_INPUT_KEYBOARD}=="1"', rules)
        self.assertEqual(rules.count('TAG+="uaccess"'), 2)  # logind gives the person at the machine the use, no group is needed
        self.assertNotIn("MODE=", rules)  # nobody else is given anything

    def test_no_apt_gives_no_permission_either(self):
        self.run_installer("--no-apt", "--url=https://example.test", curl_status=22, extra_environment={"XDG_SESSION_TYPE": "wayland"})

        self.assertEqual(self.asked_the_system_for(), "")

    def test_without_wayland_no_rule_is_written(self):
        self.run_installer("--url=https://example.test", curl_status=22, extra_environment={"XDG_SESSION_TYPE": "x11"})

        self.assertNotIn("61-auto-gplx", self.asked_the_system_for())

    def test_the_wayland_rule_is_written_before_the_source_is_got(self):
        script = INSTALLER.read_text()

        self.assertLess(script.index("setup_input_access\nfi"), script.index('step "Getting the source"'))

    def test_nothing_is_asked_of_the_system_when_it_has_everything(self):
        self.run_installer("--url=https://example.test", curl_status=22)

        self.assertEqual(self.asked_the_system_for(), "")

    def test_no_apt_only_lists_what_is_missing(self):
        result = self.run_installer("--no-apt", "--url=https://example.test", packages_installed=False, curl_status=22)

        self.assertEqual(self.asked_the_system_for(), "")
        self.assertIn("were not installed", result.stderr)
        self.assertIn("sudo apt-get install", result.stderr)

    def test_a_system_with_no_apt_is_told_what_to_install_and_the_install_goes_on(self):
        result = self.run_installer("--url=https://example.test", packages_installed=False, curl_status=22, with_apt=False)

        self.assertIn("were not installed", result.stderr)
        self.assertIn("Could not download", result.stderr)  # it went on to the source

    def test_failed_download_names_the_file_and_installs_nothing(self):
        result = self.run_installer("--url=https://example.test/", curl_status=22)

        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not download https://example.test/auto-gplx/qt_app.py", result.stderr)
        self.assertFalse((self.root / "bin-out").exists())

    def test_a_source_folder_that_lacks_a_file_names_it(self):
        source = self.root / "source"

        source.mkdir()

        result = self.run_installer(f"--source={source}")

        self.assertEqual(result.returncode, 1)
        self.assertIn("Could not copy", result.stderr)

    def test_with_a_source_folder_nothing_is_downloaded(self):
        result = self.run_installer(f"--source={self.root / 'none'}", curl_status=22)

        self.assertNotIn("Could not download", result.stderr)

    def test_every_installed_file_is_published(self):
        files = listed_files()

        self.assertIn("qt_app.py", files)
        self.assertIn("requirements-linux.txt", files)

        for name in files:
            self.assertTrue((PUBLIC / "auto-gplx" / name).is_file(), f"{name} is installed but not published")

    def test_every_module_the_app_imports_from_its_folder_is_installed(self):
        installed = {name[:-3] for name in listed_files() if name.endswith(".py")}
        shipped = {path.stem for path in (PUBLIC / "auto-gplx").glob("*.py")}
        pending = ["qt_app"]
        needed = set()

        while pending:
            module = pending.pop()

            if module in needed:
                continue

            needed.add(module)
            source = (PUBLIC / "auto-gplx" / f"{module}.py").read_text()

            for imported in re.findall(r"^\s*(?:from|import) (\w+)", source, re.MULTILINE):  # also the ones loaded inside a function
                if imported in shipped and imported not in ("windows_system", "mac_system"):  # the ones for the other systems are not for this one
                    pending.append(imported)

        self.assertEqual(needed - installed, set())
        self.assertNotIn("mac_system", installed)
        self.assertNotIn("windows_system", installed)

    def test_the_python_packages_are_the_two_it_needs(self):
        requirements = (PUBLIC / "auto-gplx" / "requirements-linux.txt").read_text()

        self.assertIn("PySide6-Essentials", requirements)
        self.assertIn("python-xlib", requirements)

    def test_administrator_rights_are_only_for_apt_get(self):
        for line in INSTALLER.read_text().splitlines():
            if "$SUDO" in line and "SUDO=" not in line and "#" not in line.split("$SUDO")[0]:
                self.assertIn("apt-get", line, line)


class PackageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        result = subprocess.run(["bash", str(PACKER), cls.temp.name], capture_output=True, text=True, timeout=60)

        assert result.returncode == 0, result.stderr

        cls.path = Path(cls.temp.name) / "auto-gplx-linux.tar.gz"

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_it_holds_the_installer_the_files_and_a_readme(self):
        with tarfile.open(self.path) as archive:
            names = set(archive.getnames())

        self.assertIn("auto-gplx-linux/install.sh", names)
        self.assertIn("auto-gplx-linux/README.txt", names)

        for name in listed_files():
            self.assertIn(f"auto-gplx-linux/files/{name}", names)

    def test_the_installer_in_it_can_be_run(self):
        with tarfile.open(self.path) as archive:
            mode = archive.getmember("auto-gplx-linux/install.sh").mode

        self.assertTrue(mode & stat.S_IXUSR)

    def test_it_holds_nothing_else_than_the_app(self):
        with tarfile.open(self.path) as archive:
            names = [member.name for member in archive.getmembers() if member.isfile()]

        expected = {"auto-gplx-linux/install.sh", "auto-gplx-linux/README.txt", *(f"auto-gplx-linux/files/{name}" for name in listed_files())}

        self.assertEqual(set(names), expected)

    def test_it_carries_no_path_or_name_of_the_machine_that_made_it(self):
        mine = {os.path.expanduser("~"), os.environ.get("USER", ""), Path.home().name}
        mine.discard("")

        with tarfile.open(self.path) as archive:
            for member in archive.getmembers():
                self.assertEqual((member.uid, member.gid, member.uname, member.gname), (0, 0, "root", "root"), member.name)

                if member.isfile():
                    content = archive.extractfile(member).read().decode("utf-8", "replace")

                    for secret in mine:
                        self.assertNotIn(secret, content, member.name)

                    self.assertNotIn("/Users/", content, member.name)

    def test_the_files_in_it_are_the_published_ones(self):
        with tarfile.open(self.path) as archive:
            for name in listed_files():
                packed = archive.extractfile(f"auto-gplx-linux/files/{name}").read()

                self.assertEqual(packed, (PUBLIC / "auto-gplx" / name).read_bytes(), name)


if __name__ == "__main__":
    unittest.main()
