"""Tests for mac_system.py, what Auto GPLX asks of macOS.

The calls of macOS are replaced by stand-ins that write down what they were asked, so nothing is pressed, clicked or played. They need a Mac
with PyObjC (pyobjc-framework-Quartz, -ApplicationServices and -Cocoa), and are skipped anywhere else.
"""

from pathlib import Path
import sys
import threading
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

try:
    if sys.platform != "darwin":
        raise ImportError("not a Mac")

    from ApplicationServices import AXValueCreate
    from Quartz import CGPoint, CGSize
    import mac_system
    import key_sequence as keys
    from key_sequence import KEY_CODES, SHORTCUTS

    AVAILABLE = True
except ImportError:
    AVAILABLE = False

if AVAILABLE:
    OPTION, SHIFT, COMMAND, CONTROL = (
        mac_system.kCGEventFlagMaskAlternate, mac_system.kCGEventFlagMaskShift, mac_system.kCGEventFlagMaskCommand, mac_system.kCGEventFlagMaskControl,
    )
LISTING = """\
Albert              en_US    # Hello! My name is Albert.
Daniel              en_GB    # Hello! My name is Daniel.
Eddy (English (US)) en_US    # Hello! My name is Eddy.
Samantha            en_US    # Hello! My name is Samantha.
Thomas              fr_FR    # Bonjour, je m'appelle Thomas.
"""


class Recorder:
    """Stands in for the events of Quartz: writes down what is created, flagged and posted, in order."""

    def __init__(self):
        self.log = []

    def key_event(self, _source, code, down):
        event = {"kind": "key", "code": code, "down": down, "flags": None}

        self.log.append(event)

        return event

    def mouse_event(self, _source, kind, point, _button):
        event = {"kind": kind, "point": tuple(point), "flags": None, "state": None}

        self.log.append(event)

        return event

    def set_flags(self, event, flags):
        event["flags"] = flags

    def set_field(self, event, _field, value):
        event["state"] = value

    def post(self, _tap, event):
        self.log.append(("post", event["kind"]))

    def warp(self, point):
        self.log.append(("warp", tuple(point)))

    def patched(self):
        return mock.patch.multiple(
            mac_system,
            CGEventCreateKeyboardEvent=self.key_event,
            CGEventCreateMouseEvent=self.mouse_event,
            CGEventSetFlags=self.set_flags,
            CGEventSetIntegerValueField=self.set_field,
            CGEventPost=self.post,
            CGWarpMouseCursorPosition=self.warp,
        )

    def posted(self):
        return [entry[1] for entry in self.log if isinstance(entry, tuple) and entry[0] == "post"]

    def events(self, kind):
        return [entry for entry in self.log if isinstance(entry, dict) and entry["kind"] == kind]


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class KeysAndClicksTest(unittest.TestCase):
    def setUp(self):
        self.recorder = Recorder()
        patch = self.recorder.patched()

        patch.start()
        self.addCleanup(patch.stop)

        sleep = mock.patch.object(mac_system.time, "sleep")

        sleep.start()
        self.addCleanup(sleep.stop)

    def test_a_key_goes_down_and_up_with_no_modifier_on_it(self):
        mac_system.MacSystem.press_key("1")

        downs = self.recorder.events("key")

        self.assertEqual([(event["code"], event["down"]) for event in downs], [(KEY_CODES["1"], True), (KEY_CODES["1"], False)])
        self.assertEqual([event["flags"] for event in downs], [0, 0])  # an Option the person still holds must not turn it into a shortcut
        self.assertEqual(self.recorder.posted(), ["key", "key"])

    def test_a_click_moves_the_pointer_there_and_presses_and_releases_with_no_modifier(self):
        mac_system.MacSystem.click(300, 200)

        moved = self.recorder.events(mac_system.kCGEventMouseMoved)
        downs = self.recorder.events(mac_system.kCGEventLeftMouseDown)
        ups = self.recorder.events(mac_system.kCGEventLeftMouseUp)

        self.assertIn(("warp", (300, 200)), self.recorder.log)
        self.assertEqual([event["point"] for event in moved + downs + ups], [(300, 200)] * 3)
        self.assertEqual([event["flags"] for event in moved + downs + ups], [0, 0, 0])  # a click made while Option is down is not an Option-click
        self.assertEqual(self.recorder.posted(), [mac_system.kCGEventMouseMoved, mac_system.kCGEventLeftMouseDown, mac_system.kCGEventLeftMouseUp])

    def test_a_double_click_is_two_presses_counted_one_and_two(self):
        mac_system.MacSystem.click(10, 20, 2, 0.01)

        self.assertEqual([event["state"] for event in self.recorder.events(mac_system.kCGEventLeftMouseDown)], [1, 2])
        self.assertEqual([event["state"] for event in self.recorder.events(mac_system.kCGEventLeftMouseUp)], [1, 2])

    def test_the_wait_ends_when_the_run_is_cancelled(self):
        cancel = threading.Event()

        self.assertFalse(mac_system.MacSystem.wait(cancel, 0.01))

        cancel.set()

        self.assertTrue(mac_system.MacSystem.wait(cancel, 5))


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class KeysHeldTest(unittest.TestCase):
    MINE = None  # the shortcuts of the tests, made when the module has its keys

    def held(self, flags, keys=()):
        """The shortcuts held when the modifiers in `flags` and the keys (codes) in `keys` are down."""
        return mock.patch.multiple(
            mac_system,
            CGEventSourceFlagsState=lambda _state: flags,
            CGEventSourceKeyState=lambda _state, key: key in keys,
        )

    def down(self, bindings=None):
        return mac_system.MacSystem.shortcuts_down(list(bindings or keys.DEFAULT_BINDINGS))

    def test_option_with_a_shortcut_key_is_that_shortcut(self):
        for index, (_name, key, _next) in enumerate(SHORTCUTS):
            with self.held(OPTION, [key]):
                self.assertEqual(self.down(), [position == index for position in range(len(SHORTCUTS))])

    def test_the_key_without_option_is_nothing(self):
        with self.held(0, [SHORTCUTS[0][1]]):
            self.assertEqual(self.down(), [False] * len(SHORTCUTS))

    def test_option_with_another_modifier_is_taken_for_no_shortcut_of_option_alone(self):
        for other in (SHIFT, COMMAND, CONTROL):
            with self.held(OPTION | other, [SHORTCUTS[0][1]]):
                self.assertEqual(self.down(), [False] * len(SHORTCUTS))

    def test_a_shortcut_the_person_chose_is_seen_with_exactly_its_modifiers_and_its_key(self):
        mine = [keys.Binding(frozenset({"ctrl", "shift"}), "k"), keys.Binding(frozenset({"cmd"}), "9"), keys.Binding(frozenset({"alt"}), ";")]
        code = keys.SHORTCUT_KEY_CODES

        with self.held(CONTROL | SHIFT, [code["k"]]):
            self.assertEqual(self.down(mine), [True, False, False])

        with self.held(COMMAND, [code["9"]]):
            self.assertEqual(self.down(mine), [False, True, False])

        with self.held(OPTION, [code[";"]]):
            self.assertEqual(self.down(mine), [False, False, True])

        with self.held(CONTROL, [code["k"]]):  # one of its two modifiers
            self.assertEqual(self.down(mine), [False, False, False])

        with self.held(CONTROL | SHIFT | OPTION, [code["k"]]):  # one more
            self.assertEqual(self.down(mine), [False, False, False])

        with self.held(CONTROL | SHIFT, [code["9"]]):  # the right modifiers, another key
            self.assertEqual(self.down(mine), [False, False, False])

    def test_the_old_shortcuts_are_not_seen_once_they_were_changed(self):
        mine = [keys.Binding(frozenset({"ctrl"}), "k")] + list(keys.DEFAULT_BINDINGS[1:])

        with self.held(OPTION, [SHORTCUTS[0][1]]):  # Option with slash: the first shortcut is no longer that
            self.assertEqual(self.down(mine), [False, False, False])

    def test_any_modifier_is_a_modifier_down(self):
        for flag in (OPTION, SHIFT, COMMAND, CONTROL):
            with self.held(flag):
                self.assertTrue(mac_system.MacSystem.modifier_down())

        with self.held(0):
            self.assertFalse(mac_system.MacSystem.modifier_down())

    def test_the_pointer_is_whole_numbers_and_the_left_button(self):
        point = mock.Mock(x=388.5, y=472.9)

        with mock.patch.multiple(mac_system, CGEventCreate=lambda _source: None, CGEventGetLocation=lambda _event: point,
                                 CGEventSourceButtonState=lambda _state, _button: 1):
            self.assertEqual(mac_system.MacSystem.pointer(), (388, 472, True))

    def test_escape_is_key_53(self):
        seen = []

        with mock.patch.object(mac_system, "CGEventSourceKeyState", lambda _state, key: seen.append(key) or True):
            self.assertTrue(mac_system.MacSystem.escape_down())

        self.assertEqual(seen, [53])


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class PermissionTest(unittest.TestCase):
    def test_asking_without_prompting_only_looks(self):
        with mock.patch.object(mac_system, "AXIsProcessTrusted", return_value=False) as looked, \
                mock.patch.object(mac_system, "AXIsProcessTrustedWithOptions") as asked:
            self.assertFalse(mac_system.trusted())

        looked.assert_called_once_with()
        asked.assert_not_called()

    def test_asking_with_a_prompt_lets_macos_explain(self):
        with mock.patch.object(mac_system, "AXIsProcessTrustedWithOptions", return_value=False) as asked:
            self.assertFalse(mac_system.trusted(prompt=True))

        self.assertEqual(asked.call_args.args[0], {mac_system.kAXTrustedCheckOptionPrompt: True})

    def test_the_check_says_what_the_mac_allows(self):
        with mock.patch.object(mac_system, "AXIsProcessTrusted", return_value=True):
            self.assertEqual(mac_system.check(), ["Accessibility: allowed"])

        with mock.patch.object(mac_system, "AXIsProcessTrusted", return_value=False):
            lines = mac_system.check()

        self.assertEqual(len(lines), 1)
        self.assertIn("NOT allowed", lines[0])
        self.assertIn("Privacy & Security > Accessibility", lines[0])


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class SoundsTest(unittest.TestCase):
    def setUp(self):
        self.started = []
        self.processes = []

        def popen(command, **_options):
            process = mock.Mock(args=command)

            process.poll.return_value = None
            self.started.append(command)
            self.processes.append(process)

            return process

        patch = mock.patch.object(mac_system.subprocess, "Popen", popen)

        patch.start()
        self.addCleanup(patch.stop)

    def test_the_voice_is_the_first_of_the_plain_english_ones_the_mac_has(self):
        self.assertEqual(mac_system.english_voice(LISTING), "Samantha")
        self.assertEqual(mac_system.english_voice(LISTING.replace("Samantha            en_US    # Hello! My name is Samantha.\n", "")), "Daniel")
        self.assertEqual(mac_system.english_voice("Albert              en_US    # Hello! My name is Albert.\nThomas              fr_FR    # Bonjour.\n"), None)
        self.assertEqual(mac_system.english_voice(""), None)
        self.assertEqual(mac_system.english_voice(LISTING + "Karen               en_AU    # Hello! My name is Karen.\n"), "Samantha")  # the order is that of PREFERRED_VOICES

    def test_the_click_plays_the_system_sound_through_afplay(self):
        sounds = mac_system.Sounds(voice=None)

        with mock.patch.object(mac_system.os.path, "exists", return_value=True):
            sounds.ping()

        self.assertEqual(self.started, [[mac_system.PLAYER, mac_system.SOUND_CLICK]])

    def test_no_sound_file_no_sound_and_no_error(self):
        sounds = mac_system.Sounds(voice=None)

        with mock.patch.object(mac_system.os.path, "exists", return_value=False):
            sounds.ping()
            sounds.camera()

        self.assertEqual(self.started, [])

    def test_the_camera_has_its_own_sound_and_a_fallback(self):
        sounds = mac_system.Sounds(voice=None)

        with mock.patch.object(mac_system.os.path, "exists", side_effect=lambda path: path == mac_system.SOUND_CAMERA):
            sounds.camera()

        with mock.patch.object(mac_system.os.path, "exists", side_effect=lambda path: path == mac_system.SOUND_CAMERA_FALLBACK):
            sounds.camera()

        self.assertEqual(self.started, [[mac_system.PLAYER, mac_system.SOUND_CAMERA], [mac_system.PLAYER, mac_system.SOUND_CAMERA_FALLBACK]])

    def test_the_count_is_said_with_the_chosen_voice_and_stops_the_last_one(self):
        sounds = mac_system.Sounds(voice="Samantha")

        sounds.say("three")
        sounds.say("four")

        self.assertEqual(self.started, [[mac_system.SPEAKER, "-v", "Samantha", "three"], [mac_system.SPEAKER, "-v", "Samantha", "four"]])
        self.processes[0].terminate.assert_called_once_with()  # what was being said is cut off: the number heard is the one now
        self.processes[1].terminate.assert_not_called()

    def test_with_no_voice_the_system_voice_speaks(self):
        mac_system.Sounds(voice=None).say("five")

        self.assertEqual(self.started, [[mac_system.SPEAKER, "five"]])

    def test_stop_cuts_off_what_is_being_said(self):
        sounds = mac_system.Sounds(voice=None)

        sounds.say("six")
        sounds.stop()

        self.processes[0].terminate.assert_called_once_with()

    def test_a_tool_that_is_missing_is_no_error(self):
        sounds = mac_system.Sounds(voice=None)

        with mock.patch.object(mac_system.subprocess, "Popen", side_effect=OSError("no such file")):
            sounds.say("seven")

        self.assertIsNone(sounds.speech)

    def test_the_system_hands_the_sounds_on(self):
        sounds = mock.Mock()
        system = mac_system.MacSystem(sounds=sounds)

        system.ping()
        system.say("one")
        system.stop_speaking()
        system.camera_sound()

        self.assertEqual([call[0] for call in sounds.method_calls], ["ping", "say", "stop", "camera"])

    def test_a_system_without_sounds_is_silent(self):
        system = mac_system.MacSystem()

        system.ping()
        system.say("one")
        system.stop_speaking()
        system.camera_sound()  # nothing to say, nothing to fail


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class KeepAwakeAndHidingTest(unittest.TestCase):
    def test_the_activity_begins_once_and_ends_when_the_run_does(self):
        info = mock.Mock()

        with mock.patch.object(mac_system, "NSProcessInfo") as process_info:
            process_info.processInfo.return_value = info
            info.beginActivityWithOptions_reason_.return_value = "token"

            system = mac_system.MacSystem()

            system.keep_awake("Pressing keys")
            system.keep_awake("Pressing keys")
            system.let_sleep()
            system.let_sleep()

        info.beginActivityWithOptions_reason_.assert_called_once_with(mac_system.NSActivityUserInitiated, "Pressing keys")
        info.endActivity_.assert_called_once_with("token")

    def test_closing_lets_the_mac_sleep_again(self):
        info = mock.Mock()

        with mock.patch.object(mac_system, "NSProcessInfo") as process_info:
            process_info.processInfo.return_value = info

            system = mac_system.MacSystem()

            system.keep_awake("Auto clicking")
            system.close()

        info.endActivity_.assert_called_once()

    def test_the_app_steps_aside_and_comes_back(self):
        with mock.patch("AppKit.NSApplication") as application:
            app = application.sharedApplication.return_value

            mac_system.MacSystem.hide_app()

            app.hide_.assert_called_once_with(None)

            mac_system.MacSystem.show_app()

            app.unhide_.assert_called_once_with(None)
            app.activateIgnoringOtherApps_.assert_called_once_with(True)


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class CameraTest(unittest.TestCase):
    def test_asking_the_real_mac_gives_yes_or_no(self):
        self.assertIn(mac_system.camera_in_use(), (True, False))  # this Mac's own CoreMediaIO: nothing is turned on by asking

    def test_no_devices_is_no_camera(self):
        class Media:
            def __init__(self, *_arguments):
                self.CMIOObjectGetPropertyDataSize = lambda *_a: 0  # the call worked, and the size of the list of devices is zero

                self.CMIOObjectGetPropertyData = lambda *_a: 1

        with mock.patch.object(mac_system.ctypes, "CDLL", Media):
            # the size is written through the pointer: stays 0
            self.assertFalse(mac_system.camera_in_use())

    def test_a_failed_call_is_no_camera(self):
        class Media:
            def __init__(self, *_arguments):
                self.CMIOObjectGetPropertyDataSize = lambda *_a: 1

                self.CMIOObjectGetPropertyData = lambda *_a: 1

        with mock.patch.object(mac_system.ctypes, "CDLL", Media):
            self.assertFalse(mac_system.camera_in_use())


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class StepTest(unittest.TestCase):
    def test_the_step_under_way_is_told_to_whoever_asked_to_be(self):
        told = []

        mac_system.MacSystem(show_step=told.append).show_step(3)
        mac_system.MacSystem(show_step=told.append).show_step(0)

        self.assertEqual(told, [3, 0])

    def test_with_nobody_to_tell_it_is_no_error(self):
        self.assertIsNone(mac_system.MacSystem().show_step(3))


@unittest.skipUnless(AVAILABLE, "needs a Mac with PyObjC")
class FindOptionTest(unittest.TestCase):
    """Where an answer is: asked of the app through Accessibility. The elements are dicts here, so no app is needed."""

    @staticmethod
    def node(value=None, title=None, description=None, middle=(0, 0), children=()):
        return {mac_system.kAXValueAttribute: value, mac_system.kAXTitleAttribute: title, mac_system.kAXDescriptionAttribute: description,
                mac_system.kAXChildrenAttribute: list(children), "middle": middle}

    def search(self, roots, number):
        with mock.patch.object(mac_system, "element_attribute", side_effect=lambda element, attribute: element.get(attribute)), \
                mock.patch.object(mac_system, "element_middle", side_effect=lambda element: element["middle"]):
            return mac_system.find_in(roots, number)

    def test_the_answer_is_found_deep_in_the_tree_by_its_value_title_or_description_and_its_middle_is_given(self):
        window = self.node(children=[
            self.node(value="Question 7"),
            self.node(children=[self.node(title="2-another question", middle=(5, 6)), self.node(description="1-c\u00e1i n\u00e0y n\u00e8", middle=(10, 20))]),
            self.node(value="3-third", middle=(7, 8)),
        ])

        self.assertEqual([self.search([window], number) for number in (1, 2, 3, 4)], [(10, 20), (5, 6), (7, 8), None])

    def test_a_text_with_all_the_answers_in_it_and_an_element_with_no_place_are_not_it(self):
        block = self.node(value="1-this one\n2-another question", middle=(1, 1))
        hidden = self.node(value="1-nowhere", middle=None)
        shown = self.node(value="1-here", middle=(3, 4))

        self.assertIsNone(self.search([block], 1))
        self.assertEqual(self.search([block, hidden, shown], 1), (3, 4))

    def test_every_text_of_the_window_is_read_level_by_level_and_what_is_empty_or_no_text_is_not(self):
        window = self.node(children=[
            self.node(title="Question 7?"),
            self.node(children=[self.node(value="1-this one"), self.node(description="  ")]),
            self.node(value=3),
        ])

        with mock.patch.object(mac_system, "element_attribute", side_effect=lambda element, attribute: element.get(attribute)):
            self.assertEqual(mac_system.texts_in([window]), ["Question 7?", "1-this one"])

    def test_the_middle_of_an_element_is_in_the_points_a_click_is_made_in(self):
        place = {
            mac_system.kAXPositionAttribute: AXValueCreate(mac_system.kAXValueCGPointType, CGPoint(100.25, 200)),
            mac_system.kAXSizeAttribute: AXValueCreate(mac_system.kAXValueCGSizeType, CGSize(300, 40)),
        }

        with mock.patch.object(mac_system, "element_attribute", side_effect=lambda element, attribute: element.get(attribute)):
            self.assertEqual(mac_system.element_middle(place), (250, 220))
            self.assertIsNone(mac_system.element_middle({}))


if __name__ == "__main__":
    unittest.main()
