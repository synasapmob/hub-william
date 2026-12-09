"""Tests for the system of the keys engine on Wayland (uinput_system.py).

The tables and the numbers are tested anywhere. The rest makes real virtual devices through /dev/uinput and reads back what the
kernel gives out, so it needs root and /dev/uinput (a container run with --privileged is enough) and is skipped without them.
"""

from pathlib import Path
import errno
import glob
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import key_sequence as keys  # noqa: E402
import uinput_system as uinput  # noqa: E402

ALT, SLASH, PERIOD, COMMA, SHIFT = 56, 53, 52, 51, 42
DESKTOP = (0, 0, 1000, 500)


class TablesTest(unittest.TestCase):
    def test_every_key_the_engine_can_press_has_a_code_and_no_other(self):
        self.assertEqual(set(uinput.KEYCODES), set(keys.KEY_NAMES.values()))

    def test_the_codes_are_those_of_the_keys_of_linux(self):
        self.assertEqual([uinput.KEYCODES[str(number)] for number in range(1, 10)], list(range(2, 11)))  # KEY_1 to KEY_9
        self.assertEqual(uinput.KEYCODES["0"], 11)  # KEY_0, after KEY_9
        self.assertEqual((uinput.KEYCODES["right"], uinput.KEYCODES["left"], uinput.KEYCODES["up"], uinput.KEYCODES["down"]), (106, 105, 103, 108))
        self.assertEqual((uinput.KEYCODES["space"], uinput.KEYCODES["tab"], uinput.KEYCODES["return"]), (57, 15, 28))

    def test_the_letters_are_the_keys_of_linux(self):
        # KEY_Q..KEY_P, KEY_A..KEY_L and KEY_Z..KEY_M are the three rows of a keyboard, in the order of their codes
        for row, first in (("qwertyuiop", 16), ("asdfghjkl", 30), ("zxcvbnm", 44)):
            self.assertEqual([uinput.KEYCODES[letter] for letter in row], list(range(first, first + len(row))), row)

    def test_the_shortcut_keys_are_slash_period_and_comma_in_the_order_of_the_shortcuts(self):
        self.assertEqual(uinput.SHORTCUT_CODES, (SLASH, PERIOD, COMMA))
        self.assertEqual(keys.SHORTCUT_KEYS, ("slash", "period", "comma"))
        self.assertEqual(len(uinput.SHORTCUT_CODES), len(keys.SHORTCUTS))

    def test_the_modifiers_do_not_overlap(self):
        self.assertFalse(set(uinput.ALT_CODES) & set(uinput.OTHER_MODIFIER_CODES))

    def test_the_numbers_of_the_ioctls_are_the_ones_the_kernel_knows(self):
        self.assertEqual(uinput.UI_DEV_CREATE, 0x5501)
        self.assertEqual(uinput.UI_SET_EVBIT, 0x40045564)
        self.assertEqual(uinput.UI_DEV_SETUP, 0x405C5503)
        self.assertEqual(uinput.UI_ABS_SETUP, 0x401C5504)
        self.assertEqual(uinput.eviocgkey(96), 0x80604518)

    def test_an_event_is_24_bytes(self):
        self.assertEqual(uinput.INPUT_EVENT.size, 24)


class NumbersTest(unittest.TestCase):
    def test_a_pixel_is_put_on_the_axis_by_its_part_of_the_desktop(self):
        self.assertEqual(uinput.to_absolute(0, 0, 1000), 16)  # the middle of the first pixel
        self.assertEqual(uinput.to_absolute(500, 0, 1000), 16399)  # int(500.5 / 1000 * 32767)
        self.assertEqual(uinput.to_absolute(999, 0, 1000), 32750)

    def test_the_origin_of_the_desktop_is_taken_off(self):
        self.assertEqual(uinput.to_absolute(1500, 1000, 1000), uinput.to_absolute(500, 0, 1000))

    def test_what_is_off_the_desktop_is_put_on_its_edge(self):
        self.assertEqual(uinput.to_absolute(-50, 0, 1000), 0)
        self.assertEqual(uinput.to_absolute(5000, 0, 1000), uinput.ABS_MAX)

    def test_a_key_state_is_read_bit_by_bit(self):
        state = bytearray(96)

        state[53 // 8] |= 1 << (53 % 8)

        self.assertTrue(uinput.bit_set(state, 53))
        self.assertFalse(uinput.bit_set(state, 52))
        self.assertFalse(uinput.bit_set(state, 9999))  # beyond the state: not held, and no error


class NoAccessTest(unittest.TestCase):
    def test_no_permission_for_uinput_says_to_run_the_installer_again(self):
        with mock.patch.object(os, "open", side_effect=PermissionError(errno.EACCES, "denied")):
            with self.assertRaises(uinput.InputUnavailable) as raised:
                uinput.VirtualDevice("x")

        self.assertIn("may not use /dev/uinput", str(raised.exception))
        self.assertIn("installer", str(raised.exception))

    def test_no_uinput_says_it_is_not_there(self):
        with mock.patch.object(os, "open", side_effect=FileNotFoundError()):
            with self.assertRaises(uinput.InputUnavailable) as raised:
                uinput.VirtualDevice("x")

        self.assertIn("is not there", str(raised.exception))

    def test_the_check_says_so_in_lines_and_never_fails(self):
        empty = tempfile.mkdtemp()  # before os.open is replaced: making a folder uses it

        self.addCleanup(shutil.rmtree, empty, True)

        with mock.patch.object(os, "open", side_effect=PermissionError(errno.EACCES, "denied")):
            lines = uinput.check(empty)

        self.assertTrue(any("NOT allowed" in line for line in lines))
        self.assertTrue(any(line.startswith("keyboards that can be read: 0") for line in lines))


def can_use_uinput():
    try:
        os.close(os.open("/dev/uinput", os.O_WRONLY))
    except OSError:
        return False

    return os.path.isdir("/sys/class/input")


def make_nodes(directory):
    """The nodes of /dev/input that a container does not get by itself: one for each device the kernel lists."""
    for entry in glob.glob("/sys/class/input/event*"):
        node = os.path.join(directory, os.path.basename(entry))

        if os.path.exists(node):
            continue

        with open(os.path.join(entry, "dev")) as file:
            major, minor = file.read().strip().split(":")

        os.mknod(node, 0o600 | 0o020000, os.makedev(int(major), int(minor)))


def node_of(directory, name):
    for entry in glob.glob("/sys/class/input/event*"):
        with open(os.path.join(entry, "device", "name")) as file:
            if file.read().strip() == name:
                return os.path.join(directory, os.path.basename(entry))

    raise AssertionError(f"no device called {name}")


class Reader:
    """Reads, off a device node, the events the kernel gives out for a device."""

    def __init__(self, path):
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)

    def events(self):
        time.sleep(0.2)
        found = []

        while True:
            try:
                data = os.read(self.fd, 24 * 64)
            except BlockingIOError:
                break

            if not data:
                break

            found += [uinput.INPUT_EVENT.unpack_from(data, offset)[2:] for offset in range(0, len(data), 24)]

        return [event for event in found if event[0] != uinput.EV_SYN]

    def close(self):
        os.close(self.fd)


@unittest.skipUnless(can_use_uinput() and os.getuid() == 0, "needs root and /dev/uinput (a privileged container)")
class DeviceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.mkdtemp()
        # the person's keyboard: a device that is not ours, with the keys of the shortcuts
        cls.hand = uinput.VirtualDevice("Hand keyboard", keys=(uinput.KEY_A, uinput.KEY_SPACE, uinput.KEY_ESC, ALT, SHIFT, SLASH, PERIOD, COMMA, 2))
        cls.system = uinput.InputSystem(lambda: DESKTOP, input_directory=cls.directory)

        make_nodes(cls.directory)
        cls.system.keyboards.scan()

        try:
            cls.keyboard_reader = Reader(node_of(cls.directory, "Auto GPLX virtual keyboard"))
            cls.pointer_reader = Reader(node_of(cls.directory, "Auto GPLX virtual pointer"))
        except PermissionError as error:  # some containers let only the first nodes of /dev/input be opened (seen on OrbStack 2.2.3)
            cls.system.close()
            cls.hand.close()
            shutil.rmtree(cls.directory, ignore_errors=True)

            raise unittest.SkipTest(f"this container does not let the third device node of /dev/input be opened ({error})")

    @classmethod
    def tearDownClass(cls):
        cls.keyboard_reader.close()
        cls.pointer_reader.close()
        cls.system.close()
        cls.hand.close()
        shutil.rmtree(cls.directory, ignore_errors=True)

    def setUp(self):
        self.keyboard_reader.events()
        self.pointer_reader.events()

    def tearDown(self):
        self.hand.send(*[(uinput.EV_KEY, code, 0) for code in (ALT, SHIFT, SLASH, PERIOD, COMMA, uinput.KEY_ESC)])

    def hold(self, *codes):
        self.hand.send(*[(uinput.EV_KEY, code, 1) for code in codes])

    def release(self, *codes):
        self.hand.send(*[(uinput.EV_KEY, code, 0) for code in codes])

    def test_the_person_s_keyboard_is_found_and_ours_is_not_read(self):
        names = {os.path.basename(path) for path in self.system.keyboards.devices}

        self.assertEqual(len(names), 1)
        self.assertEqual(names, {os.path.basename(node_of(self.directory, "Hand keyboard"))})

    def test_nothing_is_held_to_begin_with(self):
        self.assertEqual(self.system.shortcuts_down(), [False, False, False])
        self.assertFalse(self.system.modifier_down())
        self.assertFalse(self.system.escape_down())

    def test_each_shortcut_is_seen_with_alt_and_only_with_alt(self):
        for index, key in enumerate((SLASH, PERIOD, COMMA)):
            self.hold(ALT, key)

            self.assertEqual(self.system.shortcuts_down(), [i == index for i in range(3)], key)
            self.assertTrue(self.system.modifier_down())

            self.release(ALT, key)

            self.assertEqual(self.system.shortcuts_down(), [False, False, False])

        self.hold(SLASH)

        self.assertEqual(self.system.shortcuts_down(), [False, False, False])  # the key alone

        self.release(SLASH)
        self.hold(ALT, SHIFT, SLASH)

        self.assertEqual(self.system.shortcuts_down(), [False, False, False])  # with a Shift it is another shortcut

    def test_escape_is_seen_while_held(self):
        self.hold(uinput.KEY_ESC)

        self.assertTrue(self.system.escape_down())

        self.release(uinput.KEY_ESC)

        self.assertFalse(self.system.escape_down())

    def test_a_key_goes_down_and_up_by_its_code(self):
        self.system.press_key("1")

        self.assertEqual(self.keyboard_reader.events(), [(uinput.EV_KEY, 2, 1), (uinput.EV_KEY, 2, 0)])

    def test_every_key_the_engine_can_press_arrives_as_its_code(self):
        names = sorted(uinput.KEYCODES)
        down = []

        for name in names:  # read after each: the kernel keeps only the last 64 events of a device for a reader
            self.system.press_key(name)

            down += [code for kind, code, value in self.keyboard_reader.events() if value == 1]

        self.assertEqual(down, [uinput.KEYCODES[name] for name in names])

    def test_a_key_waits_for_the_modifier_the_person_holds(self):
        self.hold(ALT)
        threading.Timer(0.3, self.release, args=(ALT,)).start()

        started = time.monotonic()

        self.system.press_key("right")

        waited = time.monotonic() - started

        self.assertGreater(waited, 0.25)
        self.assertLess(waited, uinput.MODIFIER_WAIT + 0.3)
        self.assertEqual(self.keyboard_reader.events(), [(uinput.EV_KEY, 106, 1), (uinput.EV_KEY, 106, 0)])

    def test_a_modifier_that_stays_down_is_waited_for_only_so_long(self):
        self.hold(ALT)

        started = time.monotonic()

        self.system.press_key("1")

        self.assertLess(time.monotonic() - started, uinput.MODIFIER_WAIT + 0.3)

    def test_a_click_moves_the_pointer_to_the_spot_of_the_desktop_and_presses_the_left_button(self):
        self.system.click(500, 250)

        self.assertEqual(
            self.pointer_reader.events(),
            [(uinput.EV_ABS, uinput.ABS_X, uinput.to_absolute(500, 0, 1000)), (uinput.EV_ABS, uinput.ABS_Y, uinput.to_absolute(250, 0, 500)),
             (uinput.EV_KEY, uinput.BTN_LEFT, 1), (uinput.EV_KEY, uinput.BTN_LEFT, 0)],
        )

    def test_a_double_click_presses_twice_at_the_same_spot(self):
        self.system.click(100, 100, 2, 0.05)

        events = self.pointer_reader.events()

        self.assertEqual([event for event in events if event[0] == uinput.EV_KEY], [(uinput.EV_KEY, uinput.BTN_LEFT, 1), (uinput.EV_KEY, uinput.BTN_LEFT, 0)] * 2)
        self.assertEqual(len([event for event in events if event[0] == uinput.EV_ABS]), 2)  # moved once

    def test_the_origin_of_the_desktop_is_part_of_the_spot(self):
        system = uinput.InputSystem(lambda: (-1000, 0, 2000, 500), input_directory=self.directory)

        try:
            make_nodes(self.directory)

            reader = Reader(node_of(self.directory, "Auto GPLX virtual pointer"))

            try:
                system.click(0, 250)

                x = [value for kind, code, value in reader.events() if code == uinput.ABS_X]

                self.assertEqual(x, [uinput.to_absolute(0, -1000, 2000)])  # the middle of the two screens
            finally:
                reader.close()
        finally:
            system.close()

    def test_the_check_reports_that_all_is_allowed(self):
        lines = uinput.check(self.directory)

        self.assertIn("virtual keyboard and mouse: allowed", lines)
        self.assertTrue(any(line.startswith("keyboards that can be read: 1") for line in lines), lines)

    def test_the_engine_runs_on_it(self):
        import engine

        shown = []
        system = uinput.InputSystem(lambda: DESKTOP, show_step=shown.append, input_directory=self.directory)

        try:
            make_nodes(self.directory)
            system.keyboards.scan()

            reader = Reader(node_of(self.directory, "Auto GPLX virtual keyboard"))

            try:
                steps = [keys.Step(18 + number, None, 0) for number in range(4)]  # the keys 1 to 4
                cycle = keys.KeyCycle(steps, [0.2], keys.parse_key("arrow-right"), [0.2], 1)
                positions = [(100, 100), (200, 200), (300, 300)]
                run = engine.KeysEngine(system, cycle, positions, keys.Phases(steps), keys.SpokenCount([1]), threading.Event(), lambda: False, 0.1)
                cancel = threading.Event()
                thread = threading.Thread(target=run.run, args=(cancel,))

                thread.start()
                time.sleep(0.6)
                self.hold(ALT, SLASH)  # Alt+/ by hand
                time.sleep(0.2)
                self.release(ALT, SLASH)
                time.sleep(0.8)
                cancel.set()
                thread.join(3)

                pressed = [code for kind, code, value in reader.events() if kind == uinput.EV_KEY and value == 1]

                self.assertEqual(shown, [2])  # the third step, as an index
                self.assertEqual(pressed[:2], [uinput.KEYCODES["2"], uinput.KEYCODES["right"]])
                self.assertIn(uinput.KEYCODES["3"], pressed)  # the round began again with the number key, now 3
            finally:
                reader.close()
        finally:
            system.close()


if __name__ == "__main__":
    unittest.main()
