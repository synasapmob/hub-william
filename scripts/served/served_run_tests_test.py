"""Tests for the runner of the Python tests (served_run_tests.py): it finds the folder of each test, and a folder where no test ran is a failure."""

from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import served_run_tests  # noqa: E402

FOLDERS = (
    "contributors/default/tools/gateway",
    "contributors/default/tools/omp",
    "contributors/default/tools/opencode",
    "contributors/default/tools/job-crawler",
    "contributors/synasapmob/tools/download-reel",
    "contributors/synasapmob/tools/memory",
    "contributors/synasapmob/tools/link-skills",
    "contributors/default/extensions/auto-gplx/tests",
    "infra/nginx",
    "apps/api/src/api/gateway",
    "scripts/served",
)


class RunnerTest(unittest.TestCase):
    def test_it_finds_the_folder_of_every_test_beside_what_it_tests(self):
        found = {folder.relative_to(served_run_tests.ROOT).as_posix() for folder in served_run_tests.test_folders()}

        self.assertLessEqual(set(FOLDERS), found)
        self.assertNotIn("scripts/provider-catalogue", found)  # it has its own command

    def test_a_folder_where_no_test_ran_is_a_failure_and_one_where_they_pass_is_not(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "nothing_test.py").write_text("import unittest\n")  # a file of tests with no test in it

            self.assertEqual(served_run_tests.run_folder(folder, show=False), (0, False))

            Path(folder, "one_test.py").write_text("import unittest\n\nclass One(unittest.TestCase):\n    def test_it(self):\n        pass\n")

            self.assertEqual(served_run_tests.run_folder(folder, show=False), (1, True))

            Path(folder, "one_test.py").write_text("import unittest\n\nclass One(unittest.TestCase):\n    def test_it(self):\n        self.fail('no')\n")

            self.assertEqual(served_run_tests.run_folder(folder, show=False), (1, False))


if __name__ == "__main__":
    unittest.main()
