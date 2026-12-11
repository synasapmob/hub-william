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
    QStyle, QStyleOptionFrame, QTabBar, QTabWidget, QToolButton, QToolTip, QVBoxLayout, QWidget,
)

from app_state import as_bool, as_int, as_position, as_text, load_state, state_path, write_state
from click_timing import (
    ALWAYS, DEFAULT_FIRST_CLICKS, DEFAULT_TEXT, FIRST_CLICKS_GAP, HINT_TEXT, TIMER, next_deadline, parse_first_clicks,
    parse_interval, save_title, wait_until,
)
from engine import START_DELAY, InputUnavailable, PointerEngine
from key_sequence import (
    ADVANCE, DEFAULT_BINDINGS, DEFAULT_POINTER_ROWS, ENTRY_CHOICES, MAX_STEPS, MODIFIER_LABELS, MODIFIERS, OPTION_COUNT, SAY_EVERY, SHORTCUT_ABOUT,
    PRACTICE, RETRY, SHORTCUT_KEY_NAMES, SHORTCUT_ROLES, SHORTCUTS, STEP_DELAYS, Binding, SpokenCount, Step, StepCycle, StepPhases, binding_error, bindings_from_state, missing_spots, parse_delays,
    parse_option, parse_times, pointer_rows_from_state, position_text, smart_rows_from_state, spot_users, state_from_bindings, state_from_pointer_rows,
    state_from_smart_rows, warning_text,
)
from question_bank import load_bank

WINDOWS = sys.platform == "win32"
MAC = sys.platform == "darwin"

APP_TITLE = "Auto GPLX"
START_TEXT = "Start Auto"  # each tab has one: the clicks start from the Click tab and the pointer from the Pointer tab
CANCEL_TEXT = "Cancel (ESC)"
SAVE_TEXT = "Save position"
TAB_CLICK, TAB_POINTER, TAB_SMART = 0, 1, 2
WIDTH = 460
ROLE_WIDTH, KEYS_WIDTH, WHERE_WIDTH, COORDINATE_WIDTH = 88, 104, 128, 72  # the boxes of a row of Clicks, each apart: what it does, its keys, where
SPOT_WARNING_STYLE = "color: #b45309; font-size: 11px;"
NO_BANK_TIP = "This copy has no bank of questions"
BETA_STYLE = "QLabel { background: #fef3c7; color: #b45309; border: 1px solid #fcd34d; border-radius: 7px; padding: 0px 5px; font-size: 10px; font-weight: bold; }"  # the badge on a tab that is still being tested
BETA_TIP = "Beta: this tab is still being tested, and it may click a wrong answer"
SECTION_STYLE = "font-weight: bold;"
MARGIN_TOP, MARGIN_SIDE, MARGIN_BOTTOM = 28, 24, 22  # between the window and what is in it
SECTION_GAP = 18  # between the sections of a tab (Steps, Click spots, Delays)
BLOCK_GAP = 26  # the least space between the form of a tab and its buttons; a taller window gives them more
ICON_SIZE = 56
OPTION_WIDTH, STEP_REMOVE_WIDTH = 84, 28  # a row of the Pointer tab: the option and the x
ADD_WIDTH = 72  # the + Add button, at the right end of the heading of the steps
ENTRY_WIDTH, TIMES_WIDTH, ROW_GAP = 84, 78, 5  # the boxes both tabs have in a row, and the space between the boxes of a row (the steps are not moved: no grip)
PROGRESS_MS = 200  # how often a tab of steps looks at how many presses or clicks the step under way has made, while it runs
PROGRESS_STYLE = "QLabel { color: gray; }"  # the presses made so far: in the silver of the titles, so it is told from what the person types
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
ACTIVE_OPTION_STYLE = "QLineEdit, QLineEdit:disabled { color: #ea6a00; }"  # the option of the step under way: orange, also while the list cannot be edited


def delays_in_words(text):
    """The delays of a list as the person reads them: "1.3, 1.6 or 1.9 s"."""
    delays = [f"{delay:g}" for delay in parse_delays(text)]

    return (", ".join(delays[:-1]) + " or " if len(delays) > 1 else "") + delays[-1] + " s"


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


def open_permission_settings(mode):
    """A Mac: open the page of System Settings where Accessibility is turned on (macOS explains only once, and a person who closed that has to find it)."""
    if mode == "mac":
        from mac_system import open_accessibility_settings

        open_accessibility_settings()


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

    bank = load_bank()

    print(f"Smart Pointer: {len(bank)} questions in the bank" if bank is not None else "Smart Pointer: off, this copy has no bank of questions")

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
    picking = Signal(object)  # Pick on screen was pressed, for what the popover is open for (see `index`)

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
        """`index` is what the spot belongs to, given back with what is typed or picked: the number of a shortcut. `users`: who uses it in words, or None
        when nobody is to be named."""
        self.index = index

        self.title.setText(name)
        self.about.setText(about)
        self.users.setText(f"Used by: {users}")
        self.users.setVisible(users is not None)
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


class TimesBox(QLineEdit):
    """The Times of a step, in one box: the presses or clicks made so far, in silver and in front (`0 /`, which counts up by itself and is not typed),
    and then the number to make, which is. The silver part is a label over the box, and the typed text begins after it, a space after the slash, which is the
    space there is between the number and the slash too: the three are the same distance apart whatever the number."""

    def __init__(self, text, width):
        super().__init__(text)

        self.setFixedWidth(width)

        self.made = QLabel(self)

        self.made.setStyleSheet(PROGRESS_STYLE)
        self.made.setAttribute(Qt.WA_TransparentForMouseEvents)  # a click on it is a click on the box
        self.set_made(0)

    def set_made(self, made):
        """The step has made `made` clicks."""
        self.made.setText(f"{made} /")
        self.made.adjustSize()
        self.place()

    def place(self):
        """The silver part where typed text would begin, and the typed text after it."""
        option = QStyleOptionFrame()

        self.initStyleOption(option)

        left = self.style().subElementRect(QStyle.SE_LineEditContents, option, self).left() + 2  # (where the text of a field begins: its frame and its margin)

        self.made.move(left, (self.height() - self.made.height()) // 2)
        self.setTextMargins(self.made.width() + self.made.fontMetrics().horizontalAdvance(" "), 0, 0, 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)

        self.place()


class RowBase(QWidget):
    """What a row of the list of steps has: what it does when it begins, how many times it clicks (the box of Times) and the x that removes it.
    The rest (what the step clicks) is for the row of the tab to say, which calls `set_names` when it is built. The steps are not moved: no grip."""

    changed = Signal()  # something in the row was edited
    removed = Signal(object)  # the x was pressed: this row
    does = ""  # what a step of this tab does each time, in the tooltip of its Times: "clicks its option"

    def __init__(self, entry, times):
        super().__init__()

        self.entry = QComboBox()
        self.entry.addItems(["none"] + [SHORTCUT_ROLES[index] for index in ENTRY_CHOICES if index is not None])  # by what each does, not by its keys
        self.entry.setFixedWidth(ENTRY_WIDTH)
        self.entry.setCurrentIndex(ENTRY_CHOICES.index(entry) if entry in ENTRY_CHOICES else 0)
        self.times = TimesBox(times, TIMES_WIDTH)  # the number to make, which is typed, after the presses made so far, which are not
        self.made = self.times.made
        self.cell = self.times  # the box of the row
        self.remove = QPushButton("x")
        self.remove.setFixedWidth(STEP_REMOVE_WIDTH)
        self.remove.setToolTip("Remove this step")
        self.remove.clicked.connect(lambda: self.removed.emit(self))
        self.times.textChanged.connect(lambda *_: self.changed.emit())
        self.entry.currentIndexChanged.connect(lambda *_: self.changed.emit())

    def line(self, widgets):
        """Put the boxes of the row side by side."""
        box = QHBoxLayout(self)

        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(ROW_GAP)

        for widget in widgets:
            box.addWidget(widget)

        box.addStretch(1)

    def inputs(self):
        """What is typed or chosen in the row, which is off while the keys run."""
        return (self.entry, self.times)

    def set_number(self, number):
        """The place of the row in the list (1 is the first): a row says it only when it shows it."""

    def set_names(self, names):
        """The tooltips say which keys each thing is, as they are now: the person can change them, and how long it waits (the delays are the same for every wait)."""
        wait = delays_in_words(STEP_DELAYS)

        self.entry.setToolTip(
            f"What it does ({wait} after this step begins, picked at random: {', '.join(f'{SHORTCUT_ROLES[index]}: {names[index]}' for index in ENTRY_CHOICES if index is not None)})"
        )
        self.made.setToolTip("How many times this step has done it so far")
        self.times.setToolTip(
            f"How many times this step {self.does}. After the last, {wait} later, picked at random, {SHORTCUT_ROLES[0]} runs ({names[0]}) and the next step begins; "
            f"0 keeps it until you press {names[0]}"
        )

    def set_made(self, made):
        """The step has made `made` presses or clicks: it is said in silver, in the box and before the number to make (`0 / 100`)."""
        self.times.set_made(made)

    def set_inputs_enabled(self, enabled, several):
        """`several`: there is more than one step, so one can be removed."""
        for widget in self.inputs():
            widget.setEnabled(enabled)

        self.remove.setEnabled(enabled and several)


class PointerRow(RowBase):
    """One row of the list of steps of the Pointer tab: the option it clicks (the answer that begins with its number and a dash), what it does when it
    begins, how many times it clicks it and the x."""

    does = "clicks its option"

    def __init__(self, option, entry, times, names=None):
        super().__init__(entry, times)

        self.option = field(option, OPTION_WIDTH)
        self.option.setToolTip(f"The answer this step clicks, wherever it is on the screen: the one that begins with this number and a dash (1 to {OPTION_COUNT})")
        self.option.textChanged.connect(lambda *_: self.changed.emit())
        self.set_names(names or SHORTCUT_NAMES)
        self.line((self.option, self.entry, self.times, self.remove))

    def inputs(self):
        return (self.option, self.entry, self.times)

    def set_active(self, active):
        """The step under way, the one that moves on when its clicks are made: its option is in orange, and nothing else of the row changes."""
        self.option.setStyleSheet(ACTIVE_OPTION_STYLE if active else "")

    def values(self):
        """(option, entry, times): the option and the number of times as typed, the entry as an index of SHORTCUTS or None."""
        return self.option.text(), ENTRY_CHOICES[self.entry.currentIndex()], self.times.text()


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


def column_title(text, width, tip, button=None):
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


def icon_button(tip, callback):
    """A little flat button with the arrow of refreshing, in the silver of the titles (a glyph, so it is the same on every system: the icon a style
    would give is another picture on each, and coloured)."""
    button = QToolButton()

    button.setText("↻")
    button.setStyleSheet(ICON_BUTTON_STYLE)
    button.setFixedSize(ICON_BUTTON, ICON_BUTTON)
    button.setAutoRaise(True)
    button.setCursor(Qt.PointingHandCursor)
    button.setToolTip(tip)
    button.clicked.connect(lambda _checked=False: callback())

    return button


def section(text):
    label = QLabel(text)

    label.setStyleSheet(SECTION_STYLE)

    return label


class StepsTab(QWidget):
    """A tab with a list of steps that run one after another, and the three actions that fire from them. A step clicks its option as many times as it is
    asked (the Times of its row, which says how many it has made so far); then Done runs and the next step begins, and after the last it is the first
    again. What a row of the list holds, and what a step does each time, is for the tab to say."""

    heading = ""  # the name of the list
    state_key = ""  # where the tab keeps what it keeps, in the file of settings
    running_reason = ""  # what the system is told while it runs
    count_tip = ""
    reset_tip = "Back to the first step: the count of every step and what is said aloud start again from the beginning"
    engine_class = None  # what runs it
    hidden_shortcuts = ()  # the shortcuts (indexes of SHORTCUTS) whose row of Actions this tab does not show: it has no use for them
    add_button = None  # the button that adds a step, when the tab has a list of them

    def __init__(self, owner):
        super().__init__()

        self.owner = owner  # the window
        self.step_rows = []  # the list of steps, a row each
        self.shortcut_positions = [None] * len(SHORTCUTS)  # where each shortcut clicks
        self.shortcut_bindings = list(DEFAULT_BINDINGS)  # the keys of each: the person may change them
        self.press_delays = STEP_DELAYS  # every wait of the tab is one of these, at random: before an action, between presses and arrows, before Done (not shown or kept)
        self.phases = None  # what fires by itself, while the run goes on: it knows how many presses the step under way has made
        self.progress_timer = QTimer(self)
        self.current_step = 0  # the step under way: what the engine says while it runs, and, when it stops, where it was: the next run begins there
        self.cycle = None  # the cycle of the run, while there is one: it knows where the run is
        self.count_on = False
        self.spoken = SpokenCount(SAY_EVERY)  # lives as long as the app: only a move to the first step starts it again
        self.refresh_requested = threading.Event()  # set by the arrow of refreshing while it runs; the run starts over when it sees it

        self.progress_timer.timeout.connect(self.show_progress)
        self.build()

    # ----- what a tab says of itself

    def columns(self):
        """The titles of the columns of the list: (words, width, tip, the button of refreshing beside them or None)."""
        raise NotImplementedError

    def make_row(self, values):
        raise NotImplementedError

    def new_values(self):
        """What a step added at the end holds."""
        raise NotImplementedError

    def first_rows(self):
        raise NotImplementedError

    def state_rows(self, rows):
        raise NotImplementedError

    def rows_from_state(self, state):
        raise NotImplementedError

    def rows_blocker(self):
        """Why the list cannot run, in words, or None."""
        raise NotImplementedError

    def step_code(self, value):
        """What a step clicks, from what its row holds (an option as typed): the number of the option."""
        raise NotImplementedError

    def current_steps(self):
        """The list as Steps, for the engine. Only after the blocker said there is nothing wrong with it."""
        return [Step(self.step_code(value), entry, parse_times(times)) for value, entry, times in self.rows()]

    def make_cycle(self, steps):
        return StepCycle(steps, parse_delays(self.press_delays), self.current_step)

    def make_phases(self, steps, cycle):
        """What fires by itself while the run goes on."""
        self.phases = StepPhases(cycle, waited=START_DELAY)  # (the second the app waits to step aside is part of the wait before the first action)

        return self.phases

    def bank_in_use(self):
        """The bank of questions the run reads the answers in (the Smart Pointer tab), or None."""
        return None

    def warning_words(self, steps):
        """The warning beside a spot that is not set, when the steps `steps` (numbers) need it ("" for none)."""
        return warning_text(steps)

    def users_words(self, index):
        """Who uses the spot of the shortcut `index`, in words, for its popover."""
        return spot_users(self.rows(), index)

    def make_engine(self, cycle, phases):
        return self.engine_class(
            self.owner.system, cycle, list(self.shortcut_positions), phases, self.spoken, self.refresh_requested, lambda: self.count_on,
            bindings=list(self.shortcut_bindings), bank=self.bank_in_use(),
        )

    # ----- building

    def build(self):
        layout = QVBoxLayout(self)

        layout.setSpacing(6)
        self.build_steps(layout)
        self.build_actions(layout)
        self.build_foot(layout)

        self.set_rows(self.first_rows())

    def build_steps(self, layout):
        """The list of steps: its name with the button that adds a step, the titles of its columns, and the rows."""
        self.steps_layout = QVBoxLayout()
        self.steps_layout.setSpacing(6)  # as far apart as the click spots below
        self.add_button = QPushButton("+ Add")
        self.add_button.setFixedWidth(ADD_WIDTH)
        self.add_button.setToolTip("Add a step at the end of the list")
        self.add_button.clicked.connect(lambda: self.add_step())

        heading = QHBoxLayout()  # the name at one end and the button at the other

        heading.addWidget(section(self.heading))
        heading.addStretch(1)
        heading.addWidget(self.add_button)
        layout.addLayout(heading)

        # the titles of the columns of the list, in the silver of the hint of the Click tab, each over the box it is about
        self.reset_button = icon_button(self.reset_tip, self.start_over)
        self.step_headings, self.step_title_boxes = [], []  # the words, and what is put in the row (the words, and the button of refreshing beside two of them)

        for text, width, tip, button in self.columns():
            word, box = column_title(text, width, tip, button)

            self.step_headings.append(word)
            self.step_title_boxes.append(box)

        titles = QHBoxLayout()

        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(ROW_GAP)

        for title in self.step_title_boxes:
            titles.addWidget(title)

        titles.addStretch(1)
        layout.addLayout(titles)
        layout.addLayout(self.steps_layout)

    def build_actions(self, layout):
        # Actions: a row for each shortcut, of boxes that are each apart: what it does, its keys (pressed, they take new ones) and where it clicks (pressed,
        # it opens the popover where the spot is changed)
        self.role_boxes = []
        self.shortcut_boxes = []
        self.spot_chips = []  # the boxes of where
        self.spot_warnings = []
        self.spot_popover = SpotPopover(self)
        self.spot_popover.moved.connect(self.spot_moved)
        self.spot_popover.picking.connect(self.pick_spot)

        layout.addSpacing(SECTION_GAP)
        layout.addWidget(section("Actions"))

        spots = QGridLayout()

        spots.setHorizontalSpacing(8)
        spots.setVerticalSpacing(6)  # as far apart as the steps

        self.click_headings = [
            column_title("Action", ROLE_WIDTH, "What the shortcut does: Done, Retry or Practice")[0],
            column_title("Shortcut", KEYS_WIDTH, "The keys that fire it: press the box, then the keys you want")[0],
            column_title("Position", WHERE_WIDTH, "Where it clicks: press the box to change it")[0],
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
                box.setVisible(index not in self.hidden_shortcuts)

            spots.addWidget(warning, index * 2 + 2, 1, 1, 2)
            self.role_boxes.append(role_box)
            self.shortcut_boxes.append(shortcut_box)
            self.spot_chips.append(chip)
            self.spot_warnings.append(warning)

        spots.setColumnStretch(3, 1)
        layout.addLayout(spots)

    def build_foot(self, layout):
        # the rest
        self.count_check = QCheckBox("Count")
        self.count_check.setIcon(self.style().standardIcon(QStyle.SP_MediaVolume))  # a speaker: it says the count aloud
        self.count_check.setToolTip(self.count_tip)
        self.count_check.toggled.connect(self.count_toggled)
        self.camera_check = self.owner.make_camera_check()

        self.button = QPushButton(START_TEXT)

        self.button.setStyleSheet(START_STYLE)
        self.button.setFixedHeight(BUTTON_HEIGHT)
        self.button.clicked.connect(self.start_clicked)
        layout.addSpacing(SECTION_GAP)
        layout.addLayout(row(QLabel("Extensions"), self.count_check, *([self.camera_check] if self.owner.mode == "mac" else []), spacing=12))  # as on the Click tab
        layout.addSpacing(BLOCK_GAP)
        layout.addStretch(1)  # a taller window gives its space to this gap: the buttons stay at the foot
        layout.addWidget(self.button)

    # ----- the spots

    def shortcut_names(self):
        """The keys of the three shortcuts as they are now, written for this system (Opt+/ on a Mac, Alt+/ on Windows)."""
        return [binding.text(MAC) for binding in self.shortcut_bindings]

    def rows(self):
        return [step_row.values() for step_row in self.step_rows]

    def refresh_spots(self):
        """The row of each spot says what it does, its keys and where it is; the warning under it says when a step needs it and it is not set.
        Everything that names the keys follows them, since the person can change them."""
        missing = dict(missing_spots(self.rows(), self.shortcut_positions))
        names = self.shortcut_names()

        for index, (chip, warning) in enumerate(zip(self.spot_chips, self.spot_warnings)):
            chip.setText(position_text(self.shortcut_positions[index]))
            chip.setToolTip(f"{names[index]}: {SHORTCUT_ABOUT[index]} (press to change where)")
            self.shortcut_boxes[index].show_keys(names[index], f"{SHORTCUT_ROLES[index]}: click, then press the keys you want (Esc leaves it as it is)")
            words = self.warning_words(missing[index]) if index in missing else ""

            warning.setText(words)
            warning.setVisible(bool(words))

        for step_row in self.step_rows:
            step_row.set_names(names)

        QTimer.singleShot(0, self.owner.fit)  # a warning that comes or goes changes the height of the list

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
        if self.owner.cancel is not None:
            return

        self.spot_popover.open_for(
            index, self.shortcut_names()[index], SHORTCUT_ABOUT[index], self.shortcut_positions[index], self.users_words(index), self.spot_chips[index],
        )

    def set_spot(self, target, position):
        """`position` (or None) is where the popover says the spot is, for the shortcut (its index) it is open for."""
        self.shortcut_positions[target] = position

        self.refresh_spots()

    def spot_moved(self, position):
        """The popover typed or cleared the spot of what it is open for."""
        self.set_spot(self.spot_popover.index, position)

    def pick_spot(self, target):
        """Pick on screen was pressed in the popover: the next click on the screen is where the spot is."""
        self.owner.begin_capture(lambda x, y: self.set_spot(target, (x, y)))

    # ----- the list of steps

    def set_rows(self, rows):
        """Replace the list with `rows`, each as the kind of row of the tab holds it."""
        for step_row in self.step_rows:
            self.steps_layout.removeWidget(step_row)
            step_row.hide()  # at once: it is deleted on a later turn, and until then it would still be drawn where it was
            step_row.deleteLater()

        self.step_rows = []

        for values in rows:
            self.add_step(values, bulk=True)

        self.refresh_steps()
        self.changed()

    def add_step(self, values=None, resize=True, bulk=False):
        """Add a step at the end of the list (an empty one, when no row is given). `bulk`: more are coming, say nothing yet."""
        if len(self.step_rows) >= MAX_STEPS:
            return

        step_row = self.make_row(self.new_values() if values is None else values)

        step_row.changed.connect(self.changed)
        step_row.removed.connect(self.remove_step)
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
        """The engine says which step is under way (0 is the first): while it runs it is the step of the orange mark, the one that moves on when its
        time is up, then the next, and from the first again after the last. A word that comes after they stopped is late and not taken: where the run
        was is what the cycle of the run said at the stop."""
        if self.owner.running is self and index is not None:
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
        """Back to the first step, with the count said aloud from one and the count of every step at 0: what the arrow of refreshing at the first column does,
        and what a step taken out does too, since the list is not the one the run was in. What is typed stays."""
        for step_row in self.step_rows:
            step_row.set_made(0)

        if self.phases is not None:
            self.phases.progress = (0, 0)

        self.spoken.restart()

        if self.owner.running is not self:  # nothing runs here: nothing counts either, and the next run begins at the first step
            self.current_step = 0

            self.apply_marks()
            self.owner.save_state()
        else:  # it runs: the run starts over where it is, and tells the window which step it is on
            self.refresh_requested.set()

    def refresh_steps(self, resize=True, enabled=None):
        """Allow only what the length of the list and the run allow.

        `enabled` is given by whoever turns the inputs on or off (the run is not marked as begun or ended yet then).
        """
        running = (self.owner.cancel is not None) if enabled is None else not enabled

        for number, step_row in enumerate(self.step_rows, 1):
            step_row.set_number(number)
            step_row.set_inputs_enabled(not running, len(self.step_rows) > 1)

        if self.add_button is not None:
            self.add_button.setEnabled(not running and len(self.step_rows) < MAX_STEPS)

        self.apply_marks()  # a row that was added or taken out may be the one on top

        if resize:
            QTimer.singleShot(0, self.owner.fit)  # not now: the layout has not taken the row into its size yet

    # ----- what is allowed now

    def changed(self, *_):
        self.refresh_start()
        self.refresh_spots()

    def blocker(self):
        """Why Start is not available right now, or None."""
        return self.owner.problem or self.rows_blocker()

    def refresh_start(self):
        if self.owner.cancel is not None:
            return  # Start is the Cancel button right now

        blocker = self.blocker()

        self.button.setEnabled(blocker is None)
        self.button.setToolTip(blocker or "")

    def count_toggled(self, on):
        self.count_on = on

        if not on:
            self.owner.stop_speaking()

    def set_inputs_enabled(self, enabled):
        for control in (*self.spot_chips, *self.shortcut_boxes, self.count_check):
            control.setEnabled(enabled)

        if enabled:
            self.refresh_start()
        else:
            self.button.setEnabled(False)  # one run at a time: the tab that runs turns its own on, which is its Cancel

        self.refresh_steps(False, enabled)

    # ----- saved state

    def collect(self):
        """What the tab keeps for the next run of the app, as the screen has it now."""
        listed = lambda position: list(position) if position is not None else None

        return {
            "steps": self.state_rows(self.rows()),
            "positions": [listed(position) for position in self.shortcut_positions],
            "shortcuts": state_from_bindings(self.shortcut_bindings),
            "current_step": self.current_step,
            "count": self.count_check.isChecked(),
        }

    def apply(self, state):
        """Puts back what the tab kept. Whatever is missing, or does not make sense, stays as on a first run."""
        state = state if isinstance(state, dict) else {}
        self.shortcut_bindings = bindings_from_state(state.get("shortcuts"))  # (the file of an older version has none: the three of a first run)

        positions = state.get("positions") if isinstance(state.get("positions"), list) else []

        for index in range(len(SHORTCUTS)):
            position = as_position(positions[index]) if index < len(positions) else None

            if position is not None:
                self.shortcut_positions[index] = position

        rows = self.rows_from_state(state)

        self.set_rows(rows)
        self.refresh_spots()  # the names of the shortcuts are those that were kept
        self.current_step = as_int(state.get("current_step"), 0, len(rows) - 1, 0)  # the step the last run stopped on (the first when there is none, or it is gone)

        self.apply_marks()

        self.count_check.setChecked(as_bool(state.get("count"), False))
        self.count_on = self.count_check.isChecked()

    # ----- the run

    def start_clicked(self):
        self.owner.setFocus()

        if self.owner.running is self:  # the button is Cancel now
            self.owner.finish()
        elif self.owner.cancel is None:  # (one run at a time: while another goes on this button does nothing)
            self.begin()

    def begin(self):
        owner = self.owner

        if owner.capturing or self.blocker() is not None or not owner.allowed():
            return

        steps = self.current_steps()

        self.apply_marks()  # (a step that is no longer there is the first)

        self.cycle = cycle = self.make_cycle(steps)  # it begins at the step of the orange mark, where the last run stopped (the first one, the first time), and its count from 0
        phases = self.make_phases(steps, cycle)

        owner.set_inputs_enabled(False)
        self.refresh_requested.clear()

        owner.cancel = cancel = threading.Event()
        owner.running = self
        owner.window_hidden = True
        owner.keep_awake(self.running_reason)
        owner.sync_camera_watch()
        self.mark_step(self.current_step)

        self.button.setText(CANCEL_TEXT)
        self.button.setStyleSheet(CANCEL_STYLE)
        self.button.setEnabled(True)
        self.button.setToolTip("")
        owner.step_aside()  # the keys and clicks go to the app that comes to the front, not to this one

        engine = self.make_engine(cycle, phases)

        self.step_rows[self.current_step].set_made(0)  # the step it begins at counts from 0 again
        self.progress_timer.start(PROGRESS_MS)

        threading.Thread(target=owner.guarded, args=(cancel, engine.run, cancel), daemon=True).start()
        threading.Thread(target=owner.watch_escape, args=(cancel,), daemon=True).start()

    # ----- how far the step under way is

    def show_progress(self):
        """Each look, while it runs: the presses the step under way has made are in its row (the others keep what they had)."""
        phases = self.phases

        if phases is None:
            return

        index, made = phases.progress

        if index < len(self.step_rows):
            self.step_rows[index].set_made(made)

    def stopped(self):
        """The run is over (or there was none): where it was is where the next begins, and the button starts again."""
        self.show_progress()  # the last of what was made stays in the row
        self.progress_timer.stop()

        self.phases = None

        if self.cycle is not None:
            self.current_step = self.cycle.index
            self.cycle = None

        self.apply_marks()
        self.button.setText(START_TEXT)
        self.button.setStyleSheet(START_STYLE)


class PointerTab(StepsTab):
    """Each step clicks its option (the answer that begins with its number and a dash, found wherever it is each time), then the right arrow, over and over, as
    many times as it is asked: for the places that do not take keys."""

    heading = "Pointers"
    state_key = "pointer"
    running_reason = "Clicking options"
    count_tip = "Say aloud how many times it has clicked"
    engine_class = PointerEngine

    def columns(self):
        return (
            (
                "Option", OPTION_WIDTH,
                f"The answer this step clicks: the one that begins with this number and a dash (1 to {OPTION_COUNT}); the one under way is in orange",
                self.reset_button,
            ),
            ("Action", ENTRY_WIDTH, "What it does when this step begins: none, Retry or Practice", None),
            (
                "Times", TIMES_WIDTH,
                "How many times this step clicks its option: the clicks made so far, in silver, and the number to make, which you type; 0 keeps it until Done is pressed",
                None,
            ),
        )

    def make_row(self, values):
        return PointerRow(*values, self.shortcut_names())

    def new_values(self):
        return (str(min(len(self.step_rows) + 1, OPTION_COUNT)), None, "0")

    def first_rows(self):
        return DEFAULT_POINTER_ROWS

    def state_rows(self, rows):
        return state_from_pointer_rows(rows)

    def rows_from_state(self, state):
        return pointer_rows_from_state(state)

    def rows_blocker(self):
        for number, step_row in enumerate(self.step_rows, 1):
            for part, parse, edit in (("option", parse_option, step_row.option), ("times", parse_times, step_row.times)):
                try:
                    parse(edit.text())
                except ValueError as error:
                    return f"Step {number} {part}: {error}"

        return None

    def step_code(self, value):
        return parse_option(value)

    # ----- saved state

    def collect(self):
        return {**super().collect(), "counted": self.spoken.snapshot()}

    def apply(self, state):
        super().apply(state)

        self.spoken.restore(state.get("counted") if isinstance(state, dict) else None)


class TimesRow(QWidget):
    """The one row of the Smart Pointer tab: how many questions it answers before Done runs, in the box of Times (which says how many it has answered so
    far). It has what the engine and the list of steps ask of a row, so the tab runs as the Pointer tab does, with one step that begins with Practice."""

    changed = Signal()  # something in the row was edited
    removed = Signal(object)  # (the list of steps connects it; there is one row and it is not taken out)

    def __init__(self, times, names=None):
        super().__init__()

        self.times = TimesBox(times, TIMES_WIDTH)  # the number to make, which is typed, after the answers made so far, which are not
        self.made = self.times.made

        self.times.textChanged.connect(lambda *_: self.changed.emit())
        self.set_names(names or SHORTCUT_NAMES)

        box = QHBoxLayout(self)

        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.times)
        box.addStretch(1)

    def set_names(self, names):
        """The tooltips say which keys each thing is, as they are now: the person can change them, and how long it waits."""
        wait = delays_in_words(STEP_DELAYS)

        self.made.setToolTip("How many questions it has answered so far")
        self.times.setToolTip(
            f"How many questions it answers. After the last, {wait} later, picked at random, {SHORTCUT_ROLES[ADVANCE]} runs ({names[ADVANCE]}), then "
            f"{SHORTCUT_ROLES[PRACTICE]} ({names[PRACTICE]}), and it begins again; 0 keeps it answering until you press {names[ADVANCE]}"
        )

    def set_number(self, number):
        """The place of the row in the list: the one row says nothing of it."""

    def set_active(self, active):
        """The step under way: the one step is always it, and nothing shows it."""

    def set_made(self, made):
        self.times.set_made(made)

    def set_inputs_enabled(self, enabled, several):
        self.times.setEnabled(enabled)

    def values(self):
        """(option, entry, times) as a row of the Pointer tab has them: the first answer, Practice when it begins, and the times as typed."""
        return "1", PRACTICE, self.times.text()


class SmartPointerTab(StepsTab):
    """The tab that answers by itself: it reads the question on the screen, clicks its right answer from the bank of questions (the first answer when the bank
    does not know the question), then the right arrow, as many times as its one box of Times says; then Done, Practice, and again, for as long as it runs.
    It is one step of the Pointer tab that begins with Practice, which is why the delays and the shortcuts are the same."""

    heading = "Times"
    state_key = "smart_pointer"
    running_reason = "Answering questions"
    count_tip = "Say aloud how many questions it has answered"
    reset_tip = "Back to zero: the answers made so far and what is said aloud start again from the beginning (while it runs, the round begins again at Practice)"
    engine_class = PointerEngine
    hidden_shortcuts = (RETRY,)  # a round has no use for it

    def build_steps(self, layout):
        self.question_bank = load_bank()  # None in a copy that has no file of questions: the tab cannot start, and says why
        self.steps_layout = QVBoxLayout()  # (the one row of Times)
        self.times_label = QLabel(self.heading)
        self.bank_note = QLabel(NO_BANK_TIP)

        self.bank_note.setStyleSheet(SPOT_WARNING_STYLE)
        self.bank_note.setVisible(self.question_bank is None)

        self.reset_button = icon_button(self.reset_tip, self.start_over)

        title = QHBoxLayout()  # the name with the arrow of refreshing beside it, as the title Option has in the Pointer tab

        title.setSpacing(2)
        title.addWidget(self.times_label)
        title.addWidget(self.reset_button)

        line = QHBoxLayout()  # the name and its box on one line

        line.setSpacing(12)  # as the Extensions
        line.addLayout(title)
        line.addLayout(self.steps_layout)
        line.addStretch(1)
        layout.addLayout(line)
        layout.addWidget(self.bank_note)

    def make_row(self, values):
        return TimesRow(values[2], self.shortcut_names())

    def new_values(self):
        return smart_rows_from_state(None)[0]

    def first_rows(self):
        return smart_rows_from_state(None)

    def state_rows(self, rows):
        return state_from_smart_rows(rows)

    def rows_from_state(self, state):
        return smart_rows_from_state(state)

    def rows_blocker(self):
        if self.question_bank is None:
            return NO_BANK_TIP

        try:
            parse_times(self.step_rows[0].times.text())
        except ValueError as error:
            return f"Times: {error}"

        return None

    def step_code(self, value):
        return parse_option(value)

    def bank_in_use(self):
        return self.question_bank

    def warning_words(self, steps):
        return ""  # nothing is said of a spot that is not set: the click is left out

    def users_words(self, index):
        return {ADVANCE: "the end of every round", PRACTICE: "the start of every round"}.get(index, "nothing")

    # ----- saved state

    def collect(self):
        return {**super().collect(), "counted": self.spoken.snapshot()}

    def apply(self, state):
        super().apply(state)

        self.spoken.restore(state.get("counted") if isinstance(state, dict) else None)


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

        if self.problem is None and not permitted(self.mode, prompt=True):  # a Mac asks once; until it is allowed the window says so, and nothing in it works
            self.problem = accessibility_text()

            open_permission_settings(self.mode)  # and the page where it is turned on is opened, since the asking is only once

        self.position = None  # where the clicks of the Click tab go
        self.running = None  # the tab of steps (the Pointer tab) that runs now, if it does: only one run at a time
        self.capturing = False
        self.capture_target = None  # what is done with the position being saved: None for the spot of the clicks, else a function given (x, y)
        self.capture_seen_up = False
        self.capture_escape_was_down = False
        self.capture_timer = QTimer(self)
        self.cancel = None
        self.window_hidden = False  # true while the keys run and this window is out of their way
        self.click_sound_on = False
        self.camera_kept = True  # the Camera setting (only a Mac has it; the state file carries it through on the other systems)
        self.camera_was_on = False
        self.camera_timer = QTimer(self)
        self.permission_timer = QTimer(self)
        self.state_file = state_path()

        self.setWindowTitle(APP_TITLE)
        self.setFixedWidth(WIDTH)
        self.build()
        self.apply_state(load_state(self.state_file))

        self.saved_text = json.dumps(self.collect_state(), sort_keys=True)  # what the file holds now: written over only when this changes

        self.changed()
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

        self.settings_button = QPushButton("Open Accessibility Settings")

        self.settings_button.clicked.connect(lambda: open_permission_settings(self.mode))
        self.settings_button.setVisible(bool(warning) and self.mode == "mac")
        layout.addWidget(self.settings_button)

        self.tabs = Tabs()

        self.tabs.setStyleSheet("QTabWidget::tab-bar { alignment: center; }")  # the tabs are under the name, in the middle
        self.tabs.addTab(self.build_click_tab(), "Click")

        self.pointer = PointerTab(self)
        self.smart = SmartPointerTab(self)
        self.step_tabs = (self.pointer, self.smart)

        self.tabs.addTab(self.pointer, "Pointer")
        self.tabs.addTab(self.smart, "Smart Pointer")

        self.beta_badge = QLabel("Beta")  # on the tab itself, beside its name: it is still being tested

        self.beta_badge.setStyleSheet(BETA_STYLE)
        self.beta_badge.setFixedHeight(15)  # tall enough for the corners to be round
        self.beta_badge.setAttribute(Qt.WA_TransparentForMouseEvents)  # a click on it is a click on the tab
        self.tabs.tabBar().setTabButton(TAB_SMART, QTabBar.RightSide, self.beta_badge)
        self.tabs.setTabToolTip(TAB_SMART, BETA_TIP)
        self.tabs.currentChanged.connect(lambda *_: QTimer.singleShot(0, self.fit))  # the list of steps may be longer than the Click tab is
        layout.addWidget(self.tabs, 1)

        self.tabs.setEnabled(not warning)  # nothing in the tabs works until Accessibility is allowed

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

    def make_camera_check(self):
        check = QCheckBox("Camera")

        check.setIcon(self.style().standardIcon(QStyle.SP_MediaVolume))
        check.setToolTip("Sound when the camera turns on")
        check.setChecked(self.camera_kept)
        check.toggled.connect(self.camera_toggled)

        return check

    def fit(self):
        """Make the window the size its content wants, the layouts (those of the tabs not in view too) being told to count again first."""
        self.tabs.updateGeometry()

        for index in range(self.tabs.count()):
            self.tabs.widget(index).layout().invalidate()

        self.layout().invalidate()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)  # the layouts count again what changed, now and not on the next turn
        self.adjustSize()

    # ----- what is allowed now

    def changed(self, *_):
        self.refresh_start()

        for tab in getattr(self, "step_tabs", ()):  # (the Click tab is built before them, and may change as it is)
            tab.refresh_start()

    def mark_step(self, index):
        """The engine says which step is under way (0 is the first): the tab that runs shows it."""
        if self.running is not None:
            self.running.mark_step(index)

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

    def set_inputs_enabled(self, enabled):
        for control in (self.mode_control, self.time_field, *self.click_buttons, self.first_clicks_field, self.click_check, self.save_button, self.tabs.tabBar()):
            control.setEnabled(enabled)

        if enabled:
            self.refresh_start()
        else:
            self.start_button.setEnabled(False)  # (the Cancel of the run of the clicks turns it on again)

        for tab in self.step_tabs:
            tab.set_inputs_enabled(enabled)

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
            **{tab.state_key: tab.collect() for tab in self.step_tabs},
        }

    def apply_state(self, saved):
        """Puts back what was kept. Whatever is missing, or does not make sense, stays as on a first run."""
        saved = saved if isinstance(saved, dict) else {}
        click = saved.get("click") if isinstance(saved.get("click"), dict) else {}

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

        for check in (self.camera_check, *(tab.camera_check for tab in self.step_tabs)):
            check.blockSignals(True)
            check.setChecked(self.camera_kept)
            check.blockSignals(False)

        for tab in self.step_tabs:
            tab.apply(saved.get(tab.state_key))

        self.tabs.setCurrentIndex(as_int(saved.get("tab"), TAB_CLICK, TAB_SMART, TAB_CLICK))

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
        """Every tab shows the Camera setting, and it is one setting: the boxes always agree."""
        self.camera_kept = on

        for check in (self.camera_check, *(tab.camera_check for tab in self.step_tabs)):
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
        self.settings_button.setVisible(bool(text) and self.mode == "mac")
        self.tabs.setEnabled(not text)
        self.changed()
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
        """Waits for the next click on the screen and saves where it was: the spot of the clicks (None), or what `shortcut`, a function that is given
        (x, y), makes of it."""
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
            self.capture_target(x, y)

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

        if self.cancel is None:
            self.begin()
        elif self.running is None:  # the clicks run: the button is Cancel now (the run of a tab of steps is ended by the button of that tab)
            self.finish()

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

    def finish(self):
        if self.cancel is not None:
            self.cancel.set()

            self.cancel = None

        self.running = None  # (a step that is said from now on is late, and not taken)

        for tab in self.step_tabs:  # where the run of the steps was is where the next begins
            tab.stopped()

        self.stop_speaking()
        self.let_sleep()
        self.sync_camera_watch()
        self.save_state()
        self.start_button.setText(START_TEXT)
        self.start_button.setStyleSheet(START_STYLE)
        self.set_inputs_enabled(True)
        self.changed()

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
