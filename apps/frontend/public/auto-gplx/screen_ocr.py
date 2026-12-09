"""Pick a region of the screen, capture it and read its text (macOS only).

Needs the Screen Recording permission for the app that runs Python (Terminal, iTerm...) or for Auto GPLX.app.
"""
import os

import objc
from AppKit import (
    NSApplication,
    NSBackingStoreBuffered,
    NSBezierPath,
    NSButton,
    NSColor,
    NSCursor,
    NSFont,
    NSFontWeightRegular,
    NSLayoutAttributeCenterX,
    NSPopUpButton,
    NSScreen,
    NSScreenSaverWindowLevel,
    NSStackView,
    NSTextAlignmentCenter,
    NSTextField,
    NSTrackingActiveAlways,
    NSTrackingArea,
    NSTrackingInVisibleRect,
    NSTrackingMouseMoved,
    NSUserInterfaceLayoutOrientationHorizontal,
    NSUserInterfaceLayoutOrientationVertical,
    NSView,
    NSWindow,
    NSWindowCollectionBehaviorCanJoinAllSpaces,
    NSWindowCollectionBehaviorFullScreenAuxiliary,
    NSWindowCollectionBehaviorStationary,
    NSWindowStyleMaskBorderless,
)
from Foundation import NSObject, NSRunLoop, NSRunLoopCommonModes, NSTimer
from Quartz import (
    CGBitmapContextCreate,
    CGColorSpaceCreateDeviceGray,
    CGContextDrawImage,
    CGContextSetInterpolationQuality,
    CGDataProviderCopyData,
    CGEventSourceKeyState,
    CGImageGetDataProvider,
    CGPreflightScreenCaptureAccess,
    CGRequestScreenCaptureAccess,
    CGWindowListCopyWindowInfo,
    CGWindowListCreateImageFromArray,
    kCGEventSourceStateCombinedSessionState,
    kCGImageAlphaNone,
    kCGInterpolationHigh,
    kCGNullWindowID,
    kCGWindowImageBestResolution,
    kCGWindowListOptionOnScreenOnly,
    kCGWindowNumber,
    kCGWindowOwnerPID,
)
from Vision import (
    VNImageRequestHandler,
    VNRecognizeTextRequest,
    VNRequestTextRecognitionLevelAccurate,
)

from screen_region import (
    COMPARE_TEXT,
    COMPARE_TITLES,
    KEEP_ALERTING,
    MIN_SIZE,
    MODE_TITLES,
    THUMBNAIL_SIZE,
    format_rect,
    hit_handle,
    panel_origin,
    rect_from_points,
    resize_rect,
)

ESCAPE_KEY = 53  # kVK_Escape
LANGUAGES = ["en-US"]
HANDLES = ("nw", "n", "ne", "e", "se", "s", "sw", "w")
HANDLE_SIZE = 8
OUTLINE_GAP = 2  # the dashed line is drawn this far outside the region, so it never lands in the capture
IDLE, DRAGGING, ADJUSTING = range(3)
CONFIRM_TEXT = "Confirm"
PANEL_INSET_X, PANEL_INSET_Y = 12, 10


def has_screen_access():
    return CGPreflightScreenCaptureAccess()


def request_screen_access():
    """Shows the macOS dialog that explains the permission and offers the settings."""
    CGRequestScreenCaptureAccess()


def capture_region(rect):
    """The pixels of `rect` (x, y, width, height in points from the top left of the main display), or None.

    The windows of this app are left out, so the region shows what is behind them: the window that comes back
    after the region is chosen may sit right over it, and would else become part of the baseline.
    """
    x, y, width, height = rect
    own = os.getpid()
    windows = [
        info[kCGWindowNumber]
        for info in CGWindowListCopyWindowInfo(kCGWindowListOptionOnScreenOnly, kCGNullWindowID)
        if info[kCGWindowOwnerPID] != own
    ]

    if not windows:
        return None

    return CGWindowListCreateImageFromArray(((x, y), (width, height)), windows, kCGWindowImageBestResolution)


def image_bytes(image):
    return bytes(CGDataProviderCopyData(CGImageGetDataProvider(image)))


def recognize_text(image):
    """All the text Vision reads in the image, one line per line of text."""
    request = VNRecognizeTextRequest.alloc().init()

    request.setRecognitionLevel_(VNRequestTextRecognitionLevelAccurate)
    request.setRecognitionLanguages_(LANGUAGES)
    request.setUsesLanguageCorrection_(True)

    handler = VNImageRequestHandler.alloc().initWithCGImage_options_(image, {})
    done, error = handler.performRequests_error_([request], None)

    if not done:
        raise RuntimeError(f"Vision could not read the image: {error}")

    lines = []

    for observation in request.results() or []:
        candidates = observation.topCandidates_(1)

        if candidates:
            lines.append(str(candidates[0].string()))

    return "\n".join(lines)


def thumbnail(image):
    """The picture as a grey grid of THUMBNAIL_SIZE cells a side, one byte per cell: noise in single pixels averages out."""
    size = THUMBNAIL_SIZE
    cells = bytearray(size * size)
    context = CGBitmapContextCreate(cells, size, size, 8, size, CGColorSpaceCreateDeviceGray(), kCGImageAlphaNone)

    CGContextSetInterpolationQuality(context, kCGInterpolationHigh)
    CGContextDrawImage(context, ((0, 0), (size, size)), image)

    return bytes(cells)


def escape_pressed():
    return CGEventSourceKeyState(kCGEventSourceStateCombinedSessionState, ESCAPE_KEY)


def screen_origin(screen):
    """The top left corner of a screen in the coordinates of the mouse and of the capture: y grows downward from the main display."""
    frame = screen.frame()
    main_height = NSScreen.screens()[0].frame().size.height

    return frame.origin.x, main_height - frame.origin.y - frame.size.height


def handle_points(rect):
    """Where each handle is drawn: the corners and the middle of each edge."""
    x, y, w, h = rect
    columns = {"w": x, "": x + w / 2, "e": x + w}
    rows = {"n": y, "": y + h / 2, "s": y + h}

    return [
        (columns["".join(side for side in name if side in "we")], rows["".join(side for side in name if side in "ns")])
        for name in HANDLES
    ]


class PickerWindow(NSWindow):
    def canBecomeKeyWindow(self):
        return True  # a borderless window is not key by default, and Return needs a key window


class SelectionView(NSView):
    """One per screen: nearly invisible, it catches the mouse and draws the dashed region and its handles."""

    @objc.python_method
    def setup(self, picker, screen):
        self.picker = picker
        self.screen = screen
        self.origin = screen_origin(screen)

        self.addTrackingArea_(
            NSTrackingArea.alloc().initWithRect_options_owner_userInfo_(
                self.bounds(), NSTrackingMouseMoved | NSTrackingActiveAlways | NSTrackingInVisibleRect, self, None
            )
        )

    @objc.python_method
    def size(self):
        bounds = self.bounds()

        return bounds.size.width, bounds.size.height

    @objc.python_method
    def point(self, event):
        point = self.convertPoint_fromView_(event.locationInWindow(), None)

        return point.x, point.y

    def isFlipped(self):
        return True  # y grows downward, like the coordinates of the mouse and of the capture

    def acceptsFirstMouse_(self, event):
        return True  # the first click counts although Auto GPLX was not the app in front

    def mouseDown_(self, event):
        self.picker.mouse_down(self, self.point(event))

    def mouseDragged_(self, event):
        self.picker.mouse_dragged(self, self.point(event))

    def mouseUp_(self, event):
        self.picker.mouse_up(self, self.point(event))

    def mouseMoved_(self, event):
        self.picker.mouse_moved(self, self.point(event))

    def drawRect_(self, dirty):
        rect = self.picker.rect if self.picker.active is self else None

        if rect is None:
            return

        x, y, w, h = rect
        outline = NSBezierPath.bezierPathWithRect_(
            ((x - OUTLINE_GAP, y - OUTLINE_GAP), (w + OUTLINE_GAP * 2, h + OUTLINE_GAP * 2))
        )

        NSColor.whiteColor().setStroke()  # white under black, so the line shows on any background
        outline.setLineWidth_(3)
        outline.stroke()
        NSColor.blackColor().setStroke()
        outline.setLineWidth_(1.5)
        outline.setLineDash_count_phase_([6.0, 4.0], 2, 0.0)
        outline.stroke()

        if self.picker.phase != ADJUSTING:
            return

        for px, py in handle_points(rect):
            square = NSBezierPath.bezierPathWithRect_(
                ((px - HANDLE_SIZE / 2, py - HANDLE_SIZE / 2), (HANDLE_SIZE, HANDLE_SIZE))
            )

            NSColor.whiteColor().setFill()
            square.fill()
            NSColor.blackColor().setStroke()
            square.setLineWidth_(1)
            square.stroke()


class RegionPicker(NSObject):
    """Hold and drag to draw a region, drag its corners or edges to resize it, Confirm to keep it, Esc to cancel.

    The screen is not dimmed: the windows that catch the mouse are almost transparent.
    `done(((x, y, width, height), mode, compare))` runs on Confirm, `done(None)` on Esc; the region is in points from
    the top left of the main display, the coordinates the capture uses; mode and compare are the items picked in the
    two popups (see screen_region.py).
    """

    @objc.python_method
    def start(self, done, show=True):
        self.done = done
        self.phase = IDLE
        self.active = None
        self.rect = None
        self.anchor = None
        self.handle = None
        self.timer = None
        self.escape_was_down = escape_pressed()
        self.views = []
        self.windows = []

        self.build_panel()

        for screen in NSScreen.screens():
            window = PickerWindow.alloc().initWithContentRect_styleMask_backing_defer_(
                ((0, 0), (100, 100)), NSWindowStyleMaskBorderless, NSBackingStoreBuffered, False
            )
            view = SelectionView.alloc().initWithFrame_(((0, 0), (100, 100)))

            view.setup(self, screen)
            window.setReleasedWhenClosed_(False)
            window.setFrame_display_(screen.frame(), False)
            window.setLevel_(NSScreenSaverWindowLevel)
            window.setOpaque_(False)
            window.setHasShadow_(False)
            window.setBackgroundColor_(NSColor.colorWithWhite_alpha_(0, 0.01))  # still catches the mouse, which a clear one does not
            window.setAcceptsMouseMovedEvents_(True)
            window.setCollectionBehavior_(
                NSWindowCollectionBehaviorCanJoinAllSpaces
                | NSWindowCollectionBehaviorFullScreenAuxiliary
                | NSWindowCollectionBehaviorStationary
            )
            window.setContentView_(view)
            self.views.append(view)
            self.windows.append(window)

        if show:
            for window in self.windows:
                window.orderFrontRegardless()

            NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
            NSCursor.crosshairCursor().set()

            self.timer = NSTimer.timerWithTimeInterval_repeats_block_(0.02, True, lambda timer: self.poll_escape())

            NSRunLoop.mainRunLoop().addTimer_forMode_(self.timer, NSRunLoopCommonModes)

    @objc.python_method
    def build_panel(self):
        """The coordinates, and under them the two popups (when to alert, what to compare) beside the Confirm button."""
        self.label = NSTextField.labelWithString_("")
        self.label.setFont_(NSFont.monospacedDigitSystemFontOfSize_weight_(12, NSFontWeightRegular))
        self.label.setAlignment_(NSTextAlignmentCenter)

        self.mode_popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (130, 26)), False)

        self.mode_popup.addItemsWithTitles_([MODE_TITLES[mode] for mode in sorted(MODE_TITLES)])
        self.mode_popup.selectItemAtIndex_(KEEP_ALERTING)
        self.mode_popup.setAccessibilityLabel_("When to alert")

        self.compare_popup = NSPopUpButton.alloc().initWithFrame_pullsDown_(((0, 0), (100, 26)), False)

        self.compare_popup.addItemsWithTitles_([COMPARE_TITLES[compare] for compare in sorted(COMPARE_TITLES)])
        self.compare_popup.selectItemAtIndex_(COMPARE_TEXT)
        self.compare_popup.setAccessibilityLabel_("What to compare")

        self.confirm = NSButton.buttonWithTitle_target_action_(CONFIRM_TEXT, self, b"confirmClicked:")

        self.confirm.setKeyEquivalent_("\r")

        self.buttons = NSStackView.stackViewWithViews_([self.mode_popup, self.compare_popup, self.confirm])

        self.buttons.setOrientation_(NSUserInterfaceLayoutOrientationHorizontal)
        self.buttons.setSpacing_(8)

        self.stack = NSStackView.stackViewWithViews_([self.label, self.buttons])

        self.stack.setOrientation_(NSUserInterfaceLayoutOrientationVertical)
        self.stack.setAlignment_(NSLayoutAttributeCenterX)
        self.stack.setSpacing_(8)
        self.stack.setTranslatesAutoresizingMaskIntoConstraints_(False)

        self.panel = NSView.alloc().initWithFrame_(((0, 0), (100, 100)))  # the card; its frame is set by refresh()

        self.panel.addSubview_(self.stack)
        self.stack.centerXAnchor().constraintEqualToAnchor_(self.panel.centerXAnchor()).setActive_(True)
        self.stack.centerYAnchor().constraintEqualToAnchor_(self.panel.centerYAnchor()).setActive_(True)
        self.panel.setWantsLayer_(True)

        layer = self.panel.layer()

        layer.setBackgroundColor_(NSColor.windowBackgroundColor().CGColor())
        layer.setCornerRadius_(10)
        layer.setBorderWidth_(1)
        layer.setBorderColor_(NSColor.separatorColor().CGColor())

    @objc.python_method
    def global_rect(self):
        """The region in the coordinates of the mouse and of the capture, whole points."""
        x, y, w, h = self.rect
        origin_x, origin_y = self.active.origin

        return round(origin_x + x), round(origin_y + y), round(w), round(h)

    @objc.python_method
    def refresh(self):
        """Redraws the region and puts the panel, with the coordinates, where it fits."""
        if self.active is None:
            return

        self.label.setStringValue_(format_rect(self.global_rect()))
        self.buttons.setHidden_(self.phase != ADJUSTING)
        self.stack.layoutSubtreeIfNeeded()

        fitting = self.stack.fittingSize()
        size = (fitting.width + PANEL_INSET_X * 2, fitting.height + PANEL_INSET_Y * 2)
        left, top = panel_origin(self.rect, size, self.active.size())

        self.panel.setFrame_(((left, top), size))
        self.panel.layoutSubtreeIfNeeded()

        for view in self.views:
            view.setNeedsDisplay_(True)

    @objc.python_method
    def reset(self):
        self.panel.removeFromSuperview()

        previous, self.active = self.active, None
        self.phase = IDLE
        self.rect = None

        if previous is not None:
            previous.setNeedsDisplay_(True)

    @objc.python_method
    def mouse_down(self, view, point):
        if self.phase == IDLE:
            self.active = view
            self.anchor = point
            self.rect = (point[0], point[1], 0, 0)
            self.phase = DRAGGING

            view.addSubview_(self.panel)
            view.window().makeKeyWindow()
        elif self.phase == ADJUSTING and view is self.active:
            self.handle = hit_handle(self.rect, point)

        self.refresh()

    @objc.python_method
    def mouse_dragged(self, view, point):
        if view is not self.active:
            return

        if self.phase == DRAGGING:
            self.rect = rect_from_points(self.anchor, point, view.size())
        elif self.phase == ADJUSTING and self.handle:
            self.rect = resize_rect(self.rect, self.handle, point, view.size())

        self.refresh()

    @objc.python_method
    def mouse_up(self, view, point):
        self.handle = None

        if view is not self.active or self.phase != DRAGGING:
            return

        if self.rect[2] >= MIN_SIZE and self.rect[3] >= MIN_SIZE:
            self.phase = ADJUSTING
            self.refresh()
        else:
            self.reset()  # a click, or a region too small to hold any text: start over

    @objc.python_method
    def mouse_moved(self, view, point):
        handle = hit_handle(self.rect, point) if self.phase == ADJUSTING and view is self.active else None
        cursor = {"n": NSCursor.resizeUpDownCursor, "s": NSCursor.resizeUpDownCursor, "e": NSCursor.resizeLeftRightCursor, "w": NSCursor.resizeLeftRightCursor}

        (cursor.get(handle) or NSCursor.crosshairCursor)().set()

    @objc.python_method
    def poll_escape(self):
        down = escape_pressed()

        if down and not self.escape_was_down:
            self.finish(None)

        self.escape_was_down = down

    def confirmClicked_(self, sender):
        self.finish((self.global_rect(), self.mode_popup.indexOfSelectedItem(), self.compare_popup.indexOfSelectedItem()))

    @objc.python_method
    def finish(self, result):
        if self.timer is not None:
            self.timer.invalidate()
            self.timer = None

        try:
            self.done(result)
        finally:
            self.panel.removeFromSuperview()

            for window in self.windows:
                window.orderOut_(None)

            NSCursor.arrowCursor().set()
