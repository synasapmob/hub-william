"""Click a saved screen position on a timer, or non-stop, until cancelled or Esc is pressed (macOS only).

Run: .venv/bin/python autogplx.py
Needs Accessibility permission for the app that runs Python (Terminal, iTerm...) or for Auto GPLX.app.
"""
import ctypes
import json
import threading
import time
import traceback

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyRegular,
    NSBackingStoreBuffered,
    NSButton,
    NSColor,
    NSControlSizeLarge,
    NSControlStateValueOff,
    NSControlStateValueOn,
    NSFont,
    NSFontAttributeName,
    NSFontWeightMedium,
    NSForegroundColorAttributeName,
    NSGridCell,
    NSGridCellPlacementCenter,
    NSMaxYEdge,
    NSPopover,
    NSPopoverBehaviorTransient,
    NSTextAlignmentLeft,
    NSViewController,
    NSGridView,
    NSImage,
    NSImageScaleProportionallyUpOrDown,
    NSImageSymbolConfiguration,
    NSImageSymbolScaleLarge,
    NSImageView,
    NSLayoutAttributeCenterX,
    NSLayoutAttributeLeading,
    NSMenu,
    NSMenuItem,
    NSPopUpButton,
    NSSegmentedControl,
    NSSegmentSwitchTrackingSelectOne,
    NSSound,
    NSSpeechSynthesizer,
    NSStackView,
    NSStackViewDistributionFill,
    NSTextAlignmentCenter,
    NSTextAttachment,
    NSTextField,
    NSUserInterfaceLayoutOrientationHorizontal,
    NSUserInterfaceLayoutOrientationVertical,
    NSView,
    NSWindow,
    NSWindowStyleMaskClosable,
    NSWindowStyleMaskMiniaturizable,
    NSWindowStyleMaskTitled,
)
from ApplicationServices import AXIsProcessTrusted, AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
from Foundation import NSActivityUserInitiated, NSMutableAttributedString, NSAttributedString, NSObject, NSProcessInfo, NSRunLoop, NSRunLoopCommonModes, NSTimer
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

from app_state import as_bool, as_int, as_position, as_text, load_state, state_path, write_state
from click_timing import ALWAYS, DEFAULT_FIRST_CLICKS, DEFAULT_TEXT, FIRST_CLICKS_GAP, HINT_TEXT, TIMER, next_deadline, parse_first_clicks, parse_interval, save_title, wait_until
from engine import KeysEngine
from key_sequence import (
    DEFAULT_PRESS_DELAYS,
    DEFAULT_ROWS,
    DEFAULT_THEN,
    DEFAULT_THEN_DELAYS,
    DEFAULT_TIMER,
    ENTRY_CHOICES,
    ENTRY_DELAY,
    KEY_CODES,
    MAX_STEPS,
    SAY_EVERY,
    SHORTCUT_ABOUT,
    SHORTCUTS,
    KeyCycle,
    Phases,
    SpokenCount,
    Step,
    missing_spots,
    parse_clock,
    parse_delays,
    parse_key,
    rows_from_state,
    spot_text,
    spot_users,
    state_from_rows,
    step_from_state,
    warning_text,
)
from screen_ocr import RegionPicker, capture_region, has_screen_access, image_bytes, recognize_text, request_screen_access, thumbnail
from screen_region import COMPARE_SCREEN, COMPARE_TITLES, MODE_TITLES, Watcher, fingerprint, format_rect

TAB_CLICK, TAB_KEYBOARD = 0, 1  # tabs under the title
EXTENSIONS = {  # key: (icon, word, what it means for VoiceOver)
    "click_sound": ("speaker.wave.2", "Click", "Sound on click"),
    "camera_sound": ("speaker.wave.2", "Camera", "Sound when the camera turns on"),
    "ocr": ("text.viewfinder", "OCR", "Sound when the text in a region of the screen changes"),
    "count": ("textformat.123", "Count", "Say aloud how many times the Then key has been pressed"),
}
APP_TITLE = "Auto GPLX"
START_TEXT = "Start click"
CANCEL_TEXT = "Cancel (ESC)"
ESCAPE_KEY = 53  # kVK_Escape
PERMISSION_WAIT_SECONDS = 120  # how long to wait for the Accessibility permission before quitting
FIRST_CLICKS_ICON = "hand.tap"
SOUND_CLICK = "Tink"
SOUND_CAMERA = "/System/Library/Components/CoreAudio.component/Contents/SharedSupport/SystemSounds/system/Screen Capture.aif"
SOUND_CAMERA_FALLBACK = "Glass"
CAMERA_CHECK_SECONDS = 0.5
SOUND_OCR = "Ping"
OCR_INTERVAL = 5.0  # seconds between two reads of the region
OCR_FIRST_SCAN_DELAY = 1.0  # lets the animation that brings the window back end before the first capture, which is the baseline
OCR_BLOCKED_TEXT = "Stop the run to choose a region"
START_KEYS_TEXT = "Start keys"
REFRESH_TEXT = "Refresh"
REFRESH_WIDTH = 104
KEY_GAP = 0.02  # between a key going down and coming up
DELAYS_FIELD_WIDTH = 150
SHORTCUT_NAME_WIDTH, SPOT_CHIP_WIDTH, COORDINATE_WIDTH, POPOVER_WIDTH = 46, 240, 72, 280
STEP_NUMBER_WIDTH, STEP_KEY_WIDTH, STEP_ENTRY_WIDTH, STEP_TIME_WIDTH, STEP_REMOVE_WIDTH, STEP_GAP = 30, 52, 84, 60, 28, 6  # a row of the list is as wide as the two fields above (248) and a little more
PREFERRED_VOICES = ("Samantha", "Daniel", "Karen", "Moira", "Tessa")  # plain English voices, in the order tried
STATE_SAVE_SECONDS = 2.0  # how often the app looks whether what it keeps for the next run has changed
WIDTH = 440
CONTENT_WIDTH = WIDTH - 64
TOP_INSET = 30
BOTTOM_INSET = 24
MIN_GAP = 16  # the least space between the two sections
SECTION_GAP = 40  # the space between them at the default window height


def cursor_position():
    point = CGEventGetLocation(CGEventCreate(None))

    return point.x, point.y


def left_button_down():
    return CGEventSourceButtonState(kCGEventSourceStateCombinedSessionState, kCGMouseButtonLeft)


def escape_pressed():
    return CGEventSourceKeyState(kCGEventSourceStateCombinedSessionState, ESCAPE_KEY)


def english_voice():
    """The identifier of the first PREFERRED_VOICES voice this Mac has, or None to speak with the system voice."""
    voices = {
        str(NSSpeechSynthesizer.attributesForVoice_(voice)["VoiceName"]): voice for voice in NSSpeechSynthesizer.availableVoices()
    }

    return next((voices[name] for name in PREFERRED_VOICES if name in voices), None)


def option_down():
    return bool(CGEventSourceFlagsState(kCGEventSourceStateCombinedSessionState) & kCGEventFlagMaskAlternate)


def option_only():
    """True while Option is held and no other modifier is, so a Command+Option or Shift+Option combination, which other
    apps use for their own things, is not taken for a shortcut."""
    others = kCGEventFlagMaskShift | kCGEventFlagMaskControl | kCGEventFlagMaskCommand | kCGEventFlagMaskAlternate

    return (CGEventSourceFlagsState(kCGEventSourceStateCombinedSessionState) & others) == kCGEventFlagMaskAlternate


def shortcuts_down():
    """For each of SHORTCUTS, whether it is held now: its key together with Option, and no other modifier."""
    held = option_only()

    return [held and bool(CGEventSourceKeyState(kCGEventSourceStateCombinedSessionState, key)) for _name, key, _next in SHORTCUTS]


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


def play(sound):
    sound.stop()
    sound.play()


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


def press_key(code, gap=KEY_GAP):
    """Press and release a key, whichever app is in front."""
    for down in (True, False):
        event = CGEventCreateKeyboardEvent(None, code, down)

        CGEventSetFlags(event, 0)  # a modifier the person holds must not turn the key into a shortcut
        CGEventPost(kCGHIDEventTap, event)
        time.sleep(gap)


class MacSystem:
    """What the keys engine (engine.py) asks of macOS: the keys and clicks, the keys held, and the sounds."""

    def __init__(self, controller):
        self.controller = controller

    now = staticmethod(time.monotonic)

    @staticmethod
    def wait(cancel, seconds):
        return cancel.wait(seconds)

    @staticmethod
    def press_key(name):
        press_key(KEY_CODES[name])

    @staticmethod
    def click(x, y):
        force_click(x, y, 1, flags=0)  # no flag: a click made while Option is still down would be an Option-click

    @staticmethod
    def shortcuts_down():
        return shortcuts_down()

    @staticmethod
    def modifier_down():
        return option_down()

    def on_main(self, selector, argument=None):
        self.controller.performSelectorOnMainThread_withObject_waitUntilDone_(selector, argument, False)

    def ping(self):
        self.on_main("playClick:")

    def say(self, words):
        self.on_main("sayCount:", words)

    def show_step(self, number):
        self.on_main("showStep:", number)


def make_label(text, size=13, bold=False, secondary=False):
    label = NSTextField.labelWithString_(text)

    label.setFont_(NSFont.boldSystemFontOfSize_(size) if bold else NSFont.systemFontOfSize_(size))
    label.setTextColor_(NSColor.secondaryLabelColor() if secondary else NSColor.labelColor())

    return label


def make_segmented(labels):
    control = NSSegmentedControl.segmentedControlWithLabels_trackingMode_target_action_(
        labels, NSSegmentSwitchTrackingSelectOne, None, None
    )

    control.setSelectedSegment_(0)

    return control


def extension_title(key, color):
    """The checkbox title: an icon, then a word."""
    symbol, word, description = EXTENSIONS[key]
    image = NSImage.imageWithSystemSymbolName_accessibilityDescription_(symbol, description)
    icon = NSTextAttachment.alloc().init()

    icon.setImage_(image)
    icon.setBounds_(((0, -3), (image.size().width, image.size().height)))  # sits on the baseline of the word

    title = NSMutableAttributedString.alloc().initWithAttributedString_(NSAttributedString.attributedStringWithAttachment_(icon))
    attributes = {NSFontAttributeName: NSFont.systemFontOfSize_(13), NSForegroundColorAttributeName: color}

    title.appendAttributedString_(NSAttributedString.alloc().initWithString_attributes_(f" {word}", attributes))
    title.addAttribute_value_range_(NSForegroundColorAttributeName, color, (0, 1))  # tints the icon like the word

    return title


def make_extension(key, target=None, action=None):
    button = NSButton.checkboxWithTitle_target_action_(EXTENSIONS[key][1], target, action)

    button.setAttributedTitle_(extension_title(key, NSColor.labelColor()))
    button.setAccessibilityLabel_(EXTENSIONS[key][2])

    return button


def make_first_clicks(delegate):
    """The first-clicks setting: an icon, a number and the word Click. Returns the row and its three parts."""
    icon = NSImageView.imageViewWithImage_(NSImage.imageWithSystemSymbolName_accessibilityDescription_(FIRST_CLICKS_ICON, None))
    field = NSTextField.textFieldWithString_(DEFAULT_FIRST_CLICKS)
    label = make_label("Click")

    icon.setContentTintColor_(NSColor.labelColor())
    icon.setImageScaling_(NSImageScaleProportionallyUpOrDown)
    field.setAlignment_(NSTextAlignmentCenter)
    field.setDelegate_(delegate)
    field.setAccessibilityLabel_("Clicks made as soon as Start is pressed")
    fix_width(icon, 16)
    icon.heightAnchor().constraintEqualToConstant_(16).setActive_(True)
    fix_width(field, 34)

    return make_row([icon, field, label], 6), icon, field, label


def make_row(views, spacing):
    row = NSStackView.stackViewWithViews_(views)

    row.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
    row.setSpacing_(spacing)

    return row


def fix_width(view, width):
    view.widthAnchor().constraintEqualToConstant_(width).setActive_(True)


def make_input(text, width, delegate):
    field = NSTextField.textFieldWithString_(text)

    field.setAlignment_(NSTextAlignmentCenter)
    field.setDelegate_(delegate)
    fix_width(field, width)

    return field


def make_caption(text, width):
    """A small grey title that sits over an input of the same width."""
    label = make_label(text, size=12, secondary=True)

    label.setAlignment_(NSTextAlignmentCenter)
    fix_width(label, width)

    return label


class StepRow:
    """The views of one row of the list of steps: its number (a click on it starts the keys there), its key, what it fires when it begins,
    its time, and the x that removes it. The buttons carry the index of the row as their tag, which the controller renumbers."""

    def __init__(self, controller, key, entry, clock):
        self.number = NSButton.buttonWithTitle_target_action_("1", controller, b"chooseStepClicked:")
        self.key = make_input(key, STEP_KEY_WIDTH, controller)
        self.entry = NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (STEP_ENTRY_WIDTH, 26)), False)
        self.time = make_input(clock, STEP_TIME_WIDTH, controller)
        self.remove = NSButton.buttonWithTitle_target_action_("x", controller, b"removeStepClicked:")

        self.number.setToolTip_("Start the keys from this step")
        self.key.setToolTip_("The key this step presses: a letter, a number, an arrow (arrow-right), space, return or tab")
        self.entry.addItemsWithTitles_(["none"] + [SHORTCUTS[index][0] for index in ENTRY_CHOICES if index is not None])
        self.entry.selectItemAtIndex_(ENTRY_CHOICES.index(entry) if entry in ENTRY_CHOICES else 0)
        self.entry.setTarget_(controller)
        self.entry.setAction_(b"stepEntryChanged:")
        self.entry.setToolTip_(f"What fires {ENTRY_DELAY:g} s after this step begins")
        self.time.setToolTip_(
            f"How long this step lasts. When it is up {SHORTCUTS[0][0]} fires and the next step begins; 00:00 keeps it until you press {SHORTCUTS[0][0]}"
        )
        self.remove.setToolTip_("Remove this step")

        fix_width(self.number, STEP_NUMBER_WIDTH)
        fix_width(self.entry, STEP_ENTRY_WIDTH)
        fix_width(self.remove, STEP_REMOVE_WIDTH)

        self.view = make_row([self.number, self.key, self.entry, self.time, self.remove], STEP_GAP)

    def values(self):
        """(key, entry, time): the key and the time as typed, the entry as an index of SHORTCUTS or None."""
        return str(self.key.stringValue()), ENTRY_CHOICES[self.entry.indexOfSelectedItem()], str(self.time.stringValue())

    def set_number(self, index, current):
        self.number.setTag_(index)
        self.remove.setTag_(index)

        # the number of the step the keys are in is bold and in the colour of the system (a plain title cannot be coloured on this button)
        color = NSColor.controlAccentColor() if current else NSColor.labelColor()
        font = NSFont.boldSystemFontOfSize_(14) if current else NSFont.systemFontOfSize_(13)

        self.number.setAttributedTitle_(NSAttributedString.alloc().initWithString_attributes_(str(index + 1), {NSFontAttributeName: font, NSForegroundColorAttributeName: color}))

    def set_enabled(self, enabled, removable):
        for control in (self.number, self.key, self.entry, self.time):
            control.setEnabled_(enabled)

        self.remove.setEnabled_(enabled and removable)


class AutoGPLX(NSObject):
    @objc.python_method
    def setup(self):
        self.position = None
        self.capturing = False
        self.seen_up = False
        self.capture_timer = None
        self.capture_escape_was_down = False
        self.cancel = None
        self.permission_timer = None
        self.permission_deadline = 0
        self.activity = None
        self.always = False
        self.interval = 0
        self.deadline = 0
        self.clicks = 1
        self.first_clicks = 1
        self.click_sound_on = False
        self.click_sound = NSSound.soundNamed_(SOUND_CLICK)
        self.camera_sound = NSSound.alloc().initWithContentsOfFile_byReference_(SOUND_CAMERA, True)
        self.camera_timer = None
        self.camera_was_on = False
        self.watch_activity = None
        self.ocr_sound = NSSound.soundNamed_(SOUND_OCR)
        self.ocr_picker = None
        self.ocr_cancel = None
        self.ocr_region = None
        self.ocr_mode = None
        self.ocr_compare = None
        self.ocr_activity = None
        self.window_hidden = False  # true while the keys run and this app is out of their way
        self.refresh_requested = threading.Event()  # set by Refresh while the keys run; the run starts over when it sees it
        self.count_on = False  # say the count aloud now and then, as the Then key is pressed
        self.spoken = SpokenCount(SAY_EVERY)  # lives as long as the app: only a change of the Press number starts it again
        self.speech = NSSpeechSynthesizer.alloc().init()
        self.shortcut_positions = [None] * len(SHORTCUTS)  # where each shortcut clicks
        self.step_rows = []  # the list of steps, a row each
        self.current_step = 0  # the step the keys run in, or start from
        self.capture_target = None  # the shortcut whose position is being saved; None for the spot of the clicks

        if self.camera_sound is None:
            self.camera_sound = NSSound.soundNamed_(SOUND_CAMERA_FALLBACK)

        voice = english_voice()

        if voice is not None:
            self.speech.setVoice_(voice)

        self.build_window()
        self.state_path = state_path()
        self.apply_state(load_state(self.state_path))
        self.saved_text = json.dumps(self.collect_state(), sort_keys=True)  # what the file holds now: written over only when this changes
        self.refresh_start()
        self.refresh_keys_start()
        self.add_timer(0.1, self.check_stopped)
        self.add_timer(STATE_SAVE_SECONDS, self.save_state)

    @objc.python_method
    def build_window(self):
        logo_image = NSImage.imageWithSystemSymbolName_accessibilityDescription_("cursorarrow.click.2", APP_TITLE)
        logo_image = logo_image.imageWithSymbolConfiguration_(
            NSImageSymbolConfiguration.configurationWithPointSize_weight_scale_(
                52, NSFontWeightMedium, NSImageSymbolScaleLarge
            )
        )
        logo = NSImageView.imageViewWithImage_(logo_image)

        logo.setContentTintColor_(NSColor.controlAccentColor())
        logo.setImageScaling_(NSImageScaleProportionallyUpOrDown)
        fix_width(logo, 72)
        logo.heightAnchor().constraintEqualToConstant_(72).setActive_(True)

        self.mode_control = NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (96, 26)), False)

        self.mode_control.addItemsWithTitles_(["Timer", "Always"])
        self.mode_control.setTarget_(self)
        self.mode_control.setAction_(b"modeChanged:")
        fix_width(self.mode_control, 96)

        self.time_field = NSTextField.textFieldWithString_(DEFAULT_TEXT[TIMER])
        self.time_field.setAlignment_(NSTextAlignmentCenter)
        self.time_field.setDelegate_(self)
        fix_width(self.time_field, 90)
        self.hint_label = make_label(HINT_TEXT[TIMER], size=12, secondary=True)
        self.click_control = make_segmented(["One-Click", "Double-Click"])
        self.click_check = make_extension("click_sound", self, b"extensionToggled:")
        self.camera_check = make_extension("camera_sound", self, b"cameraToggled:")
        self.ocr_check = make_extension("ocr", self, b"ocrToggled:")
        first_clicks, self.first_clicks_icon, self.first_clicks_field, self.first_clicks_label = make_first_clicks(self)

        self.camera_check.setState_(NSControlStateValueOn)

        form = NSGridView.gridViewWithViews_([
            [make_label("Click every"), make_row([self.mode_control, self.time_field, self.hint_label], 8)],
            [make_label("Click type"), self.click_control],
            [make_label("Extensions"), make_row([self.click_check, self.camera_check, first_clicks], 12)],
            [NSGridCell.emptyContentView(), self.ocr_check],
        ])

        form.setColumnSpacing_(16)
        form.setRowSpacing_(12)

        for index in range(4):
            form.rowAtIndex_(index).setYPlacement_(NSGridCellPlacementCenter)

        self.save_button = NSButton.buttonWithTitle_target_action_(save_title(0, 0), self, b"saveClicked:")
        self.start_button = NSButton.buttonWithTitle_target_action_(START_TEXT, self, b"startClicked:")

        for button in (self.save_button, self.start_button):
            button.setControlSize_(NSControlSizeLarge)
            button.setFont_(NSFont.systemFontOfSize_(13))

        fix_width(self.start_button, 124)
        self.start_button.setKeyEquivalent_("\r")

        buttons = make_row([self.save_button, self.start_button], 12)

        buttons.setDistribution_(NSStackViewDistributionFill)
        fix_width(buttons, CONTENT_WIDTH)

        self.tabs = make_segmented(["Click", "Keyboard"])

        self.tabs.setSelectedSegment_(TAB_CLICK)
        self.tabs.setTarget_(self)
        self.tabs.setAction_(b"tabChanged:")

        self.press_delays_field = make_input(DEFAULT_PRESS_DELAYS, DELAYS_FIELD_WIDTH, self)
        self.then_delays_field = make_input(DEFAULT_THEN_DELAYS, DELAYS_FIELD_WIDTH, self)  # the delays of the other key, which is the right arrow

        self.press_delays_field.setToolTip_("Seconds, picked at random from the list, that the key of a step waits: 1.2, 1.5, 1.7")
        self.then_delays_field.setToolTip_("Seconds, picked at random from the list, that the right arrow waits after the key of a step: 0.5, 0.8, 1")

        self.count_check = make_extension("count", self, b"countToggled:")
        self.keys_camera_check = make_extension("camera_sound", self, b"cameraToggled:")  # the Camera of the Click tab, shown here too

        self.keys_camera_check.setState_(NSControlStateValueOn)

        # Click spots: a chip each, which opens its popover
        self.spot_chips = []
        self.spot_warnings = []

        for index, (name, _key, _next) in enumerate(SHORTCUTS):
            chip = NSButton.buttonWithTitle_target_action_("", self, b"spotChipClicked:")
            warning = make_label("", size=11)

            chip.setTag_(index)
            chip.setAlignment_(NSTextAlignmentLeft)
            chip.setToolTip_(f"{name}: {SHORTCUT_ABOUT[index]}")
            fix_width(chip, SPOT_CHIP_WIDTH)
            warning.setTextColor_(NSColor.systemOrangeColor())
            self.spot_chips.append(chip)
            self.spot_warnings.append(warning)

        self.build_spot_popover()

        # Steps
        self.steps_stack = NSStackView.stackViewWithViews_([])  # the rows of the list, one under the other
        self.steps_stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        self.steps_stack.setAlignment_(NSLayoutAttributeLeading)
        self.steps_stack.setSpacing_(4)
        self.add_button = NSButton.buttonWithTitle_target_action_("+ Add step", self, b"addStepClicked:")

        self.add_button.setToolTip_("Add a step at the end of the list")
        fix_width(self.add_button, STEP_NUMBER_WIDTH + STEP_KEY_WIDTH + 2 * STEP_GAP + 40)

        steps_block = NSStackView.stackViewWithViews_([
            make_row([
                make_caption("", STEP_NUMBER_WIDTH), make_caption("Key", STEP_KEY_WIDTH), make_caption("On start", STEP_ENTRY_WIDTH),
                make_caption("Lasts", STEP_TIME_WIDTH),
            ], STEP_GAP),
            self.steps_stack,
            self.add_button,
        ])

        steps_block.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        steps_block.setAlignment_(NSLayoutAttributeLeading)
        steps_block.setSpacing_(4)

        def named(text, width):
            label = make_label(text)

            fix_width(label, width)

            return label

        self.spot_warning_rows = []
        spot_rows = []

        for (name, _key, _next), chip, warning in zip(SHORTCUTS, self.spot_chips, self.spot_warnings):
            warning_row = make_row([named("", SHORTCUT_NAME_WIDTH), warning], 8)  # under the chip, and there only when a step needs the spot
            block = NSStackView.stackViewWithViews_([make_row([named(name, SHORTCUT_NAME_WIDTH), chip], 8), warning_row])

            warning_row.setHidden_(True)
            block.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
            block.setAlignment_(NSLayoutAttributeLeading)
            block.setSpacing_(2)
            self.spot_warning_rows.append(warning_row)
            spot_rows.append(block)

        keys_form = NSStackView.stackViewWithViews_([
            make_label("Steps", bold=True), steps_block,
            make_label("Click spots", bold=True), *spot_rows,
            make_label("Delays", bold=True),
            make_row([named("Press:", 74), self.press_delays_field], 8),
            make_row([named("Navigate:", 74), self.then_delays_field], 8),
            make_row([self.count_check, self.keys_camera_check], 12),
        ])

        keys_form.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        keys_form.setAlignment_(NSLayoutAttributeLeading)
        keys_form.setSpacing_(8)
        keys_form.setCustomSpacing_afterView_(16, steps_block)
        keys_form.setCustomSpacing_afterView_(16, spot_rows[-1])
        keys_form.setCustomSpacing_afterView_(16, keys_form.views()[-2])
        fix_width(keys_form, CONTENT_WIDTH)

        self.set_rows(DEFAULT_ROWS, False)
        self.refresh_spots()

        self.keys_button = NSButton.buttonWithTitle_target_action_(START_KEYS_TEXT, self, b"startKeysClicked:")

        self.refresh_button = NSButton.buttonWithTitle_target_action_(REFRESH_TEXT, self, b"refreshClicked:")

        for button in (self.keys_button, self.refresh_button):
            button.setControlSize_(NSControlSizeLarge)
            button.setFont_(NSFont.systemFontOfSize_(13))

        self.refresh_button.setToolTip_(
            "Start over: back to the first step, the count from one, and the time of the step from 0 s. What is typed stays"
        )
        fix_width(self.refresh_button, REFRESH_WIDTH)
        fix_width(self.keys_button, CONTENT_WIDTH - 12 - REFRESH_WIDTH)

        keys_buttons = make_row([self.keys_button, self.refresh_button], 12)

        keys_buttons.setDistribution_(NSStackViewDistributionFill)
        fix_width(keys_buttons, CONTENT_WIDTH)

        header = NSStackView.stackViewWithViews_([logo, make_label(APP_TITLE, size=24, bold=True), self.tabs])
        controls = NSStackView.stackViewWithViews_([form, buttons])
        keys_controls = NSStackView.stackViewWithViews_([keys_form, keys_buttons])

        for section in (header, controls, keys_controls):
            section.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
            section.setAlignment_(NSLayoutAttributeCenterX)
            section.setSpacing_(10)
            section.setTranslatesAutoresizingMaskIntoConstraints_(False)

        controls.setCustomSpacing_afterView_(22, form)
        keys_controls.setCustomSpacing_afterView_(22, keys_form)
        keys_controls.setHidden_(True)  # the Keyboard tab

        self.click_controls = controls
        self.keys_controls = keys_controls
        self.header_view = header

        # Like flex "space-between": the header sticks to the top, the controls to the bottom, the gap flexes.
        taller = max(controls.fittingSize().height, keys_controls.fittingSize().height)
        height = TOP_INSET + header.fittingSize().height + SECTION_GAP + taller + BOTTOM_INSET
        root = NSView.alloc().initWithFrame_(((0, 0), (WIDTH, height)))

        root.addSubview_(header)
        root.addSubview_(controls)
        root.addSubview_(keys_controls)

        for constraint in (
            header.centerXAnchor().constraintEqualToAnchor_(root.centerXAnchor()),
            header.topAnchor().constraintEqualToAnchor_constant_(root.topAnchor(), TOP_INSET),
            controls.centerXAnchor().constraintEqualToAnchor_(root.centerXAnchor()),
            controls.bottomAnchor().constraintEqualToAnchor_constant_(root.bottomAnchor(), -BOTTOM_INSET),
            controls.topAnchor().constraintGreaterThanOrEqualToAnchor_constant_(header.bottomAnchor(), MIN_GAP),
            keys_controls.centerXAnchor().constraintEqualToAnchor_(root.centerXAnchor()),
            keys_controls.bottomAnchor().constraintEqualToAnchor_constant_(root.bottomAnchor(), -BOTTOM_INSET),
            keys_controls.topAnchor().constraintGreaterThanOrEqualToAnchor_constant_(header.bottomAnchor(), MIN_GAP),
        ):
            constraint.setActive_(True)

        style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable
        self.window = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (WIDTH, height)), style, NSBackingStoreBuffered, False
        )

        self.window.setTitle_(APP_TITLE)
        self.window.setReleasedWhenClosed_(False)
        self.window.setContentView_(root)
        self.window.setContentSize_((WIDTH, height))
        self.window.center()

    @objc.python_method
    def keep_awake(self, reason):
        """Keeps macOS from slowing the timers down while this app is in the background or has no window."""
        if self.activity is None:
            self.activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(NSActivityUserInitiated, reason)

    @objc.python_method
    def let_sleep(self):
        if self.activity is not None:
            NSProcessInfo.processInfo().endActivity_(self.activity)
            self.activity = None

    @objc.python_method
    def open_window(self):
        self.let_sleep()
        self.window.makeKeyAndOrderFront_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

    @objc.python_method
    def wait_for_permission(self):
        """No window until macOS allows Accessibility: show its own dialog, then open the window once allowed."""
        self.keep_awake("Waiting for the permission")
        AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})
        self.permission_deadline = time.time() + PERMISSION_WAIT_SECONDS
        self.permission_timer = self.add_timer(0.5, self.poll_permission)

    @objc.python_method
    def poll_permission(self):
        if AXIsProcessTrusted():
            self.permission_timer.invalidate()
            self.permission_timer = None
            self.open_window()
        elif time.time() > self.permission_deadline:
            NSApplication.sharedApplication().terminate_(None)

    @objc.python_method
    def add_timer(self, interval, callback):
        timer = NSTimer.timerWithTimeInterval_repeats_block_(interval, True, lambda timer: callback())

        NSRunLoop.mainRunLoop().addTimer_forMode_(timer, NSRunLoopCommonModes)

        return timer

    @objc.python_method
    def start_blocker(self):
        """Why Start is not available right now, or None."""
        if self.position is None:
            return "Save position first"

        try:
            parse_interval(self.time_field.stringValue(), self.mode_control.indexOfSelectedItem())
            parse_first_clicks(self.first_clicks_field.stringValue())
        except ValueError as error:
            return str(error)

        return None

    @objc.python_method
    def refresh_start(self):
        if self.cancel is not None:
            return  # Start is the Cancel button right now

        blocker = self.start_blocker()

        self.start_button.setEnabled_(blocker is None)
        self.start_button.setToolTip_(blocker)

    def modeChanged_(self, sender):
        mode = sender.indexOfSelectedItem()

        self.time_field.setStringValue_(DEFAULT_TEXT[mode])
        self.hint_label.setStringValue_(HINT_TEXT[mode])
        self.refresh_start()

    def controlTextDidChange_(self, notification):
        field = notification.object()

        if field.isEqual_(self.spot_x) or field.isEqual_(self.spot_y):
            self.spot_typed()

            return

        self.refresh_start()
        self.refresh_keys_start()

    def countToggled_(self, sender):
        self.count_on = self.count_check.state() == NSControlStateValueOn

        if not self.count_on:
            self.speech.stopSpeaking()

    def sayCount_(self, words):
        """Says the count now, however far the last one got: the number heard is the number of presses so far."""
        self.speech.stopSpeaking()
        self.speech.startSpeakingString_(words)

    def tabChanged_(self, sender):
        keyboard = sender.selectedSegment() == TAB_KEYBOARD

        self.click_controls.setHidden_(keyboard)
        self.keys_controls.setHidden_(not keyboard)
        self.refresh_key_equivalents()

    @objc.python_method
    def refresh_key_equivalents(self):
        """Return presses the Start button of the tab in view."""
        keyboard = self.tabs.selectedSegment() == TAB_KEYBOARD

        self.start_button.setKeyEquivalent_("" if keyboard else "\r")
        self.keys_button.setKeyEquivalent_("\r" if keyboard else "")

    @objc.python_method
    def keys_blocker(self):
        """Why Start keys is not available right now, or None."""
        for name, parse, field in (
            ("Press delay", parse_delays, self.press_delays_field),
            ("Navigate delay", parse_delays, self.then_delays_field),
            *[
                (f"Step {number} {part}", parse, view_of(step_row))
                for number, step_row in enumerate(self.step_rows, 1)
                for part, parse, view_of in (("key", parse_key, lambda row: row.key), ("time", parse_clock, lambda row: row.time))
            ],
        ):
            try:
                parse(field.stringValue())
            except ValueError as error:
                return f"{name}: {error}"

        return None

    @objc.python_method
    def refresh_keys_start(self):
        if self.cancel is not None:
            return  # Start keys is the Cancel button right now

        blocker = self.keys_blocker()

        self.keys_button.setEnabled_(blocker is None)
        self.keys_button.setToolTip_(blocker)

    def extensionToggled_(self, sender):
        self.click_sound_on = self.click_check.state() == NSControlStateValueOn

    def cameraToggled_(self, sender):
        """Both tabs show the Camera extension, and it is one setting: the two checkboxes always agree."""
        for check in (self.camera_check, self.keys_camera_check):
            check.setState_(sender.state())

        self.sync_camera_watch()

    @objc.python_method
    def collect_state(self):
        """Everything worth keeping for the next run of the app, as the screen has it now."""
        on = NSControlStateValueOn
        listed = lambda position: list(position) if position is not None else None

        return {
            "tab": int(self.tabs.selectedSegment()),
            "camera": self.camera_check.state() == on,
            "click": {
                "mode": int(self.mode_control.indexOfSelectedItem()),
                "time": str(self.time_field.stringValue()),
                "type": int(self.click_control.selectedSegment()),
                "first_clicks": str(self.first_clicks_field.stringValue()),
                "position": listed(self.position),
                "sound": self.click_check.state() == on,
            },
            "keys": {
                "steps": state_from_rows([step_row.values() for step_row in self.step_rows]),
                "step": self.current_step,
                "press_delays": str(self.press_delays_field.stringValue()),
                "then_delays": str(self.then_delays_field.stringValue()),
                "positions": [listed(position) for position in self.shortcut_positions],
                "count": self.count_check.state() == on,
            },
            "count": self.spoken.snapshot(),
        }

    @objc.python_method
    def apply_state(self, saved):
        """Puts back what was kept. Whatever is missing, or does not make sense, stays as on a first run."""
        saved = saved if isinstance(saved, dict) else {}
        click = saved.get("click") if isinstance(saved.get("click"), dict) else {}
        keyboard = saved.get("keys") if isinstance(saved.get("keys"), dict) else {}
        state = lambda on: NSControlStateValueOn if on else NSControlStateValueOff

        def valid(text, default, parse, *more):
            """The text when the field would accept it, else what the field says on a first run."""
            text = as_text(text, default)

            try:
                parse(text, *more)
            except ValueError:
                return default

            return text

        mode = as_int(click.get("mode"), TIMER, ALWAYS, TIMER)

        self.mode_control.selectItemAtIndex_(mode)
        self.hint_label.setStringValue_(HINT_TEXT[mode])
        self.time_field.setStringValue_(valid(click.get("time"), DEFAULT_TEXT[mode], parse_interval, mode))
        self.click_control.setSelectedSegment_(as_int(click.get("type"), 0, 1, 0))
        self.first_clicks_field.setStringValue_(valid(click.get("first_clicks"), DEFAULT_FIRST_CLICKS, parse_first_clicks))
        self.click_sound_on = as_bool(click.get("sound"), False)
        self.click_check.setState_(state(self.click_sound_on))

        position = as_position(click.get("position"))

        if position is not None:
            self.position = position

            self.save_button.setTitle_(save_title(*position))

        camera = state(as_bool(saved.get("camera"), True))

        self.camera_check.setState_(camera)
        self.keys_camera_check.setState_(camera)

        self.press_delays_field.setStringValue_(valid(keyboard.get("press_delays"), DEFAULT_PRESS_DELAYS, parse_delays))
        self.then_delays_field.setStringValue_(valid(keyboard.get("then_delays"), DEFAULT_THEN_DELAYS, parse_delays))

        positions = keyboard.get("positions") if isinstance(keyboard.get("positions"), list) else []

        for index in range(len(SHORTCUTS)):
            position = as_position(positions[index]) if index < len(positions) else None

            if position is not None:
                self.shortcut_positions[index] = position


        rows = rows_from_state(keyboard)  # also reads a file of the first version, with its four numbers and times

        self.set_rows(rows)

        self.current_step = step_from_state(keyboard, len(rows))

        self.refresh_steps(False)

        self.count_on = as_bool(keyboard.get("count"), False)
        self.count_check.setState_(state(self.count_on))
        self.spoken.restore(saved.get("count"))
        self.tabs.setSelectedSegment_(as_int(saved.get("tab"), TAB_CLICK, TAB_KEYBOARD, TAB_CLICK))
        self.tabChanged_(self.tabs)

    @objc.python_method
    def save_state(self):
        """Writes what is kept for the next run, when it is not what the file holds. Called often, so it costs nothing."""
        state = self.collect_state()
        text = json.dumps(state, sort_keys=True)

        if text == self.saved_text:
            return

        try:
            write_state(self.state_path, state)
        except OSError:
            traceback.print_exc()  # the next call tries again

            return

        self.saved_text = text

    def applicationWillTerminate_(self, notification):
        self.save_state()

    @objc.python_method
    def sync_camera_watch(self):
        """Watches the camera only while clicking, and only when Sound-Camera is ticked."""
        watching = self.cancel is not None and self.camera_check.state() == NSControlStateValueOn

        if watching and self.camera_timer is None:
            self.camera_was_on = camera_in_use()
            self.watch_activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(NSActivityUserInitiated, "Watching the camera")
            self.camera_timer = self.add_timer(CAMERA_CHECK_SECONDS, self.poll_camera)
        elif not watching and self.camera_timer is not None:
            self.camera_timer.invalidate()
            self.camera_timer = None
            NSProcessInfo.processInfo().endActivity_(self.watch_activity)
            self.watch_activity = None

    def playClick_(self, _):
        play(self.click_sound)

    @objc.python_method
    def poll_camera(self):
        on = camera_in_use()

        if on and not self.camera_was_on:
            play(self.camera_sound)

        self.camera_was_on = on

    def ocrToggled_(self, sender):
        if self.ocr_check.state() == NSControlStateValueOn:
            self.start_ocr_pick()
        else:
            self.stop_ocr_watch()

    @objc.python_method
    def start_ocr_pick(self):
        """Ticking OCR asks for a region: the window steps aside and the person draws it with the mouse."""
        if not has_screen_access():
            request_screen_access()  # macOS explains the permission and offers the settings
            self.ocr_check.setState_(NSControlStateValueOff)

            return

        self.window.miniaturize_(None)  # out of the way, so the screen is in view
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

        self.ocr_picker = RegionPicker.alloc().init()
        self.ocr_picker.start(self.finish_ocr_pick)

    @objc.python_method
    def finish_ocr_pick(self, result):
        """The region was confirmed (result is the region and the mode) or cancelled with Esc (None)."""
        self.ocr_picker = None
        self.window.deminiaturize_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

        if result is None:
            self.ocr_check.setState_(NSControlStateValueOff)

            return

        self.start_ocr_watch(*result)

    @objc.python_method
    def start_ocr_watch(self, region, mode, compare):
        self.ocr_cancel = threading.Event()
        self.ocr_region = region
        self.ocr_mode = mode
        self.ocr_compare = compare
        self.ocr_activity = NSProcessInfo.processInfo().beginActivityWithOptions_reason_(NSActivityUserInitiated, "Watching the text of a region")
        self.refresh_ocr_check()
        threading.Thread(target=self.ocr_loop, args=(region, mode, compare, self.ocr_cancel), daemon=True).start()

    @objc.python_method
    def stop_ocr_watch(self):
        if self.ocr_cancel is not None:
            self.ocr_cancel.set()
            NSProcessInfo.processInfo().endActivity_(self.ocr_activity)

        self.ocr_cancel = None
        self.ocr_region = None
        self.ocr_mode = None
        self.ocr_compare = None
        self.ocr_activity = None
        self.refresh_ocr_check()

    @objc.python_method
    def refresh_ocr_check(self):
        """The tooltip is the only place that says what is watched; a region cannot be drawn while the clicks run."""
        watching = self.ocr_cancel is not None
        blocked = self.cancel is not None and not watching

        self.ocr_check.setEnabled_(not blocked)

        if blocked:
            self.ocr_check.setToolTip_(OCR_BLOCKED_TEXT)
        elif watching:
            self.ocr_check.setToolTip_(f"Watching {format_rect(self.ocr_region)} · {MODE_TITLES[self.ocr_mode]} · {COMPARE_TITLES[self.ocr_compare]}")
        else:
            self.ocr_check.setToolTip_(None)

    @objc.python_method
    def ocr_loop(self, region, mode, compare, cancel):
        watcher = Watcher(mode, compare)
        delay = OCR_FIRST_SCAN_DELAY

        while not cancel.wait(delay):
            delay = OCR_INTERVAL

            try:
                if self.scan_region(watcher, region):
                    self.performSelectorOnMainThread_withObject_waitUntilDone_("playOcr:", None, False)
            except Exception:
                traceback.print_exc()  # the next scan tries again

    @objc.python_method
    def scan_region(self, watcher, region):
        with objc.autorelease_pool():
            image = capture_region(region)

            if image is None:
                return False

            read = thumbnail if watcher.compare == COMPARE_SCREEN else recognize_text

            return watcher.scan(fingerprint(image_bytes(image)), lambda: read(image))

    def playOcr_(self, _):
        play(self.ocr_sound)

    def saveClicked_(self, sender):
        self.begin_capture(None)

    @objc.python_method
    def begin_capture(self, shortcut):
        """Waits for the next click on the screen and saves where it was: the spot of the clicks (None), or of a shortcut."""
        self.capture_target = shortcut
        self.capturing = True
        self.seen_up = False
        self.capture_escape_was_down = escape_pressed()
        self.keep_awake("Saving the click position")
        self.window.miniaturize_(None)  # out of the way, so the spot to click is in view

        if self.capture_timer is None:
            self.capture_timer = self.add_timer(0.01, self.poll_capture)

    def startClicked_(self, sender):
        self.window.makeFirstResponder_(None)  # commit the time field if it is still being edited

        if self.cancel is not None:
            self.finish()
        else:
            self.begin()

    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return True

    @objc.python_method
    def poll_capture(self):
        escape_down = escape_pressed()

        if escape_down and not self.capture_escape_was_down:
            self.end_capture()

            return

        self.capture_escape_was_down = escape_down

        if not left_button_down():
            self.seen_up = True
        elif self.seen_up:
            x, y = cursor_position()

            if self.capture_target is None:
                self.position = (x, y)
                self.save_button.setTitle_(save_title(x, y))
                self.refresh_start()
            else:
                self.shortcut_positions[self.capture_target] = (x, y)

                self.refresh_spots()

            self.end_capture()

    @objc.python_method
    def end_capture(self):
        self.capturing = False
        self.capture_timer.invalidate()
        self.capture_timer = None
        self.let_sleep()
        self.window.deminiaturize_(None)
        NSApplication.sharedApplication().activateIgnoringOtherApps_(True)

    @objc.python_method
    def begin(self):
        if self.capturing or self.ocr_picker is not None or self.start_blocker() is not None:
            return

        if not AXIsProcessTrusted():
            # Only when the permission was turned off while the app is open: macOS explains and offers the settings.
            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})

            return

        mode = self.mode_control.indexOfSelectedItem()

        self.always = mode == ALWAYS
        self.interval = parse_interval(self.time_field.stringValue(), mode)
        self.clicks = self.click_control.selectedSegment() + 1
        self.first_clicks = parse_first_clicks(self.first_clicks_field.stringValue())
        self.set_inputs_enabled(False)

        self.begin_run()

    @objc.python_method
    def begin_run(self):
        self.cancel = threading.Event()
        self.keep_awake("Auto clicking")
        self.sync_camera_watch()
        self.refresh_ocr_check()
        self.start_button.setTitle_(CANCEL_TEXT)
        self.start_button.setBezelColor_(NSColor.systemRedColor())
        self.start_button.setEnabled_(True)
        self.start_button.setToolTip_(None)
        threading.Thread(target=self.run, args=(self.interval, self.position, self.clicks, self.first_clicks, self.cancel), daemon=True).start()
        threading.Thread(target=self.watch_escape, args=(self.cancel,), daemon=True).start()

    @objc.python_method
    def click(self, position, clicks, gap):
        force_click(*position, clicks, gap)

        if self.click_sound_on:
            self.performSelectorOnMainThread_withObject_waitUntilDone_("playClick:", None, False)

    @objc.python_method
    def run(self, interval, position, clicks, first_clicks, cancel):
        gap = min(0.02, interval / 4)

        # The first clicks come as Start is pressed, FIRST_CLICKS_GAP apart; the timer counts on from the last one.
        for number in range(first_clicks):
            if cancel.wait(FIRST_CLICKS_GAP) if number else cancel.is_set():
                return

            self.click(position, clicks, gap)

        self.deadline = time.time() + interval

        while wait_until(self.deadline, cancel):
            self.click(position, clicks, gap)
            self.deadline = next_deadline(self.deadline, interval, time.time())

    @objc.python_method
    def build_spot_popover(self):
        """The panel under the chip of a spot: where it is (X and Y, which can be typed), Pick on screen, Clear, and who uses it. It is made once
        and filled each time it opens; it closes by itself when the person clicks outside it."""
        self.spot_index = 0
        self.spot_title = make_label("", bold=True)
        self.spot_about = NSTextField.wrappingLabelWithString_("")
        self.spot_users = NSTextField.wrappingLabelWithString_("")
        self.spot_x = make_input("", COORDINATE_WIDTH, self)
        self.spot_y = make_input("", COORDINATE_WIDTH, self)

        for label in (self.spot_about, self.spot_users):
            label.setPreferredMaxLayoutWidth_(POPOVER_WIDTH - 24)

        self.spot_about.setFont_(NSFont.systemFontOfSize_(12))
        self.spot_users.setFont_(NSFont.systemFontOfSize_(11))
        self.spot_users.setTextColor_(NSColor.secondaryLabelColor())

        pick = NSButton.buttonWithTitle_target_action_("Pick on screen", self, b"spotPickClicked:")
        clear = NSButton.buttonWithTitle_target_action_("Clear", self, b"spotClearClicked:")
        content = NSStackView.stackViewWithViews_([
            self.spot_title, self.spot_about,
            make_row([make_label("X"), self.spot_x, make_label("Y"), self.spot_y], 8),
            make_row([pick, clear], 8),
            self.spot_users,
        ])

        content.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        content.setAlignment_(NSLayoutAttributeLeading)
        content.setSpacing_(8)
        content.setEdgeInsets_((12, 12, 12, 12))
        fix_width(content, POPOVER_WIDTH)

        controller = NSViewController.alloc().init()

        controller.setView_(content)

        self.spot_popover = NSPopover.alloc().init()

        self.spot_popover.setContentViewController_(controller)
        self.spot_popover.setBehavior_(NSPopoverBehaviorTransient)

    @objc.python_method
    def refresh_spots(self):
        """The chip of each spot says its role and where it is; the warning beside it says when a step needs it and it is not set."""
        rows = [step_row.values() for step_row in self.step_rows]
        missing = dict(missing_spots(rows, self.shortcut_positions))

        for index, (chip, warning) in enumerate(zip(self.spot_chips, self.spot_warnings)):
            chip.setTitle_(f"{spot_text(index, self.shortcut_positions[index])}   \u25be")
            warning.setStringValue_(warning_text(missing[index]) if index in missing else "")
            self.spot_warning_rows[index].setHidden_(index not in missing)

        if hasattr(self, "header_view"):  # the window is built: a warning that comes or goes changes the height of the list
            self.fit_window()

    def spotChipClicked_(self, sender):
        self.window.makeFirstResponder_(None)
        self.open_spot(int(sender.tag()), sender)

    @objc.python_method
    def open_spot(self, index, anchor):
        if self.cancel is not None:
            return

        rows = [step_row.values() for step_row in self.step_rows]
        position = self.shortcut_positions[index]

        self.spot_index = index

        self.spot_title.setStringValue_(SHORTCUTS[index][0])
        self.spot_about.setStringValue_(SHORTCUT_ABOUT[index])
        self.spot_users.setStringValue_(f"Used by: {spot_users(rows, index)}")
        self.spot_x.setStringValue_("" if position is None else str(position[0]))
        self.spot_y.setStringValue_("" if position is None else str(position[1]))
        self.spot_popover.showRelativeToRect_ofView_preferredEdge_(anchor.bounds(), anchor, NSMaxYEdge)

    @objc.python_method
    def spot_typed(self):
        """Both fields hold whole numbers: that is the spot, at once. Anything else leaves the spot as it was."""
        try:
            position = (int(str(self.spot_x.stringValue())), int(str(self.spot_y.stringValue())))
        except ValueError:
            return

        self.shortcut_positions[self.spot_index] = position

        self.refresh_spots()

    def spotPickClicked_(self, sender):
        self.spot_popover.close()
        self.begin_capture(self.spot_index)

    def spotClearClicked_(self, sender):
        self.shortcut_positions[self.spot_index] = None

        self.spot_x.setStringValue_("")
        self.spot_y.setStringValue_("")
        self.refresh_spots()

    @objc.python_method
    def set_rows(self, rows, resize=True):
        """Replace the list with `rows`, each (key, entry, time). `resize`: the window is made to fit it (not while the window is still being built)."""
        for step_row in self.step_rows:
            self.steps_stack.removeArrangedSubview_(step_row.view)
            step_row.view.removeFromSuperview()

        self.step_rows = []

        keep = self.current_step  # rows are put in one at a time: the step the keys start at must not be cut down to the short list meanwhile

        for key, entry, clock in rows:
            self.add_step((key, entry, clock), bulk=True)

        self.current_step = keep

        self.refresh_steps(resize)

        if hasattr(self, "spot_chips"):
            self.refresh_spots()

    @objc.python_method
    def add_step(self, values=None, bulk=False):
        """Add a step at the end of the list (the next number as its key, when no row is given). `bulk`: more are coming, say nothing yet."""
        if len(self.step_rows) >= MAX_STEPS:
            return

        if values is None:
            values = (str(len(self.step_rows) + 1) if len(self.step_rows) < 9 else "a", None, DEFAULT_TIMER)

        step_row = StepRow(self, *values)

        self.step_rows.append(step_row)
        self.steps_stack.addArrangedSubview_(step_row.view)

        if not bulk:
            self.refresh_steps()
            self.refresh_keys_start()
            self.refresh_spots()

    @objc.python_method
    def remove_step(self, index):
        if len(self.step_rows) <= 1 or not 0 <= index < len(self.step_rows):
            return

        step_row = self.step_rows.pop(index)

        self.steps_stack.removeArrangedSubview_(step_row.view)
        step_row.view.removeFromSuperview()
        self.refresh_steps()
        self.refresh_keys_start()
        self.refresh_spots()

    @objc.python_method
    def choose_step(self, index):
        """A click on a number: the keys start from that step (not while they run)."""
        if self.cancel is not None or not 0 <= index < len(self.step_rows):
            return

        self.current_step = index

        self.refresh_steps(False)

    def addStepClicked_(self, sender):
        self.window.makeFirstResponder_(None)
        self.add_step()

    def removeStepClicked_(self, sender):
        self.window.makeFirstResponder_(None)
        self.remove_step(int(sender.tag()))

    def chooseStepClicked_(self, sender):
        self.choose_step(int(sender.tag()))

    def stepEntryChanged_(self, sender):
        self.refresh_spots()  # the warning is about the entry of a row
        self.save_state()  # what the row fires is a setting too

    @objc.python_method
    def refresh_steps(self, resize=True, enabled=None):
        """Number the rows, mark the one the keys are in, allow only what the length of the list allows, and make the window fit the list.

        `enabled` is given by whoever turns the inputs on or off (the run is not marked as begun or ended yet then).
        """
        self.current_step = self.current_step if 0 <= self.current_step < len(self.step_rows) else 0
        running = (self.cancel is not None) if enabled is None else not enabled

        for index, step_row in enumerate(self.step_rows):
            step_row.set_number(index, index == self.current_step)
            step_row.set_enabled(not running, len(self.step_rows) > 1)

        self.add_button.setEnabled_(not running and len(self.step_rows) < MAX_STEPS)

        if resize:
            self.fit_window()

    @objc.python_method
    def fit_window(self):
        """Make the window the height of the taller tab, as at the start; the top stays where it is and the bottom moves."""
        taller = max(self.click_controls.fittingSize().height, self.keys_controls.fittingSize().height)
        height = TOP_INSET + self.header_view.fittingSize().height + SECTION_GAP + taller + BOTTOM_INSET
        content = self.window.contentRectForFrameRect_(self.window.frame())

        if abs(content.size.height - height) < 1:
            return

        moved = ((content.origin.x, content.origin.y + content.size.height - height), (content.size.width, height))

        self.window.setFrame_display_(self.window.frameRectForContentRect_(moved), True)

    @objc.python_method
    def current_steps(self):
        """The list as Steps, for the engine. Only after keys_blocker said there is nothing wrong with it."""
        return [Step(parse_key(key), entry, parse_clock(clock)) for key, entry, clock in (step_row.values() for step_row in self.step_rows)]

    def refreshClicked_(self, sender):
        """Start over without typing anything again: back to the first step, the count from one, the time of the step from 0 s."""
        self.current_step = 0

        self.refresh_steps(False)

        if self.cancel is None:  # the keys are stopped: nothing runs, and a run starts from zero anyway
            self.spoken.restart()
            self.refresh_keys_start()
            self.save_state()
        else:  # they run: the run thread starts over where it is, and the list shows it at once
            self.refresh_requested.set()

    def startKeysClicked_(self, sender):
        self.window.makeFirstResponder_(None)  # commit the field that is still being edited

        if self.cancel is not None:
            self.finish()
        else:
            self.begin_keys()

    @objc.python_method
    def begin_keys(self):
        if self.capturing or self.ocr_picker is not None or self.keys_blocker() is not None:
            return

        if not AXIsProcessTrusted():
            AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True})

            return

        steps = self.current_steps()
        cycle = KeyCycle(
            steps, parse_delays(self.press_delays_field.stringValue()), parse_key(DEFAULT_THEN),  # the other key is the right arrow
           
            parse_delays(self.then_delays_field.stringValue()), self.current_step,
        )

        self.set_inputs_enabled(False)

        self.refresh_requested.clear()
        self.cancel = threading.Event()
        self.window_hidden = True
        self.keep_awake("Pressing keys")
        self.sync_camera_watch()
        self.refresh_ocr_check()
        self.keys_button.setTitle_(CANCEL_TEXT)
        self.keys_button.setBezelColor_(NSColor.systemRedColor())
        self.keys_button.setEnabled_(True)
        self.keys_button.setToolTip_(None)
        NSApplication.sharedApplication().hide_(None)  # the keys go to the app that comes to the front, not to this one
        phases = Phases(steps)

        keys = KeysEngine(MacSystem(self), cycle, list(self.shortcut_positions), phases, self.spoken, self.refresh_requested, lambda: self.count_on)

        threading.Thread(target=keys.run, args=(self.cancel,), daemon=True).start()
        threading.Thread(target=self.watch_escape, args=(self.cancel,), daemon=True).start()

    def showStep_(self, index):
        self.current_step = int(index)  # the window is hidden now, and shows the step again when the run ends

        self.refresh_steps(False)

    @objc.python_method
    def watch_escape(self, cancel):
        """Stops the clicking on a fresh Esc press. Runs in its own thread so it works from any app."""
        was_down = escape_pressed()

        while not cancel.wait(0.01):
            down = escape_pressed()

            if down and not was_down:
                cancel.set()

            was_down = down

    @objc.python_method
    def check_stopped(self):
        if self.cancel is not None and self.cancel.is_set():  # the Esc watcher thread stopped it
            self.finish()

    @objc.python_method
    def finish(self):
        if self.cancel is not None:
            self.cancel.set()
            self.cancel = None

        self.speech.stopSpeaking()
        self.save_state()
        self.sync_camera_watch()
        self.refresh_ocr_check()
        self.let_sleep()
        self.start_button.setTitle_(START_TEXT)
        self.start_button.setBezelColor_(None)
        self.keys_button.setTitle_(START_KEYS_TEXT)
        self.keys_button.setBezelColor_(None)
        self.refresh_key_equivalents()
        self.set_inputs_enabled(True)
        self.refresh_start()
        self.refresh_keys_start()

        if self.window_hidden:
            self.window_hidden = False
            self.open_window()

    @objc.python_method
    def set_inputs_enabled(self, enabled):
        for control in (
            self.mode_control, self.time_field, self.click_control, self.first_clicks_field, self.save_button,
            *self.spot_chips, self.press_delays_field, self.then_delays_field, self.tabs,
        ):
            control.setEnabled_(enabled)

        self.refresh_steps(False, enabled)

        for part in (self.first_clicks_icon, self.first_clicks_label):  # only the field can be disabled; dim the rest with it
            part.setAlphaValue_(1.0 if enabled else 0.4)


def build_menu(app):
    """A minimal menu bar: Quit, and the Edit shortcuts so the time field supports copy and paste."""
    menubar = NSMenu.alloc().init()
    app_item = NSMenuItem.alloc().init()
    edit_item = NSMenuItem.alloc().init()
    app_menu = NSMenu.alloc().init()
    edit_menu = NSMenu.alloc().initWithTitle_("Edit")

    app_menu.addItemWithTitle_action_keyEquivalent_(f"Quit {APP_TITLE}", "terminate:", "q")

    for title, action, key in (
        ("Undo", "undo:", "z"), ("Cut", "cut:", "x"), ("Copy", "copy:", "c"), ("Paste", "paste:", "v"),
        ("Select All", "selectAll:", "a"),
    ):
        edit_menu.addItemWithTitle_action_keyEquivalent_(title, action, key)

    app_item.setSubmenu_(app_menu)
    edit_item.setSubmenu_(edit_menu)
    menubar.addItem_(app_item)
    menubar.addItem_(edit_item)
    app.setMainMenu_(menubar)


def create_app():
    app = NSApplication.sharedApplication()
    controller = AutoGPLX.alloc().init()

    app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    app.setDelegate_(controller)
    build_menu(app)
    controller.setup()
    app.activateIgnoringOtherApps_(True)

    if AXIsProcessTrusted():
        controller.open_window()
    else:
        controller.wait_for_permission()

    return app, controller


if __name__ == "__main__":
    app, controller = create_app()

    app.run()
