import unittest

from core.class_flow_layout import (
    BAR_HEIGHT,
    BOTTOM_MARGIN,
    HIT_SLOP,
    MAX_WIDTH,
    MIN_WIDTH,
    PAUSE,
    SEGMENT_GAP,
    SKIP,
    Rect,
    bar_position,
    bar_size,
    compute_layout,
    fill_rect,
    hit_test,
    segment_rects,
)


class RectTests(unittest.TestCase):
    def test_edges(self):
        r = Rect(10, 20, 30, 40)
        self.assertEqual((r.left, r.top, r.right, r.bottom), (10, 20, 40, 60))

    def test_contains(self):
        r = Rect(0, 0, 10, 10)
        self.assertTrue(r.contains(5, 5))
        self.assertTrue(r.contains(10, 10))
        self.assertFalse(r.contains(11, 5))
        self.assertFalse(r.contains(5, -1))

    def test_grown(self):
        self.assertEqual(Rect(10, 10, 20, 20).grown(4), Rect(6, 6, 28, 28))


class BarSizeTests(unittest.TestCase):
    def test_normal_screen_uses_the_ratio(self):
        self.assertEqual(bar_size(1500), (1050, BAR_HEIGHT))

    def test_wide_screen_is_capped(self):
        self.assertEqual(bar_size(3840)[0], MAX_WIDTH)

    def test_small_screen_gets_the_minimum(self):
        self.assertEqual(bar_size(900)[0], MIN_WIDTH)

    def test_tiny_screen_never_overflows(self):
        width, _ = bar_size(600)
        self.assertLessEqual(width, 600 - 40)
        self.assertGreaterEqual(bar_size(10)[0], 1)


class BarPositionTests(unittest.TestCase):
    def test_centered_at_the_bottom(self):
        x, y = bar_position(0, 0, 1920, 1040, (1000, 64))
        self.assertEqual(x, 460)
        self.assertEqual(y, 1040 - 64 - BOTTOM_MARGIN)

    def test_second_screen_offset(self):
        x, y = bar_position(1920, 100, 1920, 1000, (1000, 64))
        self.assertEqual(x, 1920 + 460)
        self.assertEqual(y, 100 + 1000 - 64 - BOTTOM_MARGIN)


class LayoutTests(unittest.TestCase):
    def test_pieces_do_not_overlap_in_any_supported_width(self):
        for width in (MIN_WIDTH, 900, 1100):
            with self.subTest(width=width):
                lay = compute_layout(width)
                self.assertLess(lay.icon.right, lay.segments.left)
                self.assertLess(lay.segments.right, lay.text.left)
                self.assertLessEqual(lay.text.right, lay.pause.left)
                self.assertLess(lay.pause.right, lay.skip.left)
                self.assertLessEqual(lay.skip.right, width)
                self.assertGreater(lay.segments.w, 200)

    def test_everything_is_inside_the_bar(self):
        lay = compute_layout(1000)
        for part in (lay.icon, lay.segments, lay.text, lay.pause, lay.skip):
            self.assertGreaterEqual(part.left, 0)
            self.assertLessEqual(part.right, lay.bar.w)
            self.assertGreaterEqual(part.top, 0)
            self.assertLessEqual(part.bottom, lay.bar.h)

    def test_buttons_and_icon_are_vertically_centered(self):
        lay = compute_layout(1000)
        for part in (lay.icon, lay.pause, lay.skip, lay.segments):
            self.assertAlmostEqual(part.top + part.h / 2, BAR_HEIGHT / 2)

    def test_degenerate_width_does_not_crash(self):
        self.assertEqual(compute_layout(100).segments.w, 0.0)


class SegmentRectsTests(unittest.TestCase):
    AREA = Rect(100, 26, 700, 12)

    def test_empty(self):
        self.assertEqual(segment_rects(self.AREA, []), [])

    def test_one_per_weight_and_inside_the_area(self):
        rects = segment_rects(self.AREA, [300, 600, 900, 1200])
        self.assertEqual(len(rects), 4)
        self.assertAlmostEqual(rects[0].left, 100)
        self.assertAlmostEqual(rects[-1].right, 800)
        for r in rects:
            self.assertEqual((r.y, r.h), (26, 12))

    def test_widths_are_proportional(self):
        rects = segment_rects(self.AREA, [300, 600])
        self.assertAlmostEqual(rects[1].w, rects[0].w * 2, places=3)

    def test_gaps_between_segments(self):
        rects = segment_rects(self.AREA, [1, 1, 1])
        self.assertAlmostEqual(rects[1].left - rects[0].right, SEGMENT_GAP)
        self.assertAlmostEqual(rects[2].left - rects[1].right, SEGMENT_GAP)

    def test_zero_weights_are_shared_equally(self):
        rects = segment_rects(self.AREA, [0, 0])
        self.assertAlmostEqual(rects[0].w, rects[1].w, places=3)

    def test_single_segment_fills_the_area(self):
        rects = segment_rects(self.AREA, [500])
        self.assertEqual(rects, [self.AREA])

    def test_negative_weight_counts_as_zero(self):
        rects = segment_rects(self.AREA, [-5, 100])
        self.assertAlmostEqual(rects[0].w, 0)


class FillAndHitTests(unittest.TestCase):
    def test_fill_rect(self):
        r = Rect(0, 0, 100, 12)
        self.assertEqual(fill_rect(r, 0.5), Rect(0, 0, 50, 12))
        self.assertEqual(fill_rect(r, 2).w, 100)
        self.assertEqual(fill_rect(r, -1).w, 0)

    def test_hit_buttons(self):
        lay = compute_layout(1000)
        self.assertEqual(hit_test(lay, lay.pause.x + 5, lay.pause.y + 5), PAUSE)
        self.assertEqual(hit_test(lay, lay.skip.x + 5, lay.skip.y + 5), SKIP)

    def test_hit_has_a_small_margin(self):
        lay = compute_layout(1000)
        near = lay.pause.left - HIT_SLOP + 1
        self.assertEqual(hit_test(lay, near, lay.pause.y + 5), PAUSE)

    def test_hit_elsewhere_is_empty(self):
        lay = compute_layout(1000)
        self.assertEqual(hit_test(lay, lay.segments.x + 10, 32), "")
        self.assertEqual(hit_test(lay, -50, -50), "")


if __name__ == "__main__":
    unittest.main()