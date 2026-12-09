"""The parts of the OCR extension that need no macOS: rectangle maths, text and when to alert.

They live apart from screen_ocr.py, which imports AppKit and Vision, so the unit tests run on any system.
Rectangles are (x, y, width, height) in points with y growing downward; bounds are (width, height) from (0, 0).
"""
import hashlib

KEEP_ALERTING, ALERT_ONCE = 0, 1  # items of the mode popup, in the order they are listed
MODE_TITLES = {KEEP_ALERTING: "Keep alerting", ALERT_ONCE: "Alert once"}
COMPARE_TEXT, COMPARE_SCREEN = 0, 1  # items of the compare popup: what is compared with the baseline
COMPARE_TITLES = {COMPARE_TEXT: "Text only", COMPARE_SCREEN: "Screen"}
THUMBNAIL_SIZE = 32  # the region is compared as a grid of this many cells on each side
SCREEN_CELL_DELTA = 24  # how much a cell must brighten or darken (of 255) to count as changed
SCREEN_THRESHOLD = 0.01  # the share of changed cells from which the screen counts as different
MIN_SIZE = 20  # a smaller region holds no readable text
HANDLE_SLOP = 8  # how far from an edge or a corner the mouse still grabs it
PANEL_GAP = 10  # between the region and the panel with its coordinates and buttons


def clamp(value, low, high):
    return max(low, min(high, value))


def rect_from_points(start, end, bounds):
    """The rectangle two corners make, whichever way it was dragged, kept inside bounds."""
    width, height = bounds
    left, right = sorted((clamp(start[0], 0, width), clamp(end[0], 0, width)))
    top, bottom = sorted((clamp(start[1], 0, height), clamp(end[1], 0, height)))

    return left, top, right - left, bottom - top


def resize_rect(rect, handle, point, bounds, min_size=MIN_SIZE):
    """The rectangle after `handle` ("n", "se", "w"...) is dragged to `point`: only the edges it holds move."""
    width, height = bounds
    x, y, w, h = rect
    left, top, right, bottom = x, y, x + w, y + h

    if "w" in handle:
        left = clamp(point[0], 0, right - min_size)
    elif "e" in handle:
        right = clamp(point[0], left + min_size, width)

    if "n" in handle:
        top = clamp(point[1], 0, bottom - min_size)
    elif "s" in handle:
        bottom = clamp(point[1], top + min_size, height)

    return left, top, right - left, bottom - top


def hit_handle(rect, point, slop=HANDLE_SLOP):
    """The handle under `point`, or None: a corner ("nw"), or anywhere along an edge ("n")."""
    x, y, w, h = rect
    near_left = abs(point[0] - x) <= slop
    near_right = abs(point[0] - (x + w)) <= slop
    near_top = abs(point[1] - y) <= slop
    near_bottom = abs(point[1] - (y + h)) <= slop
    within_x = x - slop <= point[0] <= x + w + slop
    within_y = y - slop <= point[1] <= y + h + slop
    vertical = "n" if near_top else "s" if near_bottom else ""
    horizontal = "w" if near_left else "e" if near_right else ""

    if vertical and horizontal:
        return vertical + horizontal

    if vertical and within_x:
        return vertical

    if horizontal and within_y:
        return horizontal

    return None


def panel_origin(rect, size, bounds, gap=PANEL_GAP):
    """Where a panel of `size` goes: centred under the rectangle, above it when the bottom is too close."""
    width, height = bounds
    panel_width, panel_height = size
    x, y, w, h = rect
    left = clamp(x + (w - panel_width) / 2, 0, max(0, width - panel_width))
    below = y + h + gap
    above = y - gap - panel_height

    if below + panel_height <= height:
        return left, below

    if above >= 0:
        return left, above

    return left, clamp(y + h - panel_height - gap, 0, max(0, height - panel_height))  # inside, at its bottom


def format_rect(rect):
    x, y, w, h = rect

    return f"X={x:.0f}, Y={y:.0f} · {w:.0f}×{h:.0f}"


def normalize_text(text):
    """Line breaks and runs of spaces do not count as a change."""
    return " ".join(text.split())


def fingerprint(data):
    return hashlib.blake2b(data, digest_size=16).hexdigest()


def changed_cells(first, second, delta=SCREEN_CELL_DELTA):
    """The share (0 to 1) of cells that differ by more than `delta` between two thumbnails, one byte per cell."""
    if len(first) != len(second) or not first:
        return 1.0

    return sum(1 for a, b in zip(first, second) if abs(a - b) > delta) / len(first)


class Watcher:
    """Decides, scan by scan, when the region deserves a sound.

    What is compared depends on `compare`: the normalized text (COMPARE_TEXT), or the thumbnail of the picture,
    which differs when enough cells changed (COMPARE_SCREEN). The first scan is the baseline and never sounds. After it:
    KEEP_ALERTING sounds on every scan that differs from the baseline;
    ALERT_ONCE sounds only on the scan where the region turns from the baseline into something else,
    and again after it has been the baseline once more.
    """

    def __init__(self, mode, compare=COMPARE_TEXT):
        self.mode = mode
        self.compare = compare
        self.baseline = None
        self.differs = False
        self.last_fingerprint = None
        self.reading = None

    def same(self, reading):
        if self.compare == COMPARE_SCREEN:
            return changed_cells(self.baseline, reading) < SCREEN_THRESHOLD

        return reading == self.baseline

    def scan(self, pixels, read):
        """True when this scan should sound. `read` gives the text or the thumbnail; it runs only if the pixels changed."""
        if pixels != self.last_fingerprint:
            reading = read()
            self.reading = normalize_text(reading) if self.compare == COMPARE_TEXT else reading
            self.last_fingerprint = pixels

        if self.baseline is None:
            self.baseline = self.reading

            return False

        differs = not self.same(self.reading)
        alert = differs if self.mode == KEEP_ALERTING else differs and not self.differs
        self.differs = differs

        return alert
