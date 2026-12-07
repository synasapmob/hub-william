"""Click a saved screen position on a timer, or non-stop, until cancelled or Esc is pressed (macOS only).

Run: .venv/bin/python autogplx.py
Needs Accessibility permission for the app that runs Python (Terminal, iTerm...) or for Auto GPLX.app.
"""
import ctypes
import math
import threading
import time

import objc
from AppKit import (
    NSApplication,
    NSApplicationActivationPolicyRegular,
    NSBackingStoreBuffered,
    NSButton,
    NSColor,
    NSControlSizeLarge,
    NSControlStateValueOn,
    NSFont,
    NSFontAttributeName,
    NSFontWeightMedium,
    NSForegroundColorAttributeName,
    NSGridCellPlacementCenter,
    NSGridView,
    NSImage,
    NSImageScaleProportionallyUpOrDown,
    NSImageSymbolConfiguration,
    NSImageSymbolScaleLarge,
    NSImageView,
    NSLayoutAttributeCenterX,
    NSMenu,
    NSMenuItem,
    NSPopUpButton,
    NSSegmentedControl,
    NSSegmentSwitchTrackingSelectOne,
    NSSound,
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
    CGEventCreateMouseEvent,
    CGEventGetLocation,
    CGEventPost,
    CGEventSetIntegerValueField,
    CGEventSourceButtonState,
    CGEventSourceKeyState,
    CGWarpMouseCursorPosition,
    kCGEventLeftMouseDown,
    kCGEventLeftMouseUp,
    kCGEventMouseMoved,
    kCGEventSourceStateCombinedSessionState,
    kCGHIDEventTap,
    kCGMouseButtonLeft,
    kCGMouseEventClickState,
)

TIMER, ALWAYS = 0, 1  # items of the mode popup
TAB_CLICK, TAB_KEYBOARD = 0, 1  # tabs under the title
DEFAULT_TEXT = {TIMER: "00:00:10", ALWAYS: "100"}
HINT_TEXT = {TIMER: "hh:mm:ss", ALWAYS: "ms"}
EXTENSIONS = {  # key: (icon, word, what it means for VoiceOver)
    "click_sound": ("speaker.wave.2", "Click", "Sound on click"),
    "camera_sound": ("speaker.wave.2", "Camera", "Sound when the camera turns on"),
}
APP_TITLE = "Auto GPLX"
START_TEXT = "Start click"
CANCEL_TEXT = "Cancel (ESC)"
ESCAPE_KEY = 53  # kVK_Escape
PERMISSION_WAIT_SECONDS = 120  # how long to wait for the Accessibility permission before quitting
MIN_TIMER = 1.0  # shorter would yank the mouse away before the Cancel button can be pressed
MIN_ALWAYS = 0.02
FIRST_CLICKS_ICON = "hand.tap"
FIRST_CLICKS_GAP = 0.5  # seconds between the clicks made as Start is pressed; the system sets it, nobody edits it
MAX_FIRST_CLICKS = 99
DEFAULT_FIRST_CLICKS = "1"
SOUND_CLICK = "Tink"
SOUND_CAMERA = "/System/Library/Components/CoreAudio.component/Contents/SharedSupport/SystemSounds/system/Screen Capture.aif"
SOUND_CAMERA_FALLBACK = "Glass"
CAMERA_CHECK_SECONDS = 0.5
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


def force_click(x, y, count=1, gap=0.02):
    """Warp the cursor to (x, y) and click there `count` times, wherever the user's hand is."""
    point = (x, y)

    CGWarpMouseCursorPosition(point)
    CGEventPost(kCGHIDEventTap, CGEventCreateMouseEvent(None, kCGEventMouseMoved, point, kCGMouseButtonLeft))
    time.sleep(gap)

    for number in range(1, count + 1):
        for kind in (kCGEventLeftMouseDown, kCGEventLeftMouseUp):
            event = CGEventCreateMouseEvent(None, kind, point, kCGMouseButtonLeft)

            CGEventSetIntegerValueField(event, kCGMouseEventClickState, number)
            CGEventPost(kCGHIDEventTap, event)
            time.sleep(gap)


def parse_number(text):
    try:
        value = float(text.strip())
    except ValueError:
        raise ValueError("Time must be a number")

    if not math.isfinite(value) or value < 0:
        raise ValueError("Time must be a number")

    return value


def parse_timer(text):
    """hh:mm:ss, mm:ss or ss to seconds."""
    parts = text.strip().split(":")

    if len(parts) > 3:
        raise ValueError("Use hh:mm:ss")

    seconds = 0

    for part in parts:
        seconds = seconds * 60 + parse_number(part)

    if seconds < MIN_TIMER:
        raise ValueError("Time must be at least 00:00:01")

    return seconds


def parse_always(text):
    """Milliseconds to seconds."""
    seconds = parse_number(text) / 1000

    if seconds < MIN_ALWAYS:
        raise ValueError("Always needs at least 20 ms between clicks")

    return seconds


def parse_interval(text, mode):
    """Return the seconds between clicks, or raise ValueError with a readable message."""
    return parse_always(text) if mode == ALWAYS else parse_timer(text)


def parse_first_clicks(text):
    """How many clicks to make as soon as Start is pressed (0 makes none)."""
    try:
        count = int(text.strip())
    except ValueError:
        raise ValueError("First clicks must be a whole number")

    if not 0 <= count <= MAX_FIRST_CLICKS:
        raise ValueError(f"First clicks go from 0 to {MAX_FIRST_CLICKS}")

    return count


def next_deadline(deadline, interval, now):
    """The next click time: a steady cadence, but never a burst of catch-up clicks after the Mac slept."""
    following = deadline + interval

    return following if following > now else now + interval


def wait_until(deadline, cancel):
    """Sleep until the epoch `deadline`. Return False if `cancel` was set first."""
    while True:
        if cancel.is_set():
            return False

        remaining = deadline - time.time()

        if remaining <= 0:
            return True

        if cancel.wait(min(remaining / 2, 0.5) if remaining > 0.02 else 0.0005):
            return False


def save_title(x, y):
    return f"Save position (X={x:.0f}, Y={y:.0f})"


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

        if self.camera_sound is None:
            self.camera_sound = NSSound.soundNamed_(SOUND_CAMERA_FALLBACK)

        self.build_window()
        self.refresh_start()
        self.add_timer(0.1, self.check_stopped)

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
        self.camera_check = make_extension("camera_sound", self, b"extensionToggled:")
        first_clicks, self.first_clicks_icon, self.first_clicks_field, self.first_clicks_label = make_first_clicks(self)

        self.camera_check.setState_(NSControlStateValueOn)

        form = NSGridView.gridViewWithViews_([
            [make_label("Click every"), make_row([self.mode_control, self.time_field, self.hint_label], 8)],
            [make_label("Click type"), self.click_control],
            [make_label("Extensions"), make_row([self.click_check, self.camera_check, first_clicks], 12)],
        ])

        form.setColumnSpacing_(16)
        form.setRowSpacing_(12)

        for index in range(3):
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
        self.tabs.setEnabled_forSegment_(False, TAB_KEYBOARD)  # its layout comes later

        header = NSStackView.stackViewWithViews_([logo, make_label(APP_TITLE, size=24, bold=True), self.tabs])
        controls = NSStackView.stackViewWithViews_([form, buttons])

        for section in (header, controls):
            section.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
            section.setAlignment_(NSLayoutAttributeCenterX)
            section.setSpacing_(10)
            section.setTranslatesAutoresizingMaskIntoConstraints_(False)

        controls.setCustomSpacing_afterView_(22, form)

        # Like flex "space-between": the header sticks to the top, the controls to the bottom, the gap flexes.
        height = TOP_INSET + header.fittingSize().height + SECTION_GAP + controls.fittingSize().height + BOTTOM_INSET
        root = NSView.alloc().initWithFrame_(((0, 0), (WIDTH, height)))

        root.addSubview_(header)
        root.addSubview_(controls)

        for constraint in (
            header.centerXAnchor().constraintEqualToAnchor_(root.centerXAnchor()),
            header.topAnchor().constraintEqualToAnchor_constant_(root.topAnchor(), TOP_INSET),
            controls.centerXAnchor().constraintEqualToAnchor_(root.centerXAnchor()),
            controls.bottomAnchor().constraintEqualToAnchor_constant_(root.bottomAnchor(), -BOTTOM_INSET),
            controls.topAnchor().constraintGreaterThanOrEqualToAnchor_constant_(header.bottomAnchor(), MIN_GAP),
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
        self.refresh_start()

    def extensionToggled_(self, sender):
        self.click_sound_on = self.click_check.state() == NSControlStateValueOn
        self.sync_camera_watch()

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

    def saveClicked_(self, sender):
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
            x, y = self.position = cursor_position()

            self.save_button.setTitle_(save_title(x, y))
            self.refresh_start()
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
        if self.capturing or self.start_blocker() is not None:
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

        self.sync_camera_watch()
        self.let_sleep()
        self.start_button.setTitle_(START_TEXT)
        self.start_button.setKeyEquivalent_("\r")
        self.start_button.setBezelColor_(None)
        self.set_inputs_enabled(True)
        self.refresh_start()

    @objc.python_method
    def set_inputs_enabled(self, enabled):
        for control in (self.mode_control, self.time_field, self.click_control, self.first_clicks_field, self.save_button):
            control.setEnabled_(enabled)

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
