import unittest

from core import help_motion as hm
from core.layout import BOTTOM_RESERVE
from core.quick_help import GLOW, HELP_SECONDS, TOPICS, window_design_size

AREA = (0, 0, 1920, 1040)
BADGE = (12, 12, 214, 56)


class MotionTests(unittest.TestCase):
    def test_slide_starts_outside_and_ends_in_place(self):
        self.assertEqual(hm.slide_offset(hm.slide_progress(0), 800), -800)
        self.assertEqual(hm.slide_offset(hm.slide_progress(hm.SLIDE_SECONDS), 800), 0)
        self.assertEqual(hm.slide_offset(hm.slide_progress(5), 800), 0)

    def test_easing_is_monotonic_and_brakes(self):
        values = [hm.slide_progress(i * hm.SLIDE_SECONDS / 10) for i in range(11)]
        self.assertEqual(values, sorted(values))
        self.assertGreater(values[5], 0.8)

    def test_the_animation_is_short(self):
        self.assertLessEqual(hm.SLIDE_SECONDS, 0.4)
        self.assertLessEqual(hm.CLOSE_SECONDS, 0.25)

    def test_opacity_fades_in_stays_and_fades_out(self):
        self.assertEqual(hm.window_opacity(0), 0.0)
        self.assertEqual(hm.window_opacity(hm.FADE_IN_SECONDS), 1.0)
        self.assertEqual(hm.window_opacity(5), 1.0)
        self.assertLess(hm.window_opacity(HELP_SECONDS - 0.1), 0.5)
        self.assertEqual(hm.window_opacity(HELP_SECONDS), 0.0)

    def test_manual_close_fades_quickly(self):
        self.assertEqual(hm.window_opacity(5, 0.0), 1.0)
        self.assertEqual(hm.window_opacity(5, hm.CLOSE_SECONDS), 0.0)
        self.assertFalse(hm.finished(5, hm.CLOSE_SECONDS / 2))
        self.assertTrue(hm.finished(5, hm.CLOSE_SECONDS))

    def test_it_finishes_after_the_help_seconds(self):
        self.assertFalse(hm.finished(HELP_SECONDS - 0.01))
        self.assertTrue(hm.finished(HELP_SECONDS))

    def test_animating_flags(self):
        self.assertTrue(hm.is_animating(0.1))
        self.assertFalse(hm.is_animating(5))
        self.assertTrue(hm.is_animating(5, 0.05))
        self.assertTrue(hm.is_animating(HELP_SECONDS - 0.1))


class DropTests(unittest.TestCase):
    STRIP = (800, 12, 320, 48)

    def test_the_drop_card_is_centered_under_the_strip(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.STRIP, key, 1.0, "drop")
            card_w = window_design_size(key)[0] * p.scale - 2 * GLOW * p.scale
            left = p.x + p.dx + GLOW * p.scale
            self.assertAlmostEqual(left + card_w / 2, 960, delta=2, msg=key)
            self.assertAlmostEqual(
                p.y + p.dy + GLOW * p.scale, 12 + 48 + hm.GAP * p.scale, delta=1.5
            )

    def test_the_window_never_covers_the_strip(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.STRIP, key, 1.0, "drop")
            self.assertGreaterEqual(p.y, 12 + 48)
            self.assertLessEqual(p.dy, 0)

    def test_the_drawing_fits_inside_the_window_at_rest(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.STRIP, key, 1.0, "drop")
            w, h = window_design_size(key)
            self.assertEqual(p.width, round(w * p.scale) + p.dx)
            self.assertEqual(p.height, round(h * p.scale) + p.dy)

    def test_a_strip_near_the_right_edge_keeps_the_card_on_screen(self):
        p = hm.help_geometry(AREA, (1500, 12, 320, 48), "timer", 1.0, "drop")
        card_right = p.x + p.width - GLOW * p.scale   # el resplandor puede sobrar
        self.assertLessEqual(card_right, 1920 - 12)

    def test_side_mode_has_no_vertical_shift(self):
        self.assertEqual(hm.help_geometry(AREA, BADGE, "timer", 1.0).dy, 0)

    def test_the_anchor_carries_what_it_needs(self):
        anchor = hm.HelpAnchor(BADGE, "side", (), None)
        self.assertIn(anchor.mode, hm.MODES)


class RiseTests(unittest.TestCase):
    BAR = (410, 968, 1100, 64)    # barra de Class Flow, abajo al centro

    def test_the_card_rises_above_the_bar_centered(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.BAR, key, 1.0, "rise")
            card_w = window_design_size(key)[0] * p.scale - 2 * GLOW * p.scale
            left = p.x + p.dx + GLOW * p.scale
            self.assertAlmostEqual(left + card_w / 2, 960, delta=2, msg=key)
            card_h = window_design_size(key)[1] * p.scale - 2 * GLOW * p.scale
            card_bottom = p.y + GLOW * p.scale + card_h
            self.assertAlmostEqual(card_bottom, 968 - hm.GAP * p.scale, delta=1.5, msg=key)

    def test_the_window_never_covers_the_bar(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.BAR, key, 1.0, "rise")
            self.assertLessEqual(p.y + p.height, 968, key)
            self.assertGreaterEqual(p.y, 0, key)

    def test_the_card_never_leaves_the_top_of_the_screen(self):
        p = hm.help_geometry(AREA, (410, 300, 1100, 64), "vocabulary", 1.0, "rise")
        self.assertGreaterEqual(p.y, 0)
        self.assertLess(p.scale, 1.0)

    def test_it_is_in_the_known_modes(self):
        self.assertEqual(set(hm.MODES), {"side", "drop", "rise", "left", "float"})


class LeftTests(unittest.TestCase):
    WIDGET = (1348, 12, 560, 150)    # el widget de vocabulario, arriba a la derecha

    def test_the_card_hangs_below_with_its_right_edge_on_the_widget(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.WIDGET, key, 1.0, "left")
            card_w = window_design_size(key)[0] * p.scale - 2 * GLOW * p.scale
            right = p.x + p.dx + GLOW * p.scale + card_w
            self.assertAlmostEqual(right, 1348 + 560, delta=2, msg=key)
            self.assertAlmostEqual(
                p.y + p.dy + GLOW * p.scale, 12 + 150 + hm.GAP * p.scale,
                delta=1.5, msg=key
            )

    def test_the_window_stays_inside_the_screen(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.WIDGET, key, 1.0, "left")
            self.assertGreaterEqual(p.x, 0, key)
            self.assertLessEqual(p.x + p.width, 1920, key)
            self.assertGreaterEqual(p.y, 150 + 12, key)

    def test_a_widget_dragged_to_the_left_keeps_the_card_on_screen(self):
        p = hm.help_geometry(AREA, (12, 12, 560, 150), "vocabulary", 1.0, "left")
        self.assertGreaterEqual(p.x + p.dx + GLOW * p.scale, 12 - 1)


class FloatTests(unittest.TestCase):
    PANEL = (134, 120, 1651, 840)   # el panel de grupos, casi toda la pantalla

    def test_the_card_floats_in_the_middle_of_the_panel(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.PANEL, key, 1.0, "float")
            w, h = window_design_size(key)
            card_w = w * p.scale - 2 * GLOW * p.scale
            card_h = h * p.scale - 2 * GLOW * p.scale
            cx = p.x + p.dx + GLOW * p.scale + card_w / 2
            cy = p.y + GLOW * p.scale + card_h / 2
            self.assertAlmostEqual(cx, 134 + 1651 / 2, delta=2, msg=key)
            self.assertAlmostEqual(cy, 120 + 840 / 2, delta=2, msg=key)

    def test_the_window_has_room_to_rise_and_stays_on_screen(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, self.PANEL, key, 1.0, "float")
            self.assertEqual(
                p.height, round(window_design_size(key)[1] * p.scale) + round(hm.FLOAT_RISE * p.scale)
            )
            self.assertGreaterEqual(p.y, 0)
            self.assertLessEqual(p.y + p.height, 1040 + GLOW, key)

    def test_a_point_anchor_centers_on_the_screen(self):
        p = hm.help_geometry(AREA, (960, 520, 0, 0), "groups", 1.0, "float")
        w, _h = window_design_size("groups")
        self.assertAlmostEqual(p.x + w / 2, 960, delta=2)

    def test_the_float_offset_goes_from_below_to_in_place(self):
        self.assertEqual(hm.float_offset(0.0), hm.FLOAT_RISE)
        self.assertEqual(hm.float_offset(1.0), 0)
        self.assertEqual(hm.float_offset(0.5, 2.0), hm.FLOAT_RISE)


class PreviewTests(unittest.TestCase):
    def test_the_sample_bar_starts_at_objectives_without_having_begun(self):
        from core.class_flow_view import PREVIEW_STAGES, preview_view

        view = preview_view()
        self.assertEqual(view.title, "Objectives")
        self.assertEqual(len(view.segments), len(PREVIEW_STAGES))
        self.assertEqual(view.segments[0].status, "current")
        self.assertTrue(all(s.status == "pending" for s in view.segments[1:]))
        self.assertFalse(view.paused or view.finished or view.over)
        self.assertEqual(view.clock, "8:46")


class NeonTests(unittest.TestCase):
    def test_neon_lights_up_holds_while_sliding_and_goes_back_to_normal(self):
        self.assertEqual(hm.neon_level(0), 0.0)
        self.assertEqual(hm.neon_level(hm.NEON_RISE_SECONDS), 1.0)
        self.assertEqual(hm.neon_level(hm.SLIDE_SECONDS), 1.0)
        end = hm.SLIDE_SECONDS + hm.NEON_FADE_SECONDS
        self.assertEqual(hm.neon_level(end), 0.0)
        self.assertEqual(hm.neon_level(5), 0.0)

    def test_neon_only_goes_down_after_the_card_settles(self):
        levels = [hm.neon_level(hm.SLIDE_SECONDS + i * 0.07) for i in range(11)]
        self.assertEqual(levels, sorted(levels, reverse=True))
        self.assertTrue(all(0.0 <= v <= 1.0 for v in levels))

    def test_no_neon_when_closing(self):
        self.assertEqual(hm.neon_level(1.0, 0.0), 0.0)

    def test_the_neon_is_still_animating_until_it_fades(self):
        self.assertTrue(hm.is_animating(hm.SLIDE_SECONDS + 0.3))
        self.assertFalse(hm.is_animating(hm.SLIDE_SECONDS + hm.NEON_FADE_SECONDS + 0.01))


class DimTests(unittest.TestCase):
    def test_other_widgets_dim_in_and_out_with_the_card(self):
        self.assertEqual(hm.dim_factor(0), 0.0)
        self.assertEqual(hm.dim_factor(5), 1.0)
        self.assertEqual(hm.dim_factor(5, hm.CLOSE_SECONDS), 0.0)
        self.assertEqual(hm.dim_factor(HELP_SECONDS), 0.0)

    def test_dimmed_opacity_stays_between_the_original_and_the_dim_level(self):
        self.assertEqual(hm.dimmed_opacity(1.0, 0.0), 1.0)
        self.assertAlmostEqual(hm.dimmed_opacity(1.0, 1.0), hm.DIM_LEVEL)
        self.assertAlmostEqual(hm.dimmed_opacity(0.5, 1.0), 0.5 * hm.DIM_LEVEL)
        self.assertTrue(0.3 <= hm.DIM_LEVEL <= 0.6)

    def test_a_hidden_widget_disappears_completely_and_comes_back(self):
        self.assertEqual(hm.dimmed_opacity(1.0, 1.0, 0.0), 0.0)
        self.assertEqual(hm.dimmed_opacity(1.0, 0.0, 0.0), 1.0)

    def test_the_anchor_hides_nothing_by_default(self):
        self.assertEqual(hm.HelpAnchor(BADGE, "side", (), None).hide, ())


class PlacementTests(unittest.TestCase):
    def test_card_hangs_below_the_badge_aligned_to_its_left_edge(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, BADGE, key, 1.0)
            card_left = p.x + p.dx + GLOW * p.scale
            card_top = p.y + GLOW * p.scale
            self.assertAlmostEqual(card_left, BADGE[0], delta=1.5, msg=key)
            self.assertAlmostEqual(
                card_top, BADGE[1] + BADGE[3] + hm.GAP * p.scale, delta=1.5, msg=key
            )

    def test_same_position_for_every_topic(self):
        tops = {hm.help_geometry(AREA, BADGE, k, 1.0).y for k in TOPICS}
        lefts = {hm.help_geometry(AREA, BADGE, k, 1.0).x for k in TOPICS}
        self.assertEqual(len(tops), 1)
        self.assertEqual(len(lefts), 1)

    def test_it_fits_inside_the_screen_for_every_topic_and_size(self):
        for key in TOPICS:
            for w, h, s in ((1920, 1040, 1.0), (1366, 728, 0.7), (3840, 2080, 2.0)):
                area = (0, 0, w, h)
                badge = (12, 12, round(214 * s), round(56 * s))
                p = hm.help_geometry(area, badge, key, s)
                self.assertGreaterEqual(p.x, 0)
                self.assertGreaterEqual(p.y, 0)
                self.assertLessEqual(p.x + p.width, w + 1, (key, w))
                self.assertLessEqual(p.y + p.height, h - BOTTOM_RESERVE + 2 * GLOW * p.scale, (key, w))

    def test_the_card_never_covers_the_badge(self):
        for key in TOPICS:
            p = hm.help_geometry(AREA, BADGE, key, 1.0)
            self.assertGreaterEqual(p.y + GLOW * p.scale, BADGE[1] + BADGE[3])

    def test_a_dragged_badge_is_followed(self):
        a = hm.help_geometry(AREA, (12, 12, 214, 56), "timer", 1.0)
        b = hm.help_geometry(AREA, (600, 300, 214, 56), "timer", 1.0)
        self.assertEqual((b.x + b.dx) - (a.x + a.dx), 588)
        self.assertEqual(b.y - a.y, 288)

    def test_a_badge_near_the_right_edge_shifts_the_card_left(self):
        p = hm.help_geometry(AREA, (1800, 12, 214, 56), "timer", 1.0)
        self.assertLessEqual(p.x + p.width, 1920)

    def test_it_shrinks_when_there_is_little_room(self):
        p = hm.help_geometry(AREA, (12, 800, 214, 56), "vocabulary", 1.0)
        self.assertLess(p.scale, 1.0)
        self.assertGreaterEqual(p.scale, hm.MIN_SCALE)


if __name__ == "__main__":
    unittest.main()
