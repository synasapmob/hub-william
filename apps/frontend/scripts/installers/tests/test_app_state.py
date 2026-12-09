"""Tests for what Auto GPLX keeps between two runs of the app: the parts that need no macOS (app_state.py), and the
count that can be saved and taken up again (key_sequence.py)."""

import json
import os
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import app_state as state  # noqa: E402
import key_sequence as keys  # noqa: E402


class FileTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = os.path.join(self.temp.name, "Auto GPLX", "state.json")

    def test_what_is_saved_is_read_back(self):
        saved = {"tab": 1, "keys": {"press": "3", "positions": [[10, 20], None, [30.5, 40]]}, "count": {"count": 14}}

        state.write_state(self.path, saved)

        self.assertEqual(state.load_state(self.path), {"version": state.VERSION, **saved})

    def test_the_folder_is_made_when_it_is_not_there(self):
        self.assertFalse(os.path.isdir(os.path.dirname(self.path)))

        state.write_state(self.path, {"tab": 0})

        self.assertTrue(os.path.isfile(self.path))

    def test_a_file_that_is_not_there_gives_an_empty_state(self):
        self.assertEqual(state.load_state(self.path), {})

    def test_text_beyond_ascii_survives(self):
        state.write_state(self.path, {"note": "Đã lưu ✓"})

        self.assertEqual(state.load_state(self.path)["note"], "Đã lưu ✓")

    def test_a_file_that_cannot_be_read_is_put_aside_not_written_over(self):
        os.makedirs(os.path.dirname(self.path))
        Path(self.path).write_text("{ this is not json", encoding="utf-8")

        self.assertEqual(state.load_state(self.path), {})
        self.assertFalse(os.path.exists(self.path))
        self.assertEqual(Path(self.path + ".bad").read_text(encoding="utf-8"), "{ this is not json")

    def test_a_file_of_another_version_is_ignored(self):
        os.makedirs(os.path.dirname(self.path))
        Path(self.path).write_text(json.dumps({"version": state.VERSION + 1, "tab": 1}), encoding="utf-8")

        self.assertEqual(state.load_state(self.path), {})

    def test_a_file_that_is_not_an_object_is_ignored(self):
        os.makedirs(os.path.dirname(self.path))

        for content in ("[1, 2]", "3", "null", '"text"'):
            Path(self.path).write_text(content, encoding="utf-8")

            self.assertEqual(state.load_state(self.path), {}, content)
            os.path.exists(self.path + ".bad") and os.remove(self.path + ".bad")

    def test_saving_again_replaces_the_file_and_leaves_nothing_behind(self):
        state.write_state(self.path, {"tab": 0})
        state.write_state(self.path, {"tab": 1})

        self.assertEqual(state.load_state(self.path)["tab"], 1)
        self.assertEqual(sorted(os.listdir(os.path.dirname(self.path))), ["state.json"])

    def test_a_write_that_fails_halfway_leaves_the_old_file_whole(self):
        state.write_state(self.path, {"tab": 0})

        with mock.patch.object(state.json, "dump", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                state.write_state(self.path, {"tab": 1})

        self.assertEqual(state.load_state(self.path)["tab"], 0)

    def test_the_folder_is_the_one_each_system_keeps_settings_in(self):
        home = os.path.expanduser("~")

        self.assertEqual(state.state_folder("darwin", {}), os.path.join(home, "Library/Application Support/Auto GPLX"))
        self.assertEqual(state.state_folder("linux", {}), os.path.join(home, ".config/auto-gplx"))
        self.assertEqual(state.state_folder("linux", {"XDG_CONFIG_HOME": "/data/config"}), "/data/config/auto-gplx")
        self.assertEqual(state.state_folder("linux", {"XDG_CONFIG_HOME": ""}), os.path.join(home, ".config/auto-gplx"))  # empty is unset
        self.assertEqual(state.state_folder("win32", {"APPDATA": "C:\\Users\\x\\AppData\\Roaming"}), os.path.join("C:\\Users\\x\\AppData\\Roaming", "Auto GPLX"))
        self.assertEqual(state.state_folder("win32", {}), os.path.join(home, "AppData", "Roaming", "Auto GPLX"))

    def test_the_file_is_in_that_folder_unless_told_otherwise(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AUTO_GPLX_STATE", None)

            self.assertEqual(state.state_path(), os.path.join(state.state_folder(), "state.json"))

        with mock.patch.dict(os.environ, {"AUTO_GPLX_STATE": "/tmp/elsewhere.json"}):
            self.assertEqual(state.state_path(), "/tmp/elsewhere.json")


class ValueTest(unittest.TestCase):
    def test_text(self):
        self.assertEqual(state.as_text("1.2, 1.5", "x"), "1.2, 1.5")
        self.assertEqual(state.as_text(5, "x"), "x")
        self.assertEqual(state.as_text(None, "x"), "x")

    def test_bool(self):
        self.assertIs(state.as_bool(True, False), True)
        self.assertIs(state.as_bool(False, True), False)
        self.assertIs(state.as_bool(1, True), True)  # 1 is not a bool: the default stands
        self.assertIs(state.as_bool("yes", False), False)

    def test_int_in_a_range(self):
        self.assertEqual(state.as_int(1, 0, 1, 0), 1)
        self.assertEqual(state.as_int(2, 0, 1, 0), 0)
        self.assertEqual(state.as_int(-1, 0, 1, 0), 0)
        self.assertEqual(state.as_int(True, 0, 1, 0), 0)  # a bool is not a number here
        self.assertEqual(state.as_int(1.0, 0, 1, 0), 0)
        self.assertEqual(state.as_int("1", 0, 1, 0), 0)

    def test_position(self):
        self.assertEqual(state.as_position([10, 20]), (10, 20))
        self.assertEqual(state.as_position([10.5, 20]), (10.5, 20))
        self.assertEqual(state.as_position((3, 4)), (3, 4))
        self.assertEqual(state.as_position([-5, 0]), (-5, 0))  # a display left of the main one has negative x

    def test_things_that_are_not_a_position(self):
        for value in (None, [], [1], [1, 2, 3], "10,20", [True, 2], [1, None], ["1", "2"], [float("nan"), 1], 5, {"x": 1}):
            self.assertIsNone(state.as_position(value), repr(value))


class CountKeptTest(unittest.TestCase):
    def counted(self, presses=14, number=3):
        spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(4))

        for _ in range(presses):
            spoken.pressed(number)

        return spoken

    def test_the_count_comes_back_as_it_was(self):
        before = self.counted()
        after = keys.SpokenCount(keys.SAY_EVERY, random.Random(99))

        after.restore(json.loads(json.dumps(before.snapshot())))  # through the file, as it really is

        self.assertEqual(after.snapshot(), before.snapshot())

    def test_it_goes_on_from_where_it_was_left(self):
        before = self.counted(presses=14, number=3)
        after = keys.SpokenCount(keys.SAY_EVERY, random.Random(7))

        after.restore(before.snapshot())
        after.pressed(3)

        self.assertEqual(after.count, 15)  # the 15th press, whether or not it is the one that is said

    def test_a_different_number_after_the_restart_counts_from_one(self):
        before = self.counted(presses=14, number=3)
        after = keys.SpokenCount(keys.SAY_EVERY, random.Random(7))

        after.restore(before.snapshot())
        after.pressed(4)

        self.assertEqual(after.count, 1)

    def test_a_count_never_started_comes_back_never_started(self):
        before = keys.SpokenCount(keys.SAY_EVERY)
        after = keys.SpokenCount(keys.SAY_EVERY)

        after.restore(before.snapshot())

        self.assertIsNone(after.number)
        self.assertEqual(after.count, 0)

    def test_an_index_of_any_step_of_the_list_is_kept_and_so_is_a_number_the_first_version_saved(self):
        for number in (None, 0, 3, keys.MAX_STEPS - 1):
            spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(1))

            spoken.restore({"number": number, "count": 5, "until_say": 2})

            self.assertEqual(spoken.snapshot(), {"number": number, "count": 5, "until_say": 2}, number)

    def test_nonsense_leaves_the_count_as_it_is(self):
        for saved in (None, [], "x", {}, {"number": 1}, {"number": keys.MAX_STEPS, "count": 1, "until_say": 1}, {"number": -1, "count": 1, "until_say": 1},
                      {"number": 1, "count": -1, "until_say": 1}, {"number": 1, "count": 1, "until_say": 0},
                      {"number": 1, "count": 1, "until_say": 99}, {"number": True, "count": 1, "until_say": 1},
                      {"number": 1, "count": 1.5, "until_say": 1}, {"number": 1, "count": "3", "until_say": 1},
                      {"number": 1, "count": 10**12, "until_say": 1}):
            spoken = keys.SpokenCount(keys.SAY_EVERY, random.Random(1))
            spoken.pressed(2)
            before = spoken.snapshot()

            spoken.restore(saved)

            self.assertEqual(spoken.snapshot(), before, repr(saved))


if __name__ == "__main__":
    unittest.main()
