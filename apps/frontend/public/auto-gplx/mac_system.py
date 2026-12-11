"""What Auto GPLX asks of macOS: the keys and clicks (Quartz events), where an answer is (Accessibility), the keys held, the Accessibility permission, the
sounds and the camera.

The window (qt_app.py) and the engine (engine.py) are the same as on Windows; this is the `system` they are given here.
Keys and clicks are posted as events of the session, and macOS lets that happen only for an app that has the Accessibility permission
(`trusted()`). Only this file talks to macOS, so the rest runs, and is tested, anywhere.
"""
import ctypes
import os
import re
import subprocess
import time
from collections import deque

from ApplicationServices import (
    AXIsProcessTrusted,
    AXIsProcessTrustedWithOptions,
    AXUIElementCopyAttributeValue,
    AXUIElementCreateApplication,
    AXUIElementSetAttributeValue,
    AXUIElementSetMessagingTimeout,
    AXValueGetValue,
    kAXChildrenAttribute,
    kAXDescriptionAttribute,
    kAXErrorSuccess,
    kAXFocusedWindowAttribute,
    kAXPositionAttribute,
    kAXSizeAttribute,
    kAXTitleAttribute,
    kAXTrustedCheckOptionPrompt,
    kAXValueAttribute,
    kAXValueCGPointType,
    kAXValueCGSizeType,
    kAXWindowsAttribute,
)
from Foundation import NSActivityUserInitiated, NSProcessInfo
from Quartz import (
    CGEventCreate,
    CGEventCreateKeyboardEvent,
    CGEventCreateMouseEvent,
    CGEventGetLocation,
    CGEventPost,
    CGEventSetFlags,
    CGEventSetIntegerValueField,
    CGEventSourceButtonState,
    CGEventSourceFlagsState,
    CGEventSourceKeyState,
    CGWarpMouseCursorPosition,
    kCGEventFlagMaskAlternate,
    kCGEventFlagMaskCommand,
    kCGEventFlagMaskControl,
    kCGEventFlagMaskShift,
    kCGEventLeftMouseDown,
    kCGEventLeftMouseUp,
    kCGEventMouseMoved,
    kCGEventSourceStateCombinedSessionState,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGMouseEventClickState,
)

from key_sequence import KEY_CODES, SHORTCUT_KEY_CODES, option_matches

ESCAPE_KEY = 53  # kVK_Escape
KEY_GAP = 0.02  # between a key going down and coming up
SOUND_CLICK = "/System/Library/Sounds/Tink.aiff"
SOUND_CAMERA = "/System/Library/Components/CoreAudio.component/Contents/SharedSupport/SystemSounds/system/Screen Capture.aif"
SOUND_CAMERA_FALLBACK = "/System/Library/Sounds/Glass.aiff"
PLAYER = "/usr/bin/afplay"
SPEAKER = "/usr/bin/say"
SEARCH_LIMIT = 4000  # the most elements one look for an answer goes through: the window of an app has some hundreds
SEARCH_TIME = 2.0  # seconds one look may take
APP_TIMEOUT = 1.0  # seconds an app has to answer a question about its elements
MANUAL_ACCESSIBILITY = "AXManualAccessibility"  # what an app made with Chromium (Electron...) is told so that it builds the tree of its elements: it does not for an app that says nothing
told = set()  # the apps (by pid) that were told to build the tree
PREFERRED_VOICES = ("Samantha", "Daniel", "Karen", "Moira", "Tessa")  # plain English voices, in the order tried
ACCESSIBILITY_TEXT = (
    "Auto GPLX is not allowed to press keys and click yet. Turn it on in System Settings > Privacy & Security > Accessibility; "
    "it works as soon as it is on."
)
ACCESSIBILITY_SETTINGS = "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"  # the page of System Settings where it is turned on


def trusted(prompt=False):
    """Whether macOS lets this app press keys and click. `prompt`: when it does not, macOS explains and offers the settings."""
    if prompt:
        return bool(AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True}))

    return bool(AXIsProcessTrusted())


def open_accessibility_settings():
    """Open the page of System Settings where Accessibility is turned on: macOS explains it once only, so this is how the person gets there again."""
    subprocess.run(["/usr/bin/open", ACCESSIBILITY_SETTINGS], check=False)


def cursor_position():
    point = CGEventGetLocation(CGEventCreate(None))

    return point.x, point.y


def left_button_down():
    return bool(CGEventSourceButtonState(kCGEventSourceStateCombinedSessionState, kCGMouseButtonLeft))


def escape_pressed():
    return bool(CGEventSourceKeyState(kCGEventSourceStateCombinedSessionState, ESCAPE_KEY))


MODIFIER_MASKS = (
    ("ctrl", kCGEventFlagMaskControl), ("alt", kCGEventFlagMaskAlternate), ("shift", kCGEventFlagMaskShift), ("cmd", kCGEventFlagMaskCommand),
)  # alt is Option and cmd is Command


def modifiers_held():
    """The modifier keys held now, as a set of names of key_sequence.MODIFIERS (caps lock and fn are not counted)."""
    flags = CGEventSourceFlagsState(kCGEventSourceStateCombinedSessionState)

    return frozenset(name for name, mask in MODIFIER_MASKS if flags & mask)


def modifier_down():
    """Whether any modifier key is held."""
    return bool(modifiers_held())


def shortcuts_down(bindings):
    """For each of `bindings`, whether it is held now: its key together with exactly its modifiers. (A Command+Option or a Shift+Option that other
    apps use for their own things is not taken for Option alone.)"""
    held = modifiers_held()

    return [held == binding.mods and bool(CGEventSourceKeyState(kCGEventSourceStateCombinedSessionState, SHORTCUT_KEY_CODES[binding.key])) for binding in bindings]


def force_click(x, y, count=1, gap=0.02, flags=None):
    """Warp the cursor to (x, y) and click there `count` times, wherever the user's hand is.

    `flags` (0 for none) replaces the modifier keys the events carry; left out, they carry what the system gives them.
    """
    point = (x, y)
    moved = CGEventCreateMouseEvent(None, kCGEventMouseMoved, point, kCGMouseButtonLeft)

    CGWarpMouseCursorPosition(point)

    if flags is not None:
        CGEventSetFlags(moved, flags)

    CGEventPost(kCGHIDEventTap, moved)
    time.sleep(gap)

    for number in range(1, count + 1):
        for kind in (kCGEventLeftMouseDown, kCGEventLeftMouseUp):
            event = CGEventCreateMouseEvent(None, kind, point, kCGMouseButtonLeft)

            if flags is not None:
                CGEventSetFlags(event, flags)

            CGEventSetIntegerValueField(event, kCGMouseEventClickState, number)
            CGEventPost(kCGHIDEventTap, event)
            time.sleep(gap)


def element_attribute(element, attribute):
    """What an element of an app says of itself under `attribute`, or None when it says nothing (or the app does not answer)."""
    error, value = AXUIElementCopyAttributeValue(element, attribute, None)

    return value if error == kAXErrorSuccess else None


def element_middle(element):
    """The middle (x, y) of an element on the screen, in the points that a click is made in, or None when it has no place or no size."""
    position, size = element_attribute(element, kAXPositionAttribute), element_attribute(element, kAXSizeAttribute)

    if position is None or size is None:
        return None

    found_position, point = AXValueGetValue(position, kAXValueCGPointType, None)
    found_size, area = AXValueGetValue(size, kAXValueCGSizeType, None)

    if not (found_position and found_size) or area.width <= 0 or area.height <= 0:
        return None

    return round(point.x + area.width / 2), round(point.y + area.height / 2)


def walk(roots, now=time.monotonic):
    """The elements going down from `roots` a level at a time, until there are no more, SEARCH_TIME is up or SEARCH_LIMIT of them went by."""
    queue = deque(roots)
    deadline = now() + SEARCH_TIME

    for _ in range(SEARCH_LIMIT):
        if not queue or now() > deadline:
            return

        element = queue.popleft()

        yield element

        queue.extend(element_attribute(element, kAXChildrenAttribute) or ())


def element_texts(element):
    """What an element says of itself in words: its value, its title and its description (those it has)."""
    texts = (element_attribute(element, attribute) for attribute in (kAXValueAttribute, kAXTitleAttribute, kAXDescriptionAttribute))

    return [text for text in texts if isinstance(text, str) and text.strip()]


def find_in(roots, number, now=time.monotonic):
    """The middle of the first element, going down from `roots` a level at a time, whose text (its value, its title or its description) is the answer `number`.

    None when there is none, or when the look took SEARCH_TIME or went through SEARCH_LIMIT elements.
    """
    for element in walk(roots, now):
        if any(option_matches(text, number) for text in element_texts(element)):
            middle = element_middle(element)

            if middle is not None:
                return middle

    return None


def texts_in(roots, now=time.monotonic):
    """Every text that the elements going down from `roots` say (the question and the answers among them), with the same limits as find_in."""
    return [text for element in walk(roots, now) for text in element_texts(element)]


def front_app_element():
    """The element of the app in front, or None when that is this one (its window has not stepped aside yet)."""
    from AppKit import NSWorkspace

    app = NSWorkspace.sharedWorkspace().frontmostApplication()

    if app is None or app.processIdentifier() == os.getpid():
        return None

    element = AXUIElementCreateApplication(app.processIdentifier())

    AXUIElementSetMessagingTimeout(element, APP_TIMEOUT)

    if app.processIdentifier() not in told:
        told.add(app.processIdentifier())
        AXUIElementSetAttributeValue(element, MANUAL_ACCESSIBILITY, True)  # an app that does not know it is refused, which is no matter

    return element


def front_windows(element):
    """The window in front of an app, or all its windows when none is."""
    window = element_attribute(element, kAXFocusedWindowAttribute)

    return [window] if window is not None else list(element_attribute(element, kAXWindowsAttribute) or ())


def find_option(number):
    """Where the answer that begins with `number` and a dash is, in the window in front of the app in front (None when it is not there): asked of the app
    itself through Accessibility, which says the text and the place of what it shows, so nothing on the screen is read."""
    element = front_app_element()

    if element is None:
        return None

    return find_in(front_windows(element), number)


def read_texts():
    """Every text the window in front of the app in front says (empty when there is none, or it is this one): what the Smart Pointer tab reads the question in."""
    element = front_app_element()

    if element is None:
        return []

    return texts_in(front_windows(element))


def press_key(code, gap=KEY_GAP):
    """Press and release a key, whichever app is in front."""
    for down in (True, False):
        event = CGEventCreateKeyboardEvent(None, code, down)

        CGEventSetFlags(event, 0)  # a modifier the person holds must not turn the key into a shortcut
        CGEventPost(kCGHIDEventTap, event)
        time.sleep(gap)


class PropertyAddress(ctypes.Structure):
    _fields_ = [("selector", ctypes.c_uint32), ("scope", ctypes.c_uint32), ("element", ctypes.c_uint32)]


def four_chars(text):
    return int.from_bytes(text.encode(), "big")


def camera_in_use():
    """True while any camera is running, whichever app uses it: the same state as the green dot in the menu bar."""
    media = ctypes.CDLL("/System/Library/Frameworks/CoreMediaIO.framework/CoreMediaIO")

    media.CMIOObjectGetPropertyDataSize.restype = ctypes.c_int32
    media.CMIOObjectGetPropertyData.restype = ctypes.c_int32

    devices = PropertyAddress(four_chars("dev#"), four_chars("glob"), 0)
    running = PropertyAddress(four_chars("gone"), four_chars("glob"), 0)
    size = ctypes.c_uint32(0)

    if media.CMIOObjectGetPropertyDataSize(1, ctypes.byref(devices), 0, None, ctypes.byref(size)) != 0 or size.value == 0:
        return False

    ids = (ctypes.c_uint32 * (size.value // 4))()
    used = ctypes.c_uint32(0)

    if media.CMIOObjectGetPropertyData(1, ctypes.byref(devices), 0, None, size, ctypes.byref(used), ids) != 0:
        return False

    for device in ids:
        value = ctypes.c_uint32(0)

        if media.CMIOObjectGetPropertyData(device, ctypes.byref(running), 0, None, 4, ctypes.byref(used), ctypes.byref(value)) == 0 and value.value:
            return True

    return False


def english_voice(listing=None):
    """The name of the first PREFERRED_VOICES voice this Mac has, or None to speak with the system voice. `listing`: the output of `say -v ?`."""
    if listing is None:
        try:
            listing = subprocess.run([SPEAKER, "-v", "?"], capture_output=True, text=True, timeout=10).stdout
        except (OSError, subprocess.SubprocessError):
            return None

    names = set()

    for line in listing.splitlines():
        found = re.match(r"^(.+?)\s+[a-z]{2,3}_[A-Za-z0-9]{2,4}\s+#", line)

        if found:
            names.add(found.group(1).strip())

    return next((name for name in PREFERRED_VOICES if name in names), None)


class Sounds:
    """The click, the sound of the camera and the spoken count, through the tools macOS has (afplay and say)."""

    def __init__(self, voice=False):
        self.voice = english_voice() if voice is False else voice  # False: look for one; None: the system voice
        self.speech = None
        self.running = []

    def start(self, command):
        self.running = [process for process in self.running if process.poll() is None]  # the ones done are let go of

        try:
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return None

        self.running.append(process)

        return process

    def play(self, path):
        if os.path.exists(path):
            self.start([PLAYER, path])

    def ping(self):
        self.play(SOUND_CLICK)

    def camera(self):
        self.play(SOUND_CAMERA if os.path.exists(SOUND_CAMERA) else SOUND_CAMERA_FALLBACK)

    def stop(self):
        if self.speech is not None and self.speech.poll() is None:
            self.speech.terminate()

    def say(self, words):
        """Says the count now, however far the last one got: the number heard is the number of presses so far."""
        self.stop()

        self.speech = self.start([SPEAKER, *(["-v", self.voice] if self.voice else []), words])


class MacSystem:
    """What the keys engine (engine.py) and the window ask of macOS: the keys and clicks, the keys held, and the sounds."""

    def __init__(self, sounds=None, show_step=None):
        self.sounds = sounds
        self.shown = show_step  # told which step is under way (0 is the first), from the thread of the engine
        self.activity = None

    now = staticmethod(time.monotonic)

    @staticmethod
    def wait(cancel, seconds):
        return cancel.wait(seconds)

    @staticmethod
    def press_key(name):
        press_key(KEY_CODES[name])

    @staticmethod
    def click(x, y, count=1, gap=0.02):
        force_click(x, y, count, gap, flags=0)  # no flag: a click made while a modifier is still down would be a modified click

    @staticmethod
    def find_option(number):
        return find_option(number)

    @staticmethod
    def read_texts():
        return read_texts()

    @staticmethod
    def shortcuts_down(bindings):
        return shortcuts_down(bindings)

    @staticmethod
    def modifier_down():
        return modifier_down()

    @staticmethod
    def pointer():
        """(x, y, whether the left button is down): where the pointer is, on the whole desktop."""
        x, y = cursor_position()

        return int(x), int(y), left_button_down()

    @staticmethod
    def escape_down():
        return escape_pressed()

    def ping(self):
        if self.sounds is not None:
            self.sounds.ping()

    def stop_speaking(self):
        if self.sounds is not None:
            self.sounds.stop()

    def say(self, words):
        if self.sounds is not None:
            self.sounds.say(words)

    @staticmethod
    def camera_in_use():
        return camera_in_use()

    def camera_sound(self):
        if self.sounds is not None:
            self.sounds.camera()

    def show_step(self, index):
        if self.shown is not None:
            self.shown(index)

    def keep_awake(self, reason):
        """Keeps macOS from slowing the timers down while this app is in the background or has no window."""
        if self.activity is None:
            self.activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(NSActivityUserInitiated, reason)

    def let_sleep(self):
        if self.activity is not None:
            NSProcessInfo.processInfo().endActivity_(self.activity)

            self.activity = None

    @staticmethod
    def hide_app():
        """The keys go to the app that comes to the front, not to this one: this one steps aside, as when Command+H is pressed."""
        from AppKit import NSApplication

        NSApplication.sharedApplication().hide_(None)

    @staticmethod
    def show_app():
        from AppKit import NSApplication

        app = NSApplication.sharedApplication()

        app.unhide_(None)
        app.activateIgnoringOtherApps_(True)

    def close(self):
        self.let_sleep()


def check():
    """The lines of `auto-gplx --check`: what this Mac lets the app do."""
    if trusted():
        return ["Accessibility: allowed"]

    return ["Accessibility: NOT allowed. " + ACCESSIBILITY_TEXT]
