"""Tests for the Windows system of the keys engine (windows_system.py).

Windows is not needed: the calls go through a `user32` that these tests replace with one that records what is sent and answers
which keys are held. What the real Windows does with them is not tested here.
"""

from pathlib import Path
import ctypes
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1] / "app"

sys.path.insert(0, str(SOURCE))

import engine  # noqa: E402
import key_sequence as keys  # noqa: E402
import windows_system as win  # noqa: E402

VK_ALT, VK_SHIFT, VK_ESC = win.VK_ALT, win.VK_SHIFT, win.VK_ESCAPE
US_SLASH, US_PERIOD, US_COMMA = 0xBF, 0xBE, 0xBC


class FakeUser32:
    """The functions of user32 the system uses: what is sent is kept, the keys held and the cursor are told by the test."""

    def __init__(self, held=(), desktop=(0, 0, 1920, 1080), cursor=(0, 0), layout=None, accept=True):
        self.held = set(held)  # virtual keys down now
        self.timeline = []  # (from, to, virtual key): held between two moments (seconds since `start`)
        self.start = time.monotonic()
        self.desktop = desktop
        self.cursor = cursor
        self.layout = layout or {}  # scan code -> virtual key, for the shortcut keys
        self.accept = accept
        self.sent = []

    def SendInput(self, count, array, size):
        assert size == ctypes.sizeof(win.INPUT)

        for index in range(count):
            event = array[index]

            if event.type == win.INPUT_KEYBOARD:
                self.sent.append(("key", event.u.ki.wVk, event.u.ki.wScan, event.u.ki.dwFlags))
            else:
                self.sent.append(("mouse", event.u.mi.dwFlags, event.u.mi.dx, event.u.mi.dy))

        return count if self.accept else 0

    def GetAsyncKeyState(self, vk):
        now = time.monotonic() - self.start
        held = vk in self.held or any(a <= now < b and key == vk for a, b, key in self.timeline)

        return -32768 if held else 0  # the top bit, as a signed short

    def GetSystemMetrics(self, index):
        x, y, width, height = self.desktop

        return {win.SM_XVIRTUALSCREEN: x, win.SM_YVIRTUALSCREEN: y, win.SM_CXVIRTUALSCREEN: width, win.SM_CYVIRTUALSCREEN: height}[index]

    def GetCursorPos(self, reference):
        reference._obj.x, reference._obj.y = self.cursor

        return 1

    def MapVirtualKeyW(self, code, kind):
        if kind == win.MAPVK_VK_TO_VSC:
            return code + 0x100  # a scan code for the test to recognise

        return self.layout.get(code, 0)


def make(**options):
    return win.WindowsSystem(user32=FakeUser32(**options))


class TablesTest(unittest.TestCase):
    def test_every_key_the_engine_can_press_has_a_virtual_key_and_no_other(self):
        self.assertEqual(set(win.VKEYS), set(keys.KEY_NAMES.values()))

    def test_the_virtual_keys_are_those_of_windows(self):
        self.assertEqual([win.VKEYS[str(number)] for number in range(10)], list(range(0x30, 0x3A)))
        self.assertEqual((win.VKEYS["left"], win.VKEYS["up"], win.VKEYS["right"], win.VKEYS["down"]), (0x25, 0x26, 0x27, 0x28))
        self.assertEqual((win.VKEYS["space"], win.VKEYS["tab"], win.VKEYS["return"]), (0x20, 0x09, 0x0D))

    def test_the_letters_are_the_capital_letters_of_ascii(self):
        self.assertEqual((win.VKEYS["a"], win.VKEYS["m"], win.VKEYS["z"]), (0x41, 0x4D, 0x5A))
        self.assertEqual([win.VKEYS[letter] for letter in "abcdefghijklmnopqrstuvwxyz"], list(range(0x41, 0x5B)))

    def test_the_arrows_are_the_only_extended_keys(self):
        self.assertEqual(set(win.EXTENDED), {"left", "up", "right", "down"})

    def test_the_first_three_shortcut_keys_are_slash_period_and_comma_of_the_keyboard(self):
        self.assertEqual([win.SHORTCUT_SCANCODES[key] for key in "/.,"], [0x35, 0x34, 0x33])
        self.assertEqual([win.SHORTCUT_FALLBACK_VKS[key] for key in "/.,"], [US_SLASH, US_PERIOD, US_COMMA])
        self.assertEqual([binding.key for binding in keys.DEFAULT_BINDINGS], list("/.,"))

    def test_every_key_a_shortcut_may_use_has_a_scan_code_and_a_virtual_key_of_a_us_keyboard(self):
        self.assertEqual(set(win.SHORTCUT_SCANCODES), set(keys.SHORTCUT_KEY_CODES))
        self.assertEqual(set(win.SHORTCUT_FALLBACK_VKS), set(keys.SHORTCUT_KEY_CODES))
        self.assertEqual(len(set(win.SHORTCUT_SCANCODES.values())), len(win.SHORTCUT_SCANCODES))  # no two on one place
        self.assertEqual(win.SHORTCUT_SCANCODE_NAMES[0x35], "/")  # and the way back, for the window that learns a shortcut from a key

    def test_the_scan_codes_are_those_of_the_rows_of_a_us_keyboard(self):
        rows = {"1234567890-=": 0x02, "qwertyuiop[]": 0x10, "asdfghjkl;'": 0x1E, "zxcvbnm,./": 0x2C}

        for letters, first in rows.items():
            self.assertEqual([win.SHORTCUT_SCANCODES[key] for key in letters], list(range(first, first + len(letters))), letters)

        self.assertEqual((win.SHORTCUT_SCANCODES["`"], win.SHORTCUT_SCANCODES["\\"]), (0x29, 0x2B))

    def test_the_structures_are_the_size_windows_wants(self):
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(win.INPUT), 40)
            self.assertEqual(ctypes.sizeof(win.KEYBDINPUT), 24)
            self.assertEqual(ctypes.sizeof(win.MOUSEINPUT), 32)
            self.assertEqual(win.INPUT.u.offset, 8)

        self.assertEqual(ctypes.sizeof(win.POINT), 8)


class NormalizedTest(unittest.TestCase):
    def test_the_edges_of_the_desktop_are_the_ends_of_the_axis(self):
        self.assertEqual(win.to_normalized(0, 0, 1920), 0)
        self.assertEqual(win.to_normalized(1919, 0, 1920), 65535)

    def test_the_middle(self):
        self.assertEqual(win.to_normalized(960, 0, 1920), round(960 * 65535 / 1919))

    def test_a_desktop_that_starts_left_of_zero(self):
        self.assertEqual(win.to_normalized(0, -1920, 3840), round(1920 * 65535 / 3839))
        self.assertEqual(win.to_normalized(-1920, -1920, 3840), 0)

    def test_what_is_off_the_desktop_is_put_on_its_edge(self):
        self.assertEqual(win.to_normalized(-5, 0, 1920), 0)
        self.assertEqual(win.to_normalized(99999, 0, 1920), 65535)

    def test_a_desktop_one_pixel_wide_does_not_divide_by_zero(self):
        self.assertEqual(win.to_normalized(0, 0, 1), 0)


class KeyTest(unittest.TestCase):
    def test_a_key_goes_down_and_up_with_its_virtual_key_and_scan_code(self):
        system = make()

        system.press_key("1")

        self.assertEqual(system.user32.sent, [("key", 0x31, 0x131, 0), ("key", 0x31, 0x131, win.KEYEVENTF_KEYUP)])

    def test_an_arrow_is_sent_as_an_extended_key(self):
        system = make()

        system.press_key("right")

        self.assertEqual(system.user32.sent, [("key", 0x27, 0x127, win.KEYEVENTF_EXTENDEDKEY),
                                              ("key", 0x27, 0x127, win.KEYEVENTF_EXTENDEDKEY | win.KEYEVENTF_KEYUP)])

    def test_every_key_the_engine_can_press_is_sent_by_its_name(self):
        system = make()

        for name in sorted(win.VKEYS):
            system.press_key(name)

        downs = [event[1] for event in system.user32.sent if not event[3] & win.KEYEVENTF_KEYUP]

        self.assertEqual(downs, [win.VKEYS[name] for name in sorted(win.VKEYS)])

    def test_a_key_waits_for_the_modifier_the_person_holds(self):
        system = make()

        system.user32.timeline.append((0, 0.3, VK_ALT))

        started = time.monotonic()

        system.press_key("1")

        self.assertGreater(time.monotonic() - started, 0.25)
        self.assertEqual(len(system.user32.sent), 2)

    def test_a_modifier_that_stays_down_is_waited_for_only_so_long(self):
        system = make(held={VK_ALT})
        started = time.monotonic()

        system.press_key("1")

        self.assertLess(time.monotonic() - started, win.MODIFIER_WAIT + 0.3)
        self.assertEqual(len(system.user32.sent), 2)


class ClickTest(unittest.TestCase):
    MOVE = win.MOUSEEVENTF_MOVE | win.MOUSEEVENTF_ABSOLUTE | win.MOUSEEVENTF_VIRTUALDESK

    def test_a_click_moves_over_the_whole_desktop_and_presses_the_left_button(self):
        system = make()

        system.click(960, 540)

        self.assertEqual(system.user32.sent, [
            ("mouse", self.MOVE, win.to_normalized(960, 0, 1920), win.to_normalized(540, 0, 1080)),
            ("mouse", win.MOUSEEVENTF_LEFTDOWN, 0, 0),
            ("mouse", win.MOUSEEVENTF_LEFTUP, 0, 0),
        ])

    def test_a_double_click_moves_once_and_presses_twice(self):
        system = make()

        system.click(100, 100, 2, 0.05)

        self.assertEqual([event[1] for event in system.user32.sent],
                         [self.MOVE, win.MOUSEEVENTF_LEFTDOWN, win.MOUSEEVENTF_LEFTUP, win.MOUSEEVENTF_LEFTDOWN, win.MOUSEEVENTF_LEFTUP])

    def test_the_origin_of_a_desktop_with_two_screens_is_part_of_the_spot(self):
        system = make(desktop=(-1920, 0, 3840, 1080))

        system.click(0, 0)

        self.assertEqual(system.user32.sent[0][2], win.to_normalized(0, -1920, 3840))

    def test_the_pointer_and_its_button_are_read(self):
        system = make(cursor=(321, 187))

        self.assertEqual(system.pointer(), (321, 187, False))

        system.user32.held.add(win.VK_LBUTTON)

        self.assertEqual(system.pointer(), (321, 187, True))


class ShortcutTest(unittest.TestCase):
    DEFAULTS = list(keys.DEFAULT_BINDINGS)

    def test_nothing_is_held_to_begin_with(self):
        system = make()

        self.assertEqual(system.shortcuts_down(self.DEFAULTS), [False, False, False])
        self.assertFalse(system.modifier_down())
        self.assertFalse(system.escape_down())

    def test_each_shortcut_is_seen_with_alt_and_only_with_alt(self):
        for index, vk in enumerate((US_SLASH, US_PERIOD, US_COMMA)):
            system = make(held={VK_ALT, vk})

            self.assertEqual(system.shortcuts_down(self.DEFAULTS), [i == index for i in range(3)], hex(vk))
            self.assertTrue(system.modifier_down())

        self.assertEqual(make(held={US_SLASH}).shortcuts_down(self.DEFAULTS), [False, False, False])  # the key alone

    def test_with_another_modifier_it_is_another_shortcut(self):
        for other in (win.VK_SHIFT, win.VK_CONTROL, win.VK_LWIN, win.VK_RWIN):
            self.assertEqual(make(held={VK_ALT, other, US_SLASH}).shortcuts_down(self.DEFAULTS), [False, False, False], hex(other))

    def test_a_shortcut_the_person_chose_is_seen_with_exactly_its_modifiers_and_its_key(self):
        mine = [keys.Binding(frozenset({"ctrl", "shift"}), "k"), keys.Binding(frozenset({"cmd"}), "9"), keys.Binding(frozenset({"alt"}), ";")]
        k, nine, semicolon = ord("K"), 0x39, 0xBA

        self.assertEqual(make(held={win.VK_CONTROL, win.VK_SHIFT, k}).shortcuts_down(mine), [True, False, False])
        self.assertEqual(make(held={win.VK_LWIN, nine}).shortcuts_down(mine), [False, True, False])  # either Windows key
        self.assertEqual(make(held={win.VK_RWIN, nine}).shortcuts_down(mine), [False, True, False])
        self.assertEqual(make(held={VK_ALT, semicolon}).shortcuts_down(mine), [False, False, True])
        self.assertEqual(make(held={win.VK_CONTROL, k}).shortcuts_down(mine), [False, False, False])  # one of its two modifiers
        self.assertEqual(make(held={win.VK_CONTROL, win.VK_SHIFT, VK_ALT, k}).shortcuts_down(mine), [False, False, False])  # one more
        self.assertEqual(make(held={win.VK_CONTROL, win.VK_SHIFT, nine}).shortcuts_down(mine), [False, False, False])  # another key

    def test_any_modifier_is_a_modifier_down(self):
        for vk in (VK_ALT, win.VK_SHIFT, win.VK_CONTROL, win.VK_LWIN, win.VK_RWIN):
            self.assertTrue(make(held={vk}).modifier_down(), hex(vk))

        self.assertFalse(make(held={US_SLASH, ord("A")}).modifier_down())  # keys that are not modifiers

    def test_the_keys_are_the_places_on_the_keyboard_whatever_the_layout(self):
        layout = {0x35: 0xDF, 0x34: 0xBE, 0x33: 0xBC}  # a layout that has the key of "/" somewhere else
        system = make(held={VK_ALT, 0xDF}, layout=layout)

        self.assertEqual([system.shortcut_vks[key] for key in "/.,"], [0xDF, 0xBE, 0xBC])
        self.assertEqual(system.shortcuts_down(self.DEFAULTS), [True, False, False])

    def test_when_the_layout_cannot_say_the_keys_of_a_us_keyboard_are_used(self):
        system = make()

        self.assertEqual([system.shortcut_vks[key] for key in "/.,"], [US_SLASH, US_PERIOD, US_COMMA])
        self.assertEqual(system.shortcut_vks["k"], ord("K"))
        self.assertEqual(system.shortcut_vks["9"], 0x39)

    def test_escape_is_seen_while_held(self):
        self.assertTrue(make(held={VK_ESC}).escape_down())


class EngineTest(unittest.TestCase):
    def test_the_engine_runs_on_it(self):
        shown = []
        user32 = FakeUser32()
        system = win.WindowsSystem(show_step=shown.append, user32=user32)
        answers = {1: (400, 300), 2: (500, 400), 3: (600, 400), 4: (700, 400)}
        system.find_option = answers.get  # where an answer is is found through UI Automation, which only Windows has
        steps = [keys.Step(1, None, 0)]
        system.read_texts = lambda: ["Which colour is the sky?"]
        cycle = keys.StepCycle(steps, [0.2])
        positions = [(100, 100), (200, 200), (300, 300)]
        run = engine.PointerEngine(system, cycle, positions, keys.StepPhases(cycle), keys.SpokenCount([1]), threading.Event(), lambda: False, 0.1, bank=mock.Mock(answer=lambda texts: 3))
        cancel = threading.Event()

        user32.start = time.monotonic()
        user32.timeline += [(0.6, 0.8, VK_ALT), (0.6, 0.8, US_SLASH)]  # Alt+/ by hand

        thread = threading.Thread(target=run.run, args=(cancel,))

        thread.start()
        time.sleep(1.6)
        cancel.set()
        thread.join(3)

        pressed = [event[1] for event in user32.sent if event[0] == "key" and not event[3] & win.KEYEVENTF_KEYUP]
        moves = [(event[2], event[3]) for event in user32.sent if event[0] == "mouse" and event[1] & win.MOUSEEVENTF_MOVE]

        def where(spot):
            return win.to_normalized(spot[0], 0, 1920), win.to_normalized(spot[1], 0, 1080)

        self.assertEqual(shown, [0])  # Done starts the single round again
        self.assertEqual(set(pressed), {win.VKEYS["right"]})  # the arrow after each click, and no other key
        self.assertEqual(moves[0], where(answers[3]))  # the answer comes from the bank
        self.assertIn(where(positions[0]), moves)  # the click of Alt+/
        self.assertIn(where(answers[3]), moves[moves.index(where(positions[0])):])  # the next round reads the answer again


class ReadTextsTest(unittest.TestCase):
    """What the window in front says, asked through UI Automation (here a module of the same names, with controls that are plain objects)."""

    @staticmethod
    def fake_uiautomation(window, controls):
        module = mock.MagicMock()

        module.GetForegroundControl.return_value = window
        module.WalkControl.side_effect = lambda *_arguments, **_options: iter([(control, 0) for control in controls])

        return module

    def test_the_names_of_the_controls_are_the_texts_and_an_empty_one_is_not(self):
        window = mock.Mock(ProcessId=1)
        controls = [mock.Mock(Name="Which colour is the sky?"), mock.Mock(Name="  "), mock.Mock(Name=None), mock.Mock(Name="1-Red")]

        with mock.patch.dict(sys.modules, {"uiautomation": self.fake_uiautomation(window, controls)}):
            self.assertEqual(win.WindowsSystem.read_texts(), ["Which colour is the sky?", "1-Red"])

    def test_the_window_of_this_app_is_not_read(self):
        window = mock.Mock(ProcessId=os.getpid())

        with mock.patch.dict(sys.modules, {"uiautomation": self.fake_uiautomation(window, [mock.Mock(Name="1-Red")])}):
            self.assertEqual(win.WindowsSystem.read_texts(), [])


class CheckTest(unittest.TestCase):
    def test_the_check_says_what_windows_takes(self):
        lines = win.check(FakeUser32(desktop=(0, 0, 1920, 1080), cursor=(5, 6)))

        self.assertIn("desktop: 1920 x 1080 at (0, 0)", lines)
        self.assertIn("keys and clicks: allowed", lines)
        self.assertIn("cursor: (5, 6)", lines)

    def test_it_says_so_when_windows_does_not_take_them(self):
        lines = win.check(FakeUser32(accept=False))

        self.assertTrue(any(line.startswith("keys and clicks: NOT allowed") for line in lines))

    @unittest.skipIf(sys.platform == "win32", "on Windows there is a windll")
    def test_on_another_system_it_says_it_is_not_windows(self):
        self.assertEqual(win.check(), ["keys and clicks: NOT allowed: this is not Windows"])

        with self.assertRaises(engine.InputUnavailable):
            win.WindowsSystem()


class SoundsTest(unittest.TestCase):
    def test_the_click_is_played_with_winsound_from_a_file_made_here(self):
        fake = mock.Mock(SND_FILENAME=1, SND_ASYNC=2, SND_NODEFAULT=4)

        with tempfile.TemporaryDirectory() as folder, mock.patch.dict(sys.modules, {"winsound": fake}):
            sounds = win.Sounds(folder)

            sounds.ping()

            fake.PlaySound.assert_called_once_with(sounds.click_path, 1 | 2 | 4)
            self.assertTrue(Path(sounds.click_path).is_file())

    def test_the_speaker_starts_powershell_once_and_gives_it_each_line(self):
        process = mock.Mock()

        process.poll.return_value = None

        with mock.patch.object(win.subprocess, "Popen", return_value=process) as popen:
            speaker = win.Speaker()

            speaker.say("one")
            speaker.say("two")
            speaker.stop()

            self.assertEqual(popen.call_count, 1)
            self.assertEqual(popen.call_args.args[0][0], "powershell.exe")
            self.assertEqual([call.args[0] for call in process.stdin.write.call_args_list], ["one\n", "two\n", "\n"])  # the empty line stops it

            speaker.close()

            process.terminate.assert_called_once()

    def test_without_powershell_nothing_is_said_and_nothing_fails(self):
        with mock.patch.object(win.subprocess, "Popen", side_effect=OSError("no powershell")):
            speaker = win.Speaker()

            speaker.say("one")
            speaker.stop()
            speaker.close()

    def test_a_speaker_that_died_is_started_again(self):
        first, second = mock.Mock(), mock.Mock()

        first.poll.return_value = None
        second.poll.return_value = None

        with mock.patch.object(win.subprocess, "Popen", side_effect=[first, second]) as popen:
            speaker = win.Speaker()

            speaker.say("one")

            first.poll.return_value = 1  # it ended

            speaker.say("two")

            self.assertEqual(popen.call_count, 2)
            second.stdin.write.assert_called_once_with("two\n")


if __name__ == "__main__":
    unittest.main()
