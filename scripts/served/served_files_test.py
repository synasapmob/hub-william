"""Tests for the files that the site serves under their kind and their owner (scripts/served/served-site-files.json): the list and the files agree, every address begins with the
kind and the owner whose folders hold the file, and what the pages and the installers send people for is served where they send them. The build of the frontend reads the same list (apps/frontend/scripts/vite/site-files.ts).
"""

from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import served  # noqa: E402

TOOL_INSTALLERS = ("tools/@default/gateway.py", "tools/@default/omp.py", "tools/@default/opencode.py", "tools/@synasapmob/download-reel.sh")
SENT_FOR = TOOL_INSTALLERS + (
    "extensions/@default/auto-gplx.sh",
    "extensions/@default/auto-gplx-windows.ps1",
    "extensions/@default/auto-gplx/qt_app.py",
    "extensions/@default/auto-gplx/questions.json",
)


class ServedFilesTest(unittest.TestCase):
    def test_every_source_of_the_list_is_there_and_an_address_that_ends_in_a_slash_is_a_folder(self):
        files = json.loads(served.MANIFEST.read_text(encoding="utf-8"))["files"]

        for address, source in files.items():
            path = served.REPOSITORY / source

            self.assertTrue(path.exists(), f"{source} is listed for {address} and is not there")
            self.assertEqual(path.is_dir(), address.endswith("/"), f"{address}: a folder has an address that ends in a slash, and a file has not")

    def test_an_address_begins_with_the_kind_and_the_owner_of_the_folders_that_hold_the_file(self):
        """So two contributors who name a file alike do not meet, and so what an address is and whose it is are never a guess."""
        for address, path in served.listed():
            kind, owner, name = (address.split("/", 2) + ["", ""])[:3]
            owner_folder, kind_folder = path.relative_to(served.REPOSITORY / "contributors").parts[:2]

            self.assertTrue(owner.startswith("@") and name, f"{address} does not begin with a kind, an owner and their @")
            self.assertEqual((kind, owner), (kind_folder, "@" + owner_folder), f"{address} is a file of {kind_folder} of {owner_folder}")

    def test_no_address_is_served_twice_and_none_is_one_that_public_has_too(self):
        addresses = [address for address, _path in served.listed()]
        public = served.REPOSITORY / "apps" / "frontend" / "public"

        self.assertEqual(len(addresses), len(set(addresses)), "an address is listed twice")
        self.assertEqual([address for address in addresses if (public / address).exists()], [], "public/ serves it as well")

    def test_what_the_pages_and_the_installers_send_people_for_is_served(self):
        self.assertLessEqual(set(SENT_FOR), set(served.served()))

    def test_the_installer_of_a_tool_is_beside_its_documentation_and_the_extension_is_in_the_folder_of_its_owner(self):
        for address in TOOL_INSTALLERS:
            path = served.served()[address]

            self.assertEqual(path.parent.parent.name, "tools", address)
            self.assertTrue((path.parent / f"{path.parent.name}.md").is_file(), f"{address} is not in the folder of a tool that has its .md")

        for address in ("extensions/@default/auto-gplx.sh", "extensions/@default/auto-gplx-windows.ps1", "extensions/@default/auto-gplx/qt_app.py"):
            self.assertTrue(served.served()[address].is_relative_to(served.REPOSITORY / "contributors" / "default" / "extensions" / "auto-gplx"), address)

    def test_the_folder_of_the_app_gives_no_leftovers_of_python_to_the_site(self):
        self.assertEqual([address for address in served.served() if "__pycache__" in address or address.endswith(".pyc") or "/." in address], [])


if __name__ == "__main__":
    unittest.main()
