"""Tests for the OCR extension of Auto GPLX: the parts that need no macOS (screen_region.py)."""

from pathlib import Path
import sys
import unittest

SOURCE = Path(__file__).resolve().parents[3] / "public" / "auto-gplx"

sys.path.insert(0, str(SOURCE))

import screen_region as region  # noqa: E402


class RectTest(unittest.TestCase):
    bounds = (1000, 800)

    def test_a_drag_in_any_direction_makes_the_same_rectangle(self):
        down_right = region.rect_from_points((100, 200), (300, 260), self.bounds)
        up_left = region.rect_from_points((300, 260), (100, 200), self.bounds)

        self.assertEqual(down_right, (100, 200, 200, 60))
        self.assertEqual(up_left, down_right)

    def test_a_drag_stays_inside_the_screen(self):
        self.assertEqual(region.rect_from_points((900, 700), (1200, 900), self.bounds), (900, 700, 100, 100))
        self.assertEqual(region.rect_from_points((50, 50), (-30, -30), self.bounds), (0, 0, 50, 50))

    def test_a_handle_moves_only_the_edges_it_holds(self):
        rect = (100, 100, 200, 100)

        self.assertEqual(region.resize_rect(rect, "e", (400, 999), self.bounds), (100, 100, 300, 100))
        self.assertEqual(region.resize_rect(rect, "w", (50, 999), self.bounds), (50, 100, 250, 100))
        self.assertEqual(region.resize_rect(rect, "n", (999, 40), self.bounds), (100, 40, 200, 160))
        self.assertEqual(region.resize_rect(rect, "s", (999, 300), self.bounds), (100, 100, 200, 200))
        self.assertEqual(region.resize_rect(rect, "se", (350, 260), self.bounds), (100, 100, 250, 160))
        self.assertEqual(region.resize_rect(rect, "nw", (60, 70), self.bounds), (60, 70, 240, 130))

    def test_a_handle_cannot_shrink_the_rectangle_below_the_minimum(self):
        rect = (100, 100, 200, 100)

        self.assertEqual(region.resize_rect(rect, "e", (101, 0), self.bounds), (100, 100, region.MIN_SIZE, 100))
        self.assertEqual(region.resize_rect(rect, "w", (999, 0), self.bounds), (280, 100, region.MIN_SIZE, 100))
        self.assertEqual(region.resize_rect(rect, "s", (0, 101), self.bounds), (100, 100, 200, region.MIN_SIZE))
        self.assertEqual(region.resize_rect(rect, "n", (0, 999), self.bounds), (100, 180, 200, region.MIN_SIZE))

    def test_a_handle_cannot_leave_the_screen(self):
        rect = (100, 100, 200, 100)

        self.assertEqual(region.resize_rect(rect, "se", (5000, 5000), self.bounds), (100, 100, 900, 700))
        self.assertEqual(region.resize_rect(rect, "nw", (-50, -50), self.bounds), (0, 0, 300, 200))

    def test_corners_and_edges_are_found_where_they_are_drawn(self):
        rect = (100, 100, 200, 100)

        self.assertEqual(region.hit_handle(rect, (100, 100)), "nw")
        self.assertEqual(region.hit_handle(rect, (304, 96)), "ne")
        self.assertEqual(region.hit_handle(rect, (296, 204)), "se")
        self.assertEqual(region.hit_handle(rect, (98, 203)), "sw")
        self.assertEqual(region.hit_handle(rect, (200, 98)), "n")
        self.assertEqual(region.hit_handle(rect, (160, 203)), "s")
        self.assertEqual(region.hit_handle(rect, (302, 150)), "e")
        self.assertEqual(region.hit_handle(rect, (97, 180)), "w")

    def test_the_inside_and_the_far_outside_hold_no_handle(self):
        rect = (100, 100, 200, 100)

        self.assertIsNone(region.hit_handle(rect, (200, 150)))
        self.assertIsNone(region.hit_handle(rect, (500, 500)))
        self.assertIsNone(region.hit_handle(rect, (200, 50)))
        self.assertIsNone(region.hit_handle(rect, (50, 150)))

    def test_the_panel_goes_under_the_rectangle_centred(self):
        left, top = region.panel_origin((100, 100, 200, 100), (120, 60), (1000, 800))

        self.assertEqual((left, top), (140, 100 + 100 + region.PANEL_GAP))

    def test_the_panel_goes_above_when_the_bottom_is_too_close(self):
        left, top = region.panel_origin((100, 700, 200, 90), (120, 60), (1000, 800))

        self.assertEqual((left, top), (140, 700 - region.PANEL_GAP - 60))

    def test_the_panel_goes_inside_when_neither_side_has_room(self):
        left, top = region.panel_origin((0, 0, 1000, 800), (120, 60), (1000, 800))

        self.assertEqual((left, top), (440, 800 - 60 - region.PANEL_GAP))

    def test_the_panel_stays_on_the_screen_sideways(self):
        self.assertEqual(region.panel_origin((0, 100, 40, 40), (120, 60), (1000, 800))[0], 0)
        self.assertEqual(region.panel_origin((960, 100, 40, 40), (120, 60), (1000, 800))[0], 880)

    def test_the_coordinates_read_like_the_save_position_button(self):
        self.assertEqual(region.format_rect((320, 180, 480, 160)), "X=320, Y=180 · 480×160")


class TextTest(unittest.TestCase):
    def test_line_breaks_and_spaces_do_not_count_as_a_change(self):
        self.assertEqual(region.normalize_text("  Question 5 \n  What is   this?\n"), "Question 5 What is this?")

    def test_the_same_pixels_give_the_same_fingerprint(self):
        self.assertEqual(region.fingerprint(b"abc"), region.fingerprint(b"abc"))
        self.assertNotEqual(region.fingerprint(b"abc"), region.fingerprint(b"abd"))


class WatcherTest(unittest.TestCase):
    def scans(self, mode, frames):
        """Feed (pixels, text) frames to a watcher and return which scans sounded."""
        watcher = region.Watcher(mode)

        return [watcher.scan(pixels, lambda text=text: text) for pixels, text in frames]

    popup = [
        ("p0", "Question 5"),  # the baseline
        ("p0", "Question 5"),
        ("p1", "Are you sure?"),  # a popup opens
        ("p1", "Are you sure?"),
        ("p1", "Are you sure?"),
        ("p0", "Question 5"),  # it closes
        ("p1", "Are you sure?"),  # and opens again
    ]

    def test_the_first_scan_never_sounds(self):
        for mode in (region.KEEP_ALERTING, region.ALERT_ONCE):
            self.assertEqual(self.scans(mode, [("p1", "anything at all")]), [False])

    def test_keep_alerting_sounds_on_every_scan_that_differs_from_the_baseline(self):
        self.assertEqual(
            self.scans(region.KEEP_ALERTING, self.popup),
            [False, False, True, True, True, False, True],
        )

    def test_alert_once_sounds_when_the_text_turns_away_from_the_baseline(self):
        self.assertEqual(
            self.scans(region.ALERT_ONCE, self.popup),
            [False, False, True, False, False, False, True],
        )

    def test_a_change_of_pixels_with_the_same_text_is_silent(self):
        frames = [("a", "Question 5"), ("b", "Question 5"), ("c", " Question  5\n")]

        for mode in (region.KEEP_ALERTING, region.ALERT_ONCE):
            self.assertEqual(self.scans(mode, frames), [False, False, False])

    def test_the_text_is_read_only_when_the_pixels_changed(self):
        reads = []
        watcher = region.Watcher(region.KEEP_ALERTING)

        def read(text):
            reads.append(text)

            return text

        for pixels, text in (("a", "one"), ("a", "one"), ("a", "one"), ("b", "two"), ("b", "two")):
            watcher.scan(pixels, lambda text=text: read(text))

        self.assertEqual(reads, ["one", "two"])

    def test_a_still_popup_keeps_alerting_without_reading_it_again(self):
        reads = []
        watcher = region.Watcher(region.KEEP_ALERTING)

        def read():
            reads.append(1)

            return "popup"

        watcher.scan("a", lambda: "page")

        self.assertEqual([watcher.scan("b", read) for _ in range(3)], [True, True, True])
        self.assertEqual(len(reads), 1)

    def test_a_failed_read_leaves_the_watcher_as_it_was(self):
        watcher = region.Watcher(region.KEEP_ALERTING)

        watcher.scan("a", lambda: "page")

        def fail():
            raise RuntimeError("no text")

        with self.assertRaises(RuntimeError):
            watcher.scan("b", fail)

        self.assertFalse(watcher.scan("a", lambda: "never read"))
        self.assertTrue(watcher.scan("b", lambda: "popup"))

    def test_alert_once_after_a_second_different_text_stays_silent(self):
        frames = [("p0", "page"), ("p1", "popup"), ("p2", "another popup")]

        self.assertEqual(self.scans(region.ALERT_ONCE, frames), [False, True, False])
        self.assertEqual(self.scans(region.KEEP_ALERTING, frames), [False, True, True])


class ScreenCompareTest(unittest.TestCase):
    cells = region.THUMBNAIL_SIZE * region.THUMBNAIL_SIZE

    def thumbnail(self, changed=0, by=100):
        """A flat grey thumbnail with the first `changed` cells brightened by `by`."""
        return bytes([128 + by if cell < changed else 128 for cell in range(self.cells)])

    def scans(self, mode, thumbnails):
        watcher = region.Watcher(mode, region.COMPARE_SCREEN)

        return [watcher.scan(f"pixels-{index}", lambda picture=picture: picture) for index, picture in enumerate(thumbnails)]

    def test_identical_thumbnails_have_no_changed_cells(self):
        self.assertEqual(region.changed_cells(self.thumbnail(), self.thumbnail()), 0)

    def test_the_share_counts_only_cells_that_moved_past_the_delta(self):
        half = self.thumbnail(changed=self.cells // 2)
        faint = self.thumbnail(changed=self.cells // 2, by=region.SCREEN_CELL_DELTA)

        self.assertEqual(region.changed_cells(self.thumbnail(), half), 0.5)
        self.assertEqual(region.changed_cells(self.thumbnail(), faint), 0)

    def test_thumbnails_of_different_sizes_always_differ(self):
        self.assertEqual(region.changed_cells(b"\x00\x01", b"\x00"), 1.0)
        self.assertEqual(region.changed_cells(b"", b""), 1.0)

    def test_a_few_cells_of_noise_stay_below_the_threshold(self):
        noise = int(self.cells * region.SCREEN_THRESHOLD) - 1

        self.assertEqual(self.scans(region.KEEP_ALERTING, [self.thumbnail(), self.thumbnail(changed=noise)]), [False, False])

    def test_enough_changed_cells_make_the_screen_differ(self):
        enough = int(self.cells * region.SCREEN_THRESHOLD) + 1

        self.assertEqual(self.scans(region.KEEP_ALERTING, [self.thumbnail(), self.thumbnail(changed=enough)]), [False, True])

    def test_both_modes_work_on_the_screen_like_on_the_text(self):
        popup = self.thumbnail(changed=self.cells // 4)
        page = self.thumbnail()
        pictures = [page, page, popup, popup, popup, page, popup]

        self.assertEqual(self.scans(region.KEEP_ALERTING, pictures), [False, False, True, True, True, False, True])
        self.assertEqual(self.scans(region.ALERT_ONCE, pictures), [False, False, True, False, False, False, True])

    def test_the_screen_is_compared_with_the_baseline_not_with_the_scan_before(self):
        slow = [self.thumbnail(changed=count) for count in (0, 4, 8, 12, 16)]  # each step is under the threshold, the sum is not

        self.assertEqual(self.scans(region.KEEP_ALERTING, slow), [False, False, False, True, True])

    def test_the_text_is_left_as_it_is_when_comparing_the_screen(self):
        watcher = region.Watcher(region.KEEP_ALERTING, region.COMPARE_SCREEN)

        watcher.scan("a", lambda: b"\x80" * 4)

        self.assertEqual(watcher.reading, b"\x80" * 4)

    def test_the_default_is_to_compare_the_text(self):
        self.assertEqual(region.Watcher(region.KEEP_ALERTING).compare, region.COMPARE_TEXT)


if __name__ == "__main__":
    unittest.main()
