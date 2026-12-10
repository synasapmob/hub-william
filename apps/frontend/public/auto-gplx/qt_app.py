"""Auto GPLX: the window (Qt), the same on macOS and Windows, over the same engine, parsers and saved state.

What differs by system is the `system` the engine is given (what sends the keys and clicks and reads the keys held):
  macOS                 mac_system.py       Quartz events, and the Accessibility permission
  Windows               windows_system.py   SendInput and GetAsyncKeyState
Only the one that is used is imported. `auto-gplx --check` tells whether this machine lets it. The shortcuts are Option with / . or ,
on a Mac and Alt with them on Windows. (Linux, on X11 and on Wayland, was written and taken out of the first version: see the history.)
"""
import json
import sys
import threading
import time
import traceback

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QStyle, QTabWidget, QToolButton, QToolTip, QVBoxLayout, QWidget,
)

from app_state import as_bool, as_int, as_position, as_text, load_state, state_path, write_state
from click_timing import (
    ALWAYS, DEFAULT_FIRST_CLICKS, DEFAULT_TEXT, FIRST_CLICKS_GAP, HINT_TEXT, TIMER, next_deadline, parse_first_clicks,
    parse_interval, save_title, wait_until,
)
from engine import InputUnavailable, KeysEngine
from key_sequence import (
    DEFAULT_PRESS_DELAYS, DEFAULT_ROWS, DEFAULT_THEN, DEFAULT_THEN_DELAYS, DEFAULT_TIMER, ENTRY_CHOICES, ENTRY_DELAY, MAX_STEPS, SAY_EVERY,
    DEFAULT_BINDINGS, MODIFIER_LABELS, MODIFIERS, SHORTCUT_ABOUT, SHORTCUT_KEY_NAMES, SHORTCUT_ROLES, SHORTCUTS, Binding, KeyCycle, Phases, SpokenCount, Step, binding_error,
    bindings_from_state, missing_spots, parse_clock, parse_delays, parse_key, position_text, rows_from_state, spot_users, state_from_bindings,
    state_from_rows, warning_text,
)

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"

APP_TITLE = "Auto GPLX"
START_TEXT = "Start Auto"  # both tabs have one: the clicks start from the Click tab and the keys from the Keyboard tab
CANCEL_TEXT = "Cancel (ESC)"
START_KEYS_TEXT = START_TEXT
SAVE_TEXT = "Save position"
TAB_CLICK, TAB_KEYBOARD = 0, 1
WIDTH = 460
ROLE_WIDTH, KEYS_WIDTH, WHERE_WIDTH, COORDINATE_WIDTH = 88, 104, 128, 72  # the boxes of a row of Clicks, each apart: what it does, its keys, where
SPOT_WARNING_STYLE = "color: #b45309; font-size: 11px;"
SECTION_STYLE = "font-weight: bold;"
MARGIN_TOP, MARGIN_SIDE, MARGIN_BOTTOM = 28, 24, 22  # between the window and what is in it
SECTION_GAP = 18  # between the sections of a tab (Steps, Click spots, Delays)
BLOCK_GAP = 26  # the least space between the form of a tab and its buttons; a taller window gives them more
ICON_SIZE = 56
STEP_KEY_WIDTH, STEP_ENTRY_WIDTH, STEP_TIME_WIDTH, STEP_REMOVE_WIDTH, STEP_HANDLE_WIDTH, STEP_GAP = 84, 104, 84, 28, 28, 8
ADD_WIDTH = 72  # the + Add button, at the right end of the heading of the steps
GRIP_HELD_STYLE = "QPushButton { color: #2f81f7; }"  # the grip while it is held: only its icon takes the colour, the row does not
ICON_BUTTON = 18  # the little buttons with an arrow of refreshing, in the titles of the columns of the steps
ICON_BUTTON_STYLE = "QToolButton { color: gray; border: none; font-size: 14px; } QToolButton:hover { color: #333333; } QToolButton:disabled { color: #cfcfcf; }"
CAMERA_CHECK_MS = 500  # how often the camera is looked at, on a Mac, while the keys or the clicks run
PERMISSION_CHECK_MS = 500  # how often a Mac is asked whether Accessibility is allowed yet
STATE_SAVE_MS = 500  # how often the app looks whether what it keeps has changed, and writes it when it has: the file is a few KB, so this costs nothing
STOP_CHECK_MS = 100  # how often it looks whether the Esc watcher stopped the run
CAPTURE_POLL_MS = 10
BUTTON_HEIGHT = 32  # the big buttons of a tab: Start Auto, Refresh and Save position
BUTTON_BOX = "border-radius: 4px; padding: 5px 12px;"  # the button draws its own box, flat, so its colour is exactly the one asked for (Fusion would shade it)
START_STYLE = (
    f"QPushButton {{ background-color: #007bff; color: white; border: 1px solid #007bff; {BUTTON_BOX} }} "
    "QPushButton:hover { background-color: #0069d9; border-color: #0062cc; } QPushButton:pressed { background-color: #0062cc; border-color: #005cbf; } "
    "QPushButton:disabled { background-color: #80bdff; border-color: #80bdff; color: white; }"
)  # the button that starts a run: blue, with white text
CANCEL_STYLE = (
    f"QPushButton {{ background-color: #dc3545; color: white; border: 1px solid #dc3545; {BUTTON_BOX} }} "
    "QPushButton:hover { background-color: #c82333; border-color: #bd2130; } QPushButton:pressed { background-color: #bd2130; border-color: #b21f2d; } "
    "QPushButton:disabled { background-color: #b9b9b9; border-color: #b9b9b9; }"
)  # the same button while the run goes on: red
SHORTCUT_NAMES = [binding.text(MAC) for binding in DEFAULT_BINDINGS]  # the keys of the three on a first run: Opt+/ on a Mac, Alt+/ on Windows
BOX_STYLE = "QLabel { background: palette(base); border: 1px solid palette(mid); border-radius: 3px; padding: 0 10px; }"  # a box that says something and does nothing
RECORDING_STYLE = "QPushButton { color: #2f81f7; }"  # the box of a shortcut while it waits for the keys
ACTIVE_KEY_STYLE = "QLineEdit, QLineEdit:disabled { color: #ea6a00; }"  # the key of the step under way: orange, also while the list cannot be edited


def caption(text, width=None):
    label = QLabel(text)

    label.setStyleSheet("color: gray; font-size: 11px;")

    if width:
        label.setFixedWidth(width)

    return label


def field(text, width):
    edit = QLineEdit(text)

    edit.setFixedWidth(width)

    return edit


def row(*widgets, spacing=8):
    box = QHBoxLayout()

    box.setSpacing(spacing)
    box.setContentsMargins(0, 0, 0, 0)

    for widget in widgets:
        box.addWidget(widget)

    box.addStretch(1)

    return box


def input_mode():
    """"mac" or "win32": how the keys and clicks are sent on this machine. Raises InputUnavailable on any other system."""
    if MAC:
        return "mac"

    if WINDOWS:
        return "win32"

    raise InputUnavailable("Auto GPLX runs on macOS and Windows")


def make_sounds(mode):
    if mode == "mac":
        from mac_system import Sounds
    elif mode == "win32":
        from windows_system import Sounds
    else:
        raise InputUnavailable("Auto GPLX runs on macOS and Windows")

    return Sounds()


def permitted(mode, prompt=False):
    """Whether this system lets the app send keys and clicks to the other apps. Only a Mac asks the person for it (Accessibility); `prompt`:
    and when it is not allowed, macOS explains and offers the settings."""
    if mode != "mac":
        return True

    from mac_system import trusted

    return trusted(prompt)


def accessibility_text():
    from mac_system import ACCESSIBILITY_TEXT

    return ACCESSIBILITY_TEXT


def make_system(mode, sounds, show_step):
    """The system of the engine for `mode`. Raises InputUnavailable, with what to do, when this machine does not let it."""
    if mode == "mac":
        from mac_system import MacSystem

        return MacSystem(sounds=sounds, show_step=show_step)

    if mode == "win32":
        from windows_system import WindowsSystem

        return WindowsSystem(sounds=sounds, show_step=show_step)

    raise InputUnavailable("Auto GPLX runs on macOS and Windows")


DOCK_MARGIN = 100 / 1024  # macOS draws an icon in 824 of every 1024 pixels of its square (the icons of VS Code, Discord, Slack, Chrome... all measure 80.2%)


def app_icon(size, margin=0.0):
    """The icon of the app: a pointer on a blue square with round corners, drawn here (there is no picture file to ship).

    `margin`: the share of the side left clear all round, with a soft shadow under the square. A Mac wants DOCK_MARGIN, or the icon is a
    quarter bigger than the others in the Dock; in the window it fills its square (0).
    """
    scale = 2  # drawn twice as large and told so, so it is sharp on a screen of twice the pixels
    pixmap = QPixmap(size * scale, size * scale)

    pixmap.setDevicePixelRatio(scale)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)

    painter.setRenderHint(QPainter.Antialiasing)

    inset = size * margin
    body = size - 2 * inset
    radius = body * 0.2237

    if margin:
        for step in range(8):  # the shadow: the square a little lower and wider each time, a little fainter
            grow = body * 0.004 * step
            shadow = QPainterPath()

            shadow.addRoundedRect(QRectF(inset - grow, inset + body * 0.012 - grow, body + 2 * grow, body + 2 * grow), radius + grow, radius + grow)
            painter.fillPath(shadow, QColor(0, 0, 0, 14))

    square = QPainterPath()

    square.addRoundedRect(QRectF(inset, inset, body, body), radius, radius)
    painter.fillPath(square, QColor("#2f81f7"))

    pointer = QPainterPath()
    points = [(0.30, 0.17), (0.30, 0.79), (0.45, 0.65), (0.55, 0.85), (0.65, 0.80), (0.55, 0.61), (0.75, 0.61)]

    pointer.moveTo(QPointF(inset + points[0][0] * body, inset + points[0][1] * body))

    for x, y in points[1:]:
        pointer.lineTo(QPointF(inset + x * body, inset + y * body))

    pointer.closeSubpath()
    painter.fillPath(pointer, QColor("white"))
    painter.end()

    return pixmap


def app_icons():
    """The icon of the window and, on a Mac, of the Dock."""
    icon = QIcon()

    for size in (16, 32, 64, 128, 256, 512):
        icon.addPixmap(app_icon(size, DOCK_MARGIN if MAC else 0.0))

    return icon


def light_palette():
    """The colours of the window, the same on every system: light."""
    palette = QPalette(QColor("#efefef"), QColor("#efefef"))  # from a button and a window colour, so the shades between them are worked out
    colours = {
        QPalette.Window: "#efefef", QPalette.WindowText: "#1f1f1f", QPalette.Base: "#ffffff", QPalette.AlternateBase: "#f6f6f6",
        QPalette.ToolTipBase: "#ffffdc", QPalette.ToolTipText: "#1f1f1f", QPalette.Text: "#1f1f1f", QPalette.Button: "#efefef",
        QPalette.ButtonText: "#1f1f1f", QPalette.BrightText: "#ffffff", QPalette.Link: "#0b5fd6", QPalette.Highlight: "#2f81f7",
        QPalette.HighlightedText: "#ffffff", QPalette.PlaceholderText: "#8a8a8a",
    }

    for role, colour in colours.items():
        palette.setColor(role, QColor(colour))

    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        palette.setColor(QPalette.Disabled, role, QColor("#9a9a9a"))

    palette.setColor(QPalette.Disabled, QPalette.Button, QColor("#e4e4e4"))

    return palette


def apply_theme(app):
    """The look of the window on every system: the Fusion style, light. (What the desktop prefers is not asked: a Mac and a Windows set to dark
    get the same window.)"""
    app.setStyle("Fusion")

    hints = app.styleHints()

    if hasattr(hints, "setColorScheme"):  # Qt 6.8 and newer: the title bar and the controls follow
        hints.setColorScheme(Qt.ColorScheme.Light)

    app.setPalette(light_palette())


def run_check():
    """`auto-gplx --check`: what this machine lets the app do, in lines a person can read and send."""
    try:
        mode = input_mode()
    except InputUnavailable as error:
        print(f"NOT supported: {error}")

        return 1

    if mode == "mac":
        from mac_system import check as mac_check

        print("system: macOS; keys and clicks are sent as Quartz events")

        lines = mac_check()
    else:
        from windows_system import check as windows_check

        print("system: Windows; keys and clicks are sent by SendInput")

        lines = windows_check()

    for line in lines:
        print(line)

    return 0 if not any("NOT" in line for line in lines) else 1


def key_of_event(event):
    """The name, in SHORTCUT_KEY_CODES, of the key a key event is from, by its place on the keyboard (so Option with the key of "/", which types
    a different sign, is "/"), or None when no shortcut may use it."""
    if MAC:
        return SHORTCUT_KEY_NAMES.get(event.nativeVirtualKey())

    if WINDOWS:
        from windows_system import SHORTCUT_SCANCODE_NAMES

        return SHORTCUT_SCANCODE_NAMES.get(event.nativeScanCode())

    return None


def modifiers_of(qt_modifiers):
    """The modifier keys of a key event as a frozenset of names of key_sequence.MODIFIERS. (Qt calls the Command key of a Mac Control, and its
    Control key Meta.)"""
    pairs = (
        (Qt.AltModifier, "alt"), (Qt.ShiftModifier, "shift"),
        (Qt.ControlModifier, "cmd" if MAC else "ctrl"), (Qt.MetaModifier, "ctrl" if MAC else "cmd"),
    )

    return frozenset(name for flag, name in pairs if qt_modifiers & flag)


MODIFIER_KEYS = (Qt.Key_Shift, Qt.Key_Control, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr, Qt.Key_CapsLock)


def modifier_of_key(key):
    """The name of key_sequence.MODIFIERS that a modifier key is, or None."""
    return {
        Qt.Key_Alt: "alt", Qt.Key_Shift: "shift", Qt.Key_Control: "cmd" if MAC else "ctrl", Qt.Key_Meta: "ctrl" if MAC else "cmd",
    }.get(key)


class ShortcutBox(QPushButton):
    """The box that says the keys of a shortcut (Opt+/). Pressed, it waits for the keys the person wants, modifiers and a key, and takes them;
    Esc, a second press or a click elsewhere leaves it as it was."""

    recorded = Signal(object)  # the keys that were pressed: a Binding (the window says whether they will do)

    def __init__(self):
        super().__init__()

        self.recording = False
        self.keys = ""  # what it says when it is not waiting
        self.setFixedWidth(KEYS_WIDTH)
        self.setFocusPolicy(Qt.StrongFocus)
        self.clicked.connect(self.begin)

    def show_keys(self, text, tooltip):
        self.keys = text

        self.setToolTip(tooltip)

        if not self.recording:
            self.setText(text)

    def begin(self):
        if self.recording:  # a second press gives it up
            return self.finish()

        self.recording = True

        self.setText("Press keys...")
        self.setStyleSheet(RECORDING_STYLE)
        self.setFocus()
        self.grabKeyboard()  # the keys go to this box, whatever they would do elsewhere

    def finish(self):
        if not self.recording:
            return

        self.recording = False

        self.releaseKeyboard()
        self.setStyleSheet("")
        self.setText(self.keys)

    def refuse(self, message):
        """The keys will not do: say why, and go on waiting for others."""
        self.setText("Press keys...")
        QToolTip.showText(self.mapToGlobal(QPoint(0, self.height())), message, self)

    def preview(self, modifiers):
        labels = MODIFIER_LABELS[MAC]
        held = [labels[name] for name in MODIFIERS if name in modifiers]

        self.setText("+".join(held) + "+..." if held else "Press keys...")

    def event(self, event):
        if self.recording and event.type() == QEvent.ShortcutOverride:  # the shortcuts of the app (Cmd+Q...) are keys to take, not to obey
            event.accept()

            return True

        return super().event(event)

    def keyPressEvent(self, event):
        if not self.recording:
            return super().keyPressEvent(event)

        key = event.key()
        mods = modifiers_of(event.modifiers())

        if key == Qt.Key_Escape:
            self.finish()
        elif key in MODIFIER_KEYS:
            self.preview(mods | {modifier_of_key(key)} - {None})  # this key is held now, whether the event says so or not
        elif key_of_event(event) is None:
            self.refuse("That key cannot be a shortcut")
        else:
            self.recorded.emit(Binding(mods, key_of_event(event)))

    def keyReleaseEvent(self, event):
        if self.recording and event.key() in MODIFIER_KEYS:
            self.preview(modifiers_of(event.modifiers()) - {modifier_of_key(event.key())})  # and this one is not, whether the event says so or not
        else:
            super().keyReleaseEvent(event)

    def focusOutEvent(self, event):
        self.finish()
        super().focusOutEvent(event)

    def changeEvent(self, event):
        if event.type() == QEvent.EnabledChange and not self.isEnabled():
            self.finish()

        super().changeEvent(event)


class SpotPopover(QFrame):
    """The little panel that opens under the chip of a spot: where the spot is (X and Y, which can be typed), Pick on screen, Clear, and who
    uses it. It closes by itself when the person clicks outside it or presses Esc."""

    moved = Signal(object)  # the spot was typed or cleared: (x, y), or None
    picking = Signal(int)  # Pick on screen was pressed, for the shortcut with this index

    def __init__(self, parent):
        super().__init__(parent, Qt.Popup)

        self.index = 0
        self.setFrameShape(QFrame.StyledPanel)

        self.title = QLabel()
        self.about = QLabel()
        self.x_field = field("", COORDINATE_WIDTH)
        self.y_field = field("", COORDINATE_WIDTH)
        self.pick = QPushButton("Pick on screen")
        self.clear = QPushButton("Clear")
        self.users = QLabel()

        self.title.setStyleSheet("font-weight: bold;")
        self.about.setWordWrap(True)
        self.users.setStyleSheet("color: gray; font-size: 11px;")
        self.users.setWordWrap(True)
        self.x_field.textEdited.connect(self.typed)
        self.y_field.textEdited.connect(self.typed)
        self.pick.clicked.connect(self.pick_clicked)
        self.clear.clicked.connect(self.clear_clicked)

        layout = QVBoxLayout(self)

        layout.setSpacing(8)
        layout.addWidget(self.title)
        layout.addWidget(self.about)
        layout.addLayout(row(QLabel("X"), self.x_field, QLabel("Y"), self.y_field))

        buttons = QHBoxLayout()

        buttons.addWidget(self.pick, 1)
        buttons.addWidget(self.clear)
        layout.addLayout(buttons)
        layout.addWidget(self.users)
        self.setFixedWidth(280)

    def open_for(self, index, name, about, position, users, anchor):
        self.index = index

        self.title.setText(name)
        self.about.setText(about)
        self.users.setText(f"Used by: {users}")
        self.show_position(position)
        self.move(anchor.mapToGlobal(QPoint(0, anchor.height() + 2)))
        self.show()
        self.pick.setFocus()

    def show_position(self, position):
        self.x_field.setText("" if position is None else str(position[0]))
        self.y_field.setText("" if position is None else str(position[1]))

    def typed(self, _text=None):
        """Both fields hold whole numbers: that is the spot, at once. Anything else leaves the spot as it was."""
        try:
            position = (int(self.x_field.text()), int(self.y_field.text()))
        except ValueError:
            return

        self.moved.emit(position)

    def pick_clicked(self):
        self.close()
        self.picking.emit(self.index)

    def clear_clicked(self):
        self.show_position(None)
        self.moved.emit(None)


class DragHandle(QPushButton):
    """The grip at the end of a row: held and moved up or down, it takes the row to another place in the list."""

    grabbed = Signal()  # it was pressed
    dragged = Signal(int)  # where the pointer is now, up and down, in the pixels of the screen
    dropped = Signal()  # it was let go

    def __init__(self):
        super().__init__("\u2261")

        self.held = False
        self.setFixedWidth(STEP_HANDLE_WIDTH)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("Hold and drag to move this step up or down")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self.isEnabled():
            return super().mousePressEvent(event)

        self.held = True  # the box is not pressed down as a button is (only its icon takes the colour), so the button's own handling is left out

        self.setCursor(Qt.ClosedHandCursor)
        self.setStyleSheet(GRIP_HELD_STYLE)
        self.grabbed.emit()

    def mouseMoveEvent(self, event):
        if self.held:
            self.dragged.emit(int(event.globalPosition().y()))

    def mouseReleaseEvent(self, event):
        if not self.held:
            return super().mouseReleaseEvent(event)

        self.held = False

        self.setCursor(Qt.OpenHandCursor)
        self.setStyleSheet("")
        self.dropped.emit()


class StepRow(QWidget):
    """One row of the list of steps: its key, what it fires when it begins, its time, the x that removes it and the grip that moves it."""

    changed = Signal()  # something in the row was edited
    removed = Signal(object)  # the x was pressed: this row
    grabbed = Signal(object)  # the grip was pressed: this row
    dragged = Signal(object, int)  # the grip moves: this row, and where the pointer is, up and down, on the screen
    dropped = Signal(object)  # the grip was let go: this row

    def __init__(self, key, entry, clock, names=None):
        super().__init__()

        self.key = field(key, STEP_KEY_WIDTH)
        self.key.setToolTip("The key this step presses: a letter, a number, an arrow (arrow-right), space, return or tab")
        self.entry = QComboBox()
        self.entry.addItems(["none"] + [SHORTCUT_ROLES[index] for index in ENTRY_CHOICES if index is not None])  # by what each does, not by its keys
        self.entry.setFixedWidth(STEP_ENTRY_WIDTH)
        self.entry.setCurrentIndex(ENTRY_CHOICES.index(entry) if entry in ENTRY_CHOICES else 0)
        self.time = field(clock, STEP_TIME_WIDTH)
        self.set_names(names or SHORTCUT_NAMES)
        self.remove = QPushButton("x")
        self.remove.setFixedWidth(STEP_REMOVE_WIDTH)
        self.remove.setToolTip("Remove this step")
        self.remove.clicked.connect(lambda: self.removed.emit(self))
        self.handle = DragHandle()  # the last box of the row
        self.handle.grabbed.connect(lambda: self.grabbed.emit(self))
        self.handle.dragged.connect(lambda y: self.dragged.emit(self, y))
        self.handle.dropped.connect(lambda: self.dropped.emit(self))

        for edit in (self.key, self.time):
            edit.textChanged.connect(lambda *_: self.changed.emit())

        self.entry.currentIndexChanged.connect(lambda *_: self.changed.emit())

        box = QHBoxLayout(self)

        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(STEP_GAP)

        for widget in (self.key, self.entry, self.time, self.remove, self.handle):
            box.addWidget(widget)

        box.addStretch(1)

    def set_active(self, active):
        """The step under way, the one that moves on when its time is up: its key is in orange, and nothing else of the row changes."""
        self.key.setStyleSheet(ACTIVE_KEY_STYLE if active else "")

    def set_names(self, names):
        """The tooltips say which keys each thing is, as they are now: the person can change them."""
        self.entry.setToolTip(
            f"What it does {ENTRY_DELAY:g} s after this step begins ({', '.join(f'{SHORTCUT_ROLES[index]}: {names[index]}' for index in ENTRY_CHOICES if index is not None)})"
        )
        self.time.setToolTip(
            f"How long this step lasts. When it is up, {SHORTCUT_ROLES[0]} runs ({names[0]}) and the next step begins; 00:00 keeps it until you press {names[0]}"
        )

    def values(self):
        """(key, entry, time): the key and the time as typed, the entry as an index of SHORTCUTS or None."""
        return self.key.text(), ENTRY_CHOICES[self.entry.currentIndex()], self.time.text()

    def set_inputs_enabled(self, enabled, several):
        """`several`: there is more than one step, so one can be removed and one can be moved."""
        for widget in (self.key, self.entry, self.time):
            widget.setEnabled(enabled)

        self.remove.setEnabled(enabled and several)
        self.handle.setEnabled(enabled and several)


class Tabs(QTabWidget):
    """The tabs, as tall as the tab in view wants: a QTabWidget is as tall as the tallest of its tabs, and the short one would be left with a gap."""

    def current_height(self, base, hint):
        heights = [hint(self.widget(index)).height() for index in range(self.count())]
        current = self.currentWidget()

        if current is None or not heights:
            return base.height()

        return base.height() - max(heights) + hint(current).height()

    def sizeHint(self):
        size = super().sizeHint()

        size.setHeight(self.current_height(size, lambda page: page.sizeHint()))

        return size

    def minimumSizeHint(self):
        size = super().minimumSizeHint()

        size.setHeight(self.current_height(size, lambda page: page.minimumSizeHint()))

        return size


class Window(QWidget):
    step_shown = Signal(int)  # the engine, in its thread, says which step is under way (0 is the first): the window marks it in its own

    def __init__(self, sounds=None, mode=None):
        super().__init__()

        self.step_shown.connect(self.mark_step)

        self.sounds = sounds
        self.mode = mode or input_mode()
        self.problem = None  # why the keys and clicks cannot be sent here, in words for the person

        try:
            self.system = make_system(self.mode, sounds, self.step_shown.emit)
        except InputUnavailable as error:
            self.problem = f"Cannot send keys and clicks: {error}."
            self.system = None

        if self.problem is None and not permitted(self.mode, prompt=True):  # a Mac asks once; until it is allowed the window says so
            self.problem = accessibility_text()

        self.position = None  # where the clicks of the Click tab go
        self.shortcut_positions = [None] * len(SHORTCUTS)  # where each shortcut clicks
        self.shortcut_bindings = list(DEFAULT_BINDINGS)  # the keys of each: the person may change them
        self.press_delays = DEFAULT_PRESS_DELAYS  # how long the key of a step waits...
        self.current_step = 0  # the step under way: what the engine says while the keys run, and, when they stop, where they were: the next run begins there
        self.cycle = None  # the cycle of the run of the keys, while there is one: it knows where the run is
        self.then_delays = DEFAULT_THEN_DELAYS  # ...and the other key, the right arrow: neither is shown or kept, and a settings file does not change them
        self.capturing = False
        self.capture_target = None  # the shortcut whose position is being saved; None for the spot of the clicks
        self.capture_seen_up = False
        self.capture_escape_was_down = False
        self.capture_timer = QTimer(self)
        self.cancel = None
        self.window_hidden = False  # true while the keys run and this window is out of their way
        self.click_sound_on = False
        self.count_on = False
        self.step_rows = []  # the list of steps, a row each
        self.camera_kept = True  # the Camera setting (only a Mac has it; the state file carries it through on the other systems)
        self.camera_was_on = False
        self.camera_timer = QTimer(self)
        self.permission_timer = QTimer(self)
        self.spoken = SpokenCount(SAY_EVERY)  # lives as long as the app: only a change of the Press number starts it again
        self.refresh_requested = threading.Event()  # set by Refresh while the keys run; the run starts over when it sees it
        self.state_file = state_path()

        self.setWindowTitle(APP_TITLE)
        self.setFixedWidth(WIDTH)
        self.build()
        self.apply_state(load_state(self.state_file))

        self.saved_text = json.dumps(self.collect_state(), sort_keys=True)  # what the file holds now: written over only when this changes

        self.refresh_start()
        self.refresh_keys_start()
        self.capture_timer.timeout.connect(self.poll_capture)
        self.camera_timer.timeout.connect(self.poll_camera)
        self.permission_timer.timeout.connect(self.poll_permission)

        if self.problem and self.mode == "mac":
            self.permission_timer.start(PERMISSION_CHECK_MS)

        self.every(STOP_CHECK_MS, self.check_stopped)
        self.every(STATE_SAVE_MS, self.save_state)

    def every(self, milliseconds, callback):
        timer = QTimer(self)

        timer.timeout.connect(callback)
        timer.start(milliseconds)

    # ----- the window

    def build(self):
        """Three blocks, spread over the height of the window: the header (the icon, the name and, centred, the tabs), the tab (its form, and at
        the foot its buttons) and, between them, whatever space the window has to give."""
        layout = QVBoxLayout(self)

        layout.setContentsMargins(MARGIN_SIDE, MARGIN_TOP, MARGIN_SIDE, MARGIN_BOTTOM)
        layout.setSpacing(6)

        self.icon_label = QLabel()
        self.icon_label.setPixmap(app_icon(ICON_SIZE))
        self.icon_label.setAlignment(Qt.AlignHCenter)
        self.title = QLabel(APP_TITLE)

        self.title.setAlignment(Qt.AlignHCenter)
        self.title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(self.icon_label)
        layout.addWidget(self.title)
        layout.addSpacing(14)

        warning = self.problem

        self.note = QLabel(warning or "")  # there when there is something to say; a Mac's goes when Accessibility is allowed

        self.note.setWordWrap(True)
        self.note.setStyleSheet("background: #fff3cd; color: #5c4600; border: 1px solid #e0c36a; border-radius: 4px; padding: 6px;")
        self.note.setVisible(bool(warning))
        layout.addWidget(self.note)

        self.tabs = Tabs()

        self.tabs.setStyleSheet("QTabWidget::tab-bar { alignment: center; }")  # the tabs are under the name, in the middle
        self.tabs.addTab(self.build_click_tab(), "Click")
        self.tabs.addTab(self.build_keys_tab(), "Keyboard")
        self.tabs.currentChanged.connect(lambda *_: QTimer.singleShot(0, self.fit))  # the list of steps may be longer than the Click tab is
        layout.addWidget(self.tabs, 1)

    def build_click_tab(self):
        page = QWidget()
        grid = QGridLayout()

        self.mode_control = QComboBox()
        self.mode_control.addItems(["Timer", "Always"])
        self.mode_control.currentIndexChanged.connect(self.mode_changed)
        self.time_field = field(DEFAULT_TEXT[TIMER], 110)
        self.time_field.textChanged.connect(self.changed)
        self.hint_label = caption(HINT_TEXT[TIMER])
        self.click_buttons = [QPushButton("One-Click"), QPushButton("Double-Click")]
        self.click_group = QButtonGroup(self)

        for number, button in enumerate(self.click_buttons):
            button.setCheckable(True)
            self.click_group.addButton(button, number)

        self.click_buttons[0].setChecked(True)

        self.click_check = QCheckBox("Click")
        self.click_check.setIcon(self.style().standardIcon(QStyle.SP_MediaVolume))  # a speaker, as Count and Camera have
        self.click_check.setToolTip("Sound on click")
        self.click_check.toggled.connect(lambda on: setattr(self, "click_sound_on", on))
        self.camera_check = self.make_camera_check()  # the same setting on both tabs; only a Mac has it
        self.first_clicks_field = field(DEFAULT_FIRST_CLICKS, 44)
        self.first_clicks_field.setToolTip("Clicks made as soon as Start is pressed, before the timer begins")
        self.first_clicks_field.textChanged.connect(self.changed)

        self.save_button = QPushButton(SAVE_TEXT)

        self.save_button.setFixedHeight(BUTTON_HEIGHT)
        self.save_button.clicked.connect(lambda: self.begin_capture(None))
        self.start_button = QPushButton(START_TEXT)

        self.start_button.setStyleSheet(START_STYLE)
        self.start_button.setFixedHeight(BUTTON_HEIGHT)
        self.start_button.clicked.connect(self.start_clicked)

        grid.addWidget(QLabel("Click every"), 0, 0)
        grid.addLayout(row(self.mode_control, self.time_field, self.hint_label), 0, 1)
        grid.addWidget(QLabel("Click type"), 1, 0)
        grid.addLayout(row(*self.click_buttons, spacing=0), 1, 1)
        grid.addWidget(QLabel("Extensions"), 2, 0)
        grid.addLayout(row(self.click_check, *([self.camera_check] if self.mode == "mac" else []), QLabel("First clicks"), self.first_clicks_field, spacing=12), 2, 1)
        grid.setVerticalSpacing(12)

        layout = QVBoxLayout(page)

        layout.addLayout(grid)
        layout.addSpacing(BLOCK_GAP)
        layout.addStretch(1)  # a taller window gives its space to this gap: the buttons stay at the foot
        layout.addWidget(self.save_button)
        layout.addWidget(self.start_button)

        return page

    def build_keys_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)

        layout.setSpacing(6)

        # Steps
        self.steps_layout = QVBoxLayout()
        self.steps_layout.setSpacing(6)  # as far apart as the click spots below
        self.add_button = QPushButton("+ Add")
        self.add_button.setFixedWidth(ADD_WIDTH)
        self.add_button.setToolTip("Add a step at the end of the list")
        self.add_button.clicked.connect(lambda: self.add_step())

        heading = QHBoxLayout()  # the name at one end and the button at the other

        heading.addWidget(self.section("Steps"))
        heading.addStretch(1)
        heading.addWidget(self.add_button)
        layout.addLayout(heading)

        # the titles of the columns of the list, in the silver of the hint of the Click tab, each over the box it is about
        self.reset_button = self.icon_button("Back to the first step: the time of the step and the count start again from the beginning", self.start_over)
        self.zero_button = self.icon_button("Every time back to 00:00", self.reset_times)
        self.step_headings, self.step_title_boxes = [], []  # the words, and what is put in the row (the words, and the button of refreshing beside two of them)

        for text, width, tip, button in (
            ("Shortcut", STEP_KEY_WIDTH, "The key this step presses: a letter, a number, an arrow (arrow-right), space, return or tab", self.reset_button),
            ("Action", STEP_ENTRY_WIDTH, "What it does when this step begins: none, Retry or Practice", None),
            ("Time", STEP_TIME_WIDTH, "How long this step lasts, as mm:ss; 00:00 keeps it until Done is pressed", self.zero_button),
        ):
            word, box = self.column_title(text, width, tip, button)

            self.step_headings.append(word)
            self.step_title_boxes.append(box)

        titles = QHBoxLayout()

        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(STEP_GAP)

        for title in self.step_title_boxes:
            titles.addWidget(title)

        titles.addStretch(1)
        layout.addLayout(titles)
        layout.addLayout(self.steps_layout)

        # Clicks: a row for each shortcut, of boxes that are each apart: what it does, its keys (pressed, they take new ones) and where it clicks (pressed,
        # it opens the popover where the spot is changed)
        self.role_boxes = []
        self.shortcut_boxes = []
        self.spot_chips = []  # the boxes of where
        self.spot_warnings = []
        self.spot_popover = SpotPopover(self)
        self.spot_popover.moved.connect(self.spot_moved)
        self.spot_popover.picking.connect(self.begin_capture)

        layout.addSpacing(SECTION_GAP)
        layout.addWidget(self.section("Actions"))

        spots = QGridLayout()

        spots.setHorizontalSpacing(8)
        spots.setVerticalSpacing(6)  # as far apart as the steps

        self.click_headings = [
            self.column_title("Action", ROLE_WIDTH, "What the shortcut does: Done, Retry or Practice")[0],
            self.column_title("Shortcut", KEYS_WIDTH, "The keys that fire it: press the box, then the keys you want")[0],
            self.column_title("Position", WHERE_WIDTH, "Where it clicks: press the box to change it")[0],
        ]

        for column, title in enumerate(self.click_headings):
            spots.addWidget(title, 0, column)

        for index, role in enumerate(SHORTCUT_ROLES):
            role_box = QLabel(role)
            shortcut_box = ShortcutBox()
            chip = QPushButton()
            warning = QLabel()

            role_box.setStyleSheet(BOX_STYLE)
            role_box.setFixedWidth(ROLE_WIDTH)
            role_box.setFixedHeight(chip.sizeHint().height())
            role_box.setToolTip(SHORTCUT_ABOUT[index])
            shortcut_box.recorded.connect(lambda binding, index=index: self.shortcut_recorded(index, binding))
            chip.setFixedWidth(WHERE_WIDTH)
            chip.clicked.connect(lambda _checked=False, index=index: self.open_spot(index))
            warning.setStyleSheet(SPOT_WARNING_STYLE)
            warning.setVisible(False)  # there only when a step needs the spot and it is not set

            for column, box in enumerate((role_box, shortcut_box, chip)):
                spots.addWidget(box, index * 2 + 1, column)

            spots.addWidget(warning, index * 2 + 2, 1, 1, 2)
            self.role_boxes.append(role_box)
            self.shortcut_boxes.append(shortcut_box)
            self.spot_chips.append(chip)
            self.spot_warnings.append(warning)

        spots.setColumnStretch(3, 1)
        layout.addLayout(spots)

        # the rest
        self.count_check = QCheckBox("Count")
        self.count_check.setIcon(self.style().standardIcon(QStyle.SP_MediaVolume))  # a speaker: it says the count aloud
        self.count_check.setToolTip("Say aloud how many times the right arrow has been pressed")
        self.count_check.toggled.connect(self.count_toggled)
        self.keys_camera_check = self.make_camera_check()

        self.keys_button = QPushButton(START_KEYS_TEXT)

        self.keys_button.setStyleSheet(START_STYLE)
        self.keys_button.setFixedHeight(BUTTON_HEIGHT)
        self.keys_button.clicked.connect(self.start_keys_clicked)
        layout.addSpacing(SECTION_GAP)
        layout.addLayout(row(QLabel("Extensions"), self.count_check, *([self.keys_camera_check] if self.mode == "mac" else []), spacing=12))  # as on the Click tab
        layout.addSpacing(BLOCK_GAP)
        layout.addStretch(1)  # a taller window gives its space to this gap: the buttons stay at the foot
        layout.addWidget(self.keys_button)

        self.set_rows(DEFAULT_ROWS)

        return page

    def column_title(self, text, width, tip, button=None):
        """The title of a column: small and silver (the colour of the hint of the Click tab), as wide as the box it is over. Returns the words and what
        goes in the row: the same, or, with a `button`, a box as wide as the column with the words and the button beside them."""
        label = caption(text)

        label.setToolTip(tip)

        if button is None:
            label.setFixedWidth(width)

            return label, label

        box = QWidget()
        inside = QHBoxLayout(box)

        box.setFixedWidth(width)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(2)
        inside.addWidget(label)
        inside.addWidget(button)
        inside.addStretch(1)

        return label, box

    def icon_button(self, tip, callback):
        """A little flat button with the arrow of refreshing, in the silver of the titles (a glyph, so it is the same on every system: the icon a style
        would give is another picture on each, and coloured)."""
        button = QToolButton()

        button.setText("\u21bb")
        button.setStyleSheet(ICON_BUTTON_STYLE)
        button.setFixedSize(ICON_BUTTON, ICON_BUTTON)
        button.setAutoRaise(True)
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(tip)
        button.clicked.connect(lambda _checked=False: callback())

        return button

    def section(self, text):
        label = QLabel(text)

        label.setStyleSheet(SECTION_STYLE)

        return label

    def make_camera_check(self):
        check = QCheckBox("Camera")

        check.setIcon(self.style().standardIcon(QStyle.SP_MediaVolume))
        check.setToolTip("Sound when the camera turns on")
        check.setChecked(self.camera_kept)
        check.toggled.connect(self.camera_toggled)

        return check

    # ----- the spots

    def shortcut_names(self):
        """The keys of the three shortcuts as they are now, written for this system (Opt+/ on a Mac, Alt+/ on Windows)."""
        return [binding.text(MAC) for binding in self.shortcut_bindings]

    def refresh_spots(self):
        """The row of each spot says what it does, its keys and where it is; the warning under it says when a step needs it and it is not set.
        Everything that names the keys follows them, since the person can change them."""
        rows = [step_row.values() for step_row in self.step_rows]
        missing = dict(missing_spots(rows, self.shortcut_positions))
        names = self.shortcut_names()

        for index, (chip, warning) in enumerate(zip(self.spot_chips, self.spot_warnings)):
            chip.setText(position_text(self.shortcut_positions[index]))
            chip.setToolTip(f"{names[index]}: {SHORTCUT_ABOUT[index]} (press to change where)")
            self.shortcut_boxes[index].show_keys(names[index], f"{SHORTCUT_ROLES[index]}: click, then press the keys you want (Esc leaves it as it is)")
            warning.setText(warning_text(missing[index]) if index in missing else "")
            warning.setVisible(index in missing)

        for step_row in self.step_rows:
            step_row.set_names(names)

        QTimer.singleShot(0, self.fit)  # a warning that comes or goes changes the height of the list

    def shortcut_recorded(self, index, binding):
        """The person pressed keys in the box of a shortcut: they are its keys now, unless they will not do (and then the box says why)."""
        error = binding_error(binding, self.shortcut_bindings, index, MAC)

        if error:
            self.shortcut_boxes[index].refuse(error)

            return

        self.shortcut_bindings[index] = binding

        self.shortcut_boxes[index].finish()
        self.changed()

    def open_spot(self, index):
        if self.cancel is not None:
            return

        rows = [step_row.values() for step_row in self.step_rows]

        self.spot_popover.open_for(
            index, self.shortcut_names()[index], SHORTCUT_ABOUT[index], self.shortcut_positions[index], spot_users(rows, index), self.spot_chips[index],
        )

    def spot_moved(self, position):
        """The popover typed or cleared the spot of the shortcut it is open for."""
        self.shortcut_positions[self.spot_popover.index] = position

        self.refresh_spots()

    # ----- the list of steps

    def set_rows(self, rows):
        """Replace the list with `rows`, each (key, entry, time)."""
        for step_row in self.step_rows:
            self.steps_layout.removeWidget(step_row)
            step_row.hide()  # at once: it is deleted on a later turn, and until then it would still be drawn where it was
            step_row.deleteLater()

        self.step_rows = []

        for key, entry, clock in rows:
            self.add_step((key, entry, clock), bulk=True)

        self.refresh_steps()
        self.changed()

    def add_step(self, values=None, resize=True, bulk=False):
        """Add a step at the end of the list (the next number as its key, when no row is given). `bulk`: more are coming, say nothing yet."""
        if len(self.step_rows) >= MAX_STEPS:
            return

        if values is None:
            values = (str(len(self.step_rows) + 1) if len(self.step_rows) < 9 else "a", None, DEFAULT_TIMER)

        step_row = StepRow(*values, self.shortcut_names())

        step_row.changed.connect(self.changed)
        step_row.removed.connect(self.remove_step)
        step_row.dragged.connect(self.move_step)
        self.step_rows.append(step_row)
        self.steps_layout.addWidget(step_row)

        if not bulk:
            self.refresh_steps(resize)
            self.changed()

    def remove_step(self, step_row):
        if len(self.step_rows) <= 1 or step_row not in self.step_rows:
            return

        self.step_rows.remove(step_row)
        self.steps_layout.removeWidget(step_row)
        step_row.hide()
        step_row.deleteLater()
        self.refresh_steps()
        self.start_over()  # the steps are not the ones they were: everything begins again from the first
        self.changed()

    def mark_step(self, index):
        """The engine says which step is under way (0 is the first): while the keys run it is the step of the orange key, the one that moves on when its
        time is up, then the next, and from the first again after the last. A word that comes after they stopped is late and not taken: where the run
        was is what the cycle of the run said at the stop."""
        if self.cancel is not None and index is not None:
            self.current_step = index

        self.apply_marks()

    def apply_marks(self):
        """The orange is on the step under way, which is always one of the steps of the list: before anything runs the first, and after a run where it
        stopped."""
        if self.current_step >= len(self.step_rows):
            self.current_step = 0

        for position, step_row in enumerate(self.step_rows):
            step_row.set_active(position == self.current_step)

    def start_over(self):
        """Back to the first step, with the count from one and the time of the step from 0 s: what the arrow of refreshing at Shortcut does, and what a
        step moved or taken out does too, since the list is not the one the run was in. What is typed stays."""
        self.spoken.restart()

        if self.cancel is None:  # nothing runs: nothing counts either, and the next run begins at the first step
            self.current_step = 0

            self.apply_marks()
            self.save_state()
        else:  # the keys run: the run starts over where it is, and tells the window which step it is on
            self.refresh_requested.set()

    def reset_times(self):
        """Every time back to 00:00 (the list cannot be edited while the keys run, and then this is off)."""
        for step_row in self.step_rows:
            step_row.time.setText("00:00")

    def move_step(self, step_row, y):
        """The grip of `step_row` is held with the pointer at `y` on the screen: the row goes where the pointer is, between the rows it has passed."""
        if step_row not in self.step_rows:
            return

        others = [other for other in self.step_rows if other is not step_row]
        place = sum(1 for other in others if other.mapToGlobal(other.rect().center()).y() < y)

        if place == self.step_rows.index(step_row):
            return

        self.step_rows.remove(step_row)
        self.step_rows.insert(place, step_row)
        self.steps_layout.removeWidget(step_row)
        self.steps_layout.insertWidget(place, step_row)
        self.steps_layout.activate()  # the rows take their new places now: the next move is measured from them
        self.start_over()  # the order is another: everything begins again from the first step, the one on top now
        self.changed()  # the order is what the spots say ("step 1 uses it") and what is kept

    def refresh_steps(self, resize=True, enabled=None):
        """Allow only what the length of the list and the run allow.

        `enabled` is given by whoever turns the inputs on or off (the run is not marked as begun or ended yet then).
        """
        running = (self.cancel is not None) if enabled is None else not enabled

        for step_row in self.step_rows:
            step_row.set_inputs_enabled(not running, len(self.step_rows) > 1)

        self.add_button.setEnabled(not running and len(self.step_rows) < MAX_STEPS)
        self.apply_marks()  # a row that was added or taken out may be the one on top

        if resize:
            QTimer.singleShot(0, self.fit)  # not now: the layout has not taken the row into its size yet

    def fit(self):
        """Make the window the size its content wants, the layouts (those of the tabs not in view too) being told to count again first."""
        self.tabs.updateGeometry()

        for index in range(self.tabs.count()):
            self.tabs.widget(index).layout().invalidate()

        self.layout().invalidate()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)  # the layouts count again what changed, now and not on the next turn
        self.adjustSize()

    def current_steps(self):
        """The list as Steps, for the engine. Only after keys_blocker said there is nothing wrong with it."""
        return [Step(parse_key(key), entry, parse_clock(clock)) for key, entry, clock in (step_row.values() for step_row in self.step_rows)]

    # ----- what is allowed now

    def changed(self, *_):
        self.refresh_start()
        self.refresh_keys_start()

        if hasattr(self, "spot_chips"):
            self.refresh_spots()

    def mode_changed(self, mode):
        self.time_field.setText(DEFAULT_TEXT[mode])
        self.hint_label.setText(HINT_TEXT[mode])
        self.refresh_start()

    def start_blocker(self):
        """Why Start is not available right now, or None."""
        if self.problem:
            return self.problem

        if self.position is None:
            return "Save position first"

        try:
            parse_interval(self.time_field.text(), self.mode_control.currentIndex())
            parse_first_clicks(self.first_clicks_field.text())
        except ValueError as error:
            return str(error)

        return None

    def refresh_start(self):
        if self.cancel is not None:
            return  # Start is the Cancel button right now

        blocker = self.start_blocker()

        self.start_button.setEnabled(blocker is None)
        self.start_button.setToolTip(blocker or "")

    def keys_blocker(self):
        """Why Start keys is not available right now, or None."""
        if self.problem:
            return self.problem

        for name, parse, edit in (
            *[(f"Step {number} {part}", parse, field_of(step_row))
              for number, step_row in enumerate(self.step_rows, 1) for part, parse, field_of in (("key", parse_key, lambda r: r.key), ("time", parse_clock, lambda r: r.time))],
        ):
            try:
                parse(edit.text())
            except ValueError as error:
                return f"{name}: {error}"

        return None

    def refresh_keys_start(self):
        if self.cancel is not None:
            return  # Start keys is the Cancel button right now

        blocker = self.keys_blocker()

        self.keys_button.setEnabled(blocker is None)
        self.keys_button.setToolTip(blocker or "")

    def count_toggled(self, on):
        self.count_on = on

        if not on:
            self.stop_speaking()

    def set_inputs_enabled(self, enabled):
        for control in (
            self.mode_control, self.time_field, *self.click_buttons, self.first_clicks_field, self.click_check, self.save_button,
            *self.spot_chips, *self.shortcut_boxes,
            self.count_check, self.zero_button, self.tabs.tabBar(),
        ):
            control.setEnabled(enabled)

        self.refresh_steps(False, enabled)

    # ----- saved state

    def collect_state(self):
        """Everything worth keeping for the next run of the app, as the screen has it now."""
        listed = lambda position: list(position) if position is not None else None

        return {
            "tab": self.tabs.currentIndex(),
            "camera": self.camera_kept,
            "click": {
                "mode": self.mode_control.currentIndex(),
                "time": self.time_field.text(),
                "type": self.click_group.checkedId(),
                "first_clicks": self.first_clicks_field.text(),
                "position": listed(self.position),
                "sound": self.click_check.isChecked(),
            },
            "keys": {
                "steps": state_from_rows([step_row.values() for step_row in self.step_rows]),
                "positions": [listed(position) for position in self.shortcut_positions],
                "shortcuts": state_from_bindings(self.shortcut_bindings),
                "current_step": self.current_step,
                "count": self.count_check.isChecked(),
            },
            "count": self.spoken.snapshot(),
        }

    def apply_state(self, saved):
        """Puts back what was kept. Whatever is missing, or does not make sense, stays as on a first run."""
        saved = saved if isinstance(saved, dict) else {}
        click = saved.get("click") if isinstance(saved.get("click"), dict) else {}
        keyboard = saved.get("keys") if isinstance(saved.get("keys"), dict) else {}

        def valid(text, default, parse, *more):
            """The text when the field would accept it, else what the field says on a first run."""
            text = as_text(text, default)

            try:
                parse(text, *more)
            except ValueError:
                return default

            return text

        mode = as_int(click.get("mode"), TIMER, ALWAYS, TIMER)

        self.mode_control.blockSignals(True)  # its change would put the default time over the saved one
        self.mode_control.setCurrentIndex(mode)
        self.mode_control.blockSignals(False)
        self.hint_label.setText(HINT_TEXT[mode])
        self.time_field.setText(valid(click.get("time"), DEFAULT_TEXT[mode], parse_interval, mode))
        self.click_buttons[as_int(click.get("type"), 0, 1, 0)].setChecked(True)
        self.first_clicks_field.setText(valid(click.get("first_clicks"), DEFAULT_FIRST_CLICKS, parse_first_clicks))
        self.click_check.setChecked(as_bool(click.get("sound"), False))

        position = as_position(click.get("position"))

        if position is not None:
            self.position = position

            self.save_button.setText(save_title(*position))

        self.camera_kept = as_bool(saved.get("camera"), True)

        for check in (self.camera_check, self.keys_camera_check):
            check.blockSignals(True)
            check.setChecked(self.camera_kept)
            check.blockSignals(False)


        self.shortcut_bindings = bindings_from_state(keyboard.get("shortcuts"))  # (the file of an older version has none: the three of a first run)

        positions = keyboard.get("positions") if isinstance(keyboard.get("positions"), list) else []

        for index in range(len(SHORTCUTS)):
            position = as_position(positions[index]) if index < len(positions) else None

            if position is not None:
                self.shortcut_positions[index] = position

        rows = rows_from_state(keyboard)  # also reads a file of the first version, with its four numbers and times (its "then" key is no longer read)

        self.set_rows(rows)
        self.refresh_spots()  # the names of the shortcuts are those that were kept
        self.current_step = as_int(keyboard.get("current_step"), 0, len(rows) - 1, 0)  # the step the last run stopped on (the first when there is none, or it is gone)

        self.apply_marks()

        self.count_check.setChecked(as_bool(keyboard.get("count"), False))
        self.count_on = self.count_check.isChecked()
        self.spoken.restore(saved.get("count"))
        self.tabs.setCurrentIndex(as_int(saved.get("tab"), TAB_CLICK, TAB_KEYBOARD, TAB_CLICK))

    def save_state(self):
        """Writes what is kept for the next run, when it is not what the file holds. Called often, so it costs nothing."""
        state = self.collect_state()
        text = json.dumps(state, sort_keys=True)

        if text == self.saved_text:
            return

        try:
            write_state(self.state_file, state)
        except OSError:
            traceback.print_exc()  # the next call tries again

            return

        self.saved_text = text

    def camera_toggled(self, on):
        """Both tabs show the Camera setting, and it is one setting: the two boxes always agree."""
        self.camera_kept = on

        for check in (self.camera_check, self.keys_camera_check):
            check.blockSignals(True)
            check.setChecked(on)
            check.blockSignals(False)

        self.sync_camera_watch()

    def sync_camera_watch(self):
        """Looks at the camera only while the keys or the clicks run, and only when the Camera setting is on."""
        watching = self.mode == "mac" and self.cancel is not None and self.camera_kept

        if watching and not self.camera_timer.isActive():
            self.camera_was_on = self.system.camera_in_use()

            self.camera_timer.start(CAMERA_CHECK_MS)
        elif not watching:
            self.camera_timer.stop()

    def poll_camera(self):
        on = self.system.camera_in_use()

        if on and not self.camera_was_on:
            self.system.camera_sound()

        self.camera_was_on = on

    def show_problem(self, text):
        self.problem = text

        self.note.setText(text)
        self.note.setVisible(bool(text))
        self.refresh_start()
        self.refresh_keys_start()
        QTimer.singleShot(0, self.fit)

    def poll_permission(self):
        """A Mac: the window opens to its work the moment the person allows Accessibility."""
        if permitted(self.mode):
            self.permission_timer.stop()
            self.show_problem(None)

    def allowed(self):
        """False when the permission was turned off while the app is open: macOS explains and offers the settings, and this window says so."""
        if permitted(self.mode, prompt=True):
            return True

        self.show_problem(accessibility_text())
        self.permission_timer.start(PERMISSION_CHECK_MS)

        return False

    def keep_awake(self, reason):
        """A Mac slows down an app that is in the background: not while it presses keys or clicks."""
        keep = getattr(self.system, "keep_awake", None)

        if keep is not None:
            keep(reason)

    def let_sleep(self):
        let = getattr(self.system, "let_sleep", None)

        if let is not None:
            let()

    def step_aside(self):
        """Out of the way of the keys, which go to the app that comes to the front."""
        hide = getattr(self.system, "hide_app", None)

        if hide is not None:
            hide()
        else:
            self.showMinimized()

    def stop_speaking(self):
        if self.system is not None:
            self.system.stop_speaking()
        elif self.sounds is not None:
            self.sounds.stop()

    def closeEvent(self, event):
        if self.cancel is not None:
            self.cancel.set()

        self.save_state()

        if self.system is not None and hasattr(self.system, "close"):
            self.system.close()

        event.accept()

    # ----- saving a position

    def begin_capture(self, shortcut):
        """Waits for the next click on the screen and saves where it was: the spot of the clicks (None), or of a shortcut."""
        self.capture_target = shortcut
        self.capturing = True

        self.capture_seen_up = False
        self.capture_escape_was_down = self.system.escape_down()
        self.showMinimized()  # out of the way, so the spot to click is in view
        self.capture_timer.start(CAPTURE_POLL_MS)

    def save_picked(self, x, y):
        if self.capture_target is None:
            self.position = (x, y)

            self.save_button.setText(save_title(x, y))
            self.refresh_start()
        else:
            self.shortcut_positions[self.capture_target] = (x, y)

            self.refresh_spots()

        self.end_capture()

    def poll_capture(self):
        escape_down = self.system.escape_down()

        if escape_down and not self.capture_escape_was_down:
            self.end_capture()

            return

        self.capture_escape_was_down = escape_down

        x, y, down = self.system.pointer()

        if not down:
            self.capture_seen_up = True
        elif self.capture_seen_up:
            self.save_picked(x, y)

    def end_capture(self):
        self.capturing = False

        self.capture_timer.stop()

        self.open_window()

    def open_window(self):
        show = getattr(self.system, "show_app", None)

        if show is not None:
            show()

        self.showNormal()
        self.raise_()
        self.activateWindow()

    # ----- the runs

    def guarded(self, cancel, target, *arguments):
        """Runs `target` in a thread of its own; if it fails the run is stopped, and the window shows it is over."""
        try:
            target(*arguments)
        except Exception:
            traceback.print_exc()

            cancel.set()

    def watch_escape(self, cancel):
        """Stops the run on a fresh Esc press. Runs in its own thread so it works from any app."""
        was_down = self.system.escape_down()

        while not cancel.wait(0.01):
            down = self.system.escape_down()

            if down and not was_down:
                cancel.set()

                return

            was_down = down

    def check_stopped(self):
        if self.cancel is not None and self.cancel.is_set():  # the Esc watcher thread stopped it, or the run failed
            self.finish()

    def start_clicked(self):
        self.setFocus()

        if self.cancel is not None:
            self.finish()
        else:
            self.begin()

    def begin(self):
        if self.capturing or self.start_blocker() is not None or not self.allowed():
            return

        mode = self.mode_control.currentIndex()
        interval = parse_interval(self.time_field.text(), mode)
        clicks = self.click_group.checkedId() + 1
        first_clicks = parse_first_clicks(self.first_clicks_field.text())

        self.set_inputs_enabled(False)
        self.cancel = cancel = threading.Event()
        self.keep_awake("Auto clicking")
        self.sync_camera_watch()
        self.start_button.setText(CANCEL_TEXT)
        self.start_button.setStyleSheet(CANCEL_STYLE)
        self.start_button.setEnabled(True)
        self.start_button.setToolTip("")
        threading.Thread(target=self.guarded, args=(cancel, self.run_clicks, interval, self.position, clicks, first_clicks, cancel), daemon=True).start()
        threading.Thread(target=self.watch_escape, args=(cancel,), daemon=True).start()

    def click(self, position, clicks, gap):
        self.system.click(*position, clicks, gap)

        if self.click_sound_on:
            self.system.ping()

    def run_clicks(self, interval, position, clicks, first_clicks, cancel):
        gap = min(0.02, interval / 4)

        # The first clicks come as Start is pressed, FIRST_CLICKS_GAP apart; the timer counts on from the last one.
        for number in range(first_clicks):
            if cancel.wait(FIRST_CLICKS_GAP) if number else cancel.is_set():
                return

            self.click(position, clicks, gap)

        deadline = time.time() + interval

        while wait_until(deadline, cancel):
            self.click(position, clicks, gap)

            deadline = next_deadline(deadline, interval, time.time())

    def start_keys_clicked(self):
        self.setFocus()

        if self.cancel is not None:
            self.finish()
        else:
            self.begin_keys()

    def begin_keys(self):
        if self.capturing or self.keys_blocker() is not None or not self.allowed():
            return

        steps = self.current_steps()

        self.apply_marks()  # (a step that is no longer there is the first)

        self.cycle = cycle = KeyCycle(
            steps, parse_delays(self.press_delays), parse_key(DEFAULT_THEN), parse_delays(self.then_delays),  # the other key is the right arrow
            self.current_step,
        )  # it begins at the step of the orange key, where the last run stopped (the first one, the first time), and its time counts from 0 s
        phases = Phases(steps)

        self.set_inputs_enabled(False)
        self.refresh_requested.clear()

        self.cancel = cancel = threading.Event()
        self.window_hidden = True
        self.keep_awake("Pressing keys")
        self.sync_camera_watch()
        self.mark_step(self.current_step)

        self.keys_button.setText(CANCEL_TEXT)
        self.keys_button.setStyleSheet(CANCEL_STYLE)
        self.keys_button.setEnabled(True)
        self.keys_button.setToolTip("")
        self.step_aside()  # the keys go to the app that comes to the front, not to this one

        keys = KeysEngine(
            self.system, cycle, list(self.shortcut_positions), phases, self.spoken, self.refresh_requested, lambda: self.count_on, bindings=list(self.shortcut_bindings),
        )

        threading.Thread(target=self.guarded, args=(cancel, keys.run, cancel), daemon=True).start()
        threading.Thread(target=self.watch_escape, args=(cancel,), daemon=True).start()

    def finish(self):
        if self.cancel is not None:
            self.cancel.set()

            self.cancel = None

        if self.cycle is not None:  # where the run of the keys was is where the next begins
            self.current_step = self.cycle.index
            self.cycle = None

        self.apply_marks()
        self.stop_speaking()
        self.let_sleep()
        self.sync_camera_watch()
        self.save_state()
        self.start_button.setText(START_TEXT)
        self.start_button.setStyleSheet(START_STYLE)
        self.keys_button.setText(START_KEYS_TEXT)
        self.keys_button.setStyleSheet(START_STYLE)
        self.set_inputs_enabled(True)
        self.refresh_start()
        self.refresh_keys_start()

        if self.window_hidden:
            self.window_hidden = False

            self.open_window()


def main():
    if "--check" in sys.argv:
        return run_check()

    app = QApplication(sys.argv)

    app.setApplicationName(APP_TITLE)

    apply_theme(app)
    app.setWindowIcon(app_icons())

    try:
        window = Window(make_sounds(input_mode()))
    except Exception as error:  # no X server to talk to, or an X server with no XTEST
        QMessageBox.critical(None, APP_TITLE, f"{APP_TITLE} cannot start: {error}")

        return 1

    app.aboutToQuit.connect(window.save_state)
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
