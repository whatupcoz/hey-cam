import unittest

from modules.vocabulary.vocabulary_timeline import (
    ENTER_START_SCALE,
    SLIDE_DISTANCE,
    clamp01,
    ease_in_out_cubic,
    ease_out_cubic,
    fade_in_alpha,
    lerp,
    slide_frame,
    slide_progress,
    spotlight_frame,
)

TOTAL = 10.0


class EasingTests(unittest.TestCase):
    def test_clamp01(self):
        self.assertEqual(clamp01(-3), 0.0)
        self.assertEqual(clamp01(0.4), 0.4)
        self.assertEqual(clamp01(7), 1.0)

    def test_lerp(self):
        self.assertAlmostEqual(lerp(0, 10, 0.25), 2.5)
        self.assertAlmostEqual(lerp(10, 0, 0.5), 5.0)
        self.assertAlmostEqual(lerp(3, 3, 0.7), 3.0)

    def test_ease_out_cubic_endpoints_and_range(self):
        self.assertEqual(ease_out_cubic(0), 0.0)
        self.assertEqual(ease_out_cubic(1), 1.0)
        self.assertEqual(ease_out_cubic(-1), 0.0)
        self.assertEqual(ease_out_cubic(2), 1.0)
        self.assertAlmostEqual(ease_out_cubic(0.5), 0.875)

    def test_ease_in_out_cubic_endpoints_and_midpoint(self):
        self.assertEqual(ease_in_out_cubic(0), 0.0)
        self.assertAlmostEqual(ease_in_out_cubic(0.5), 0.5)
        self.assertEqual(ease_in_out_cubic(1), 1.0)
        self.assertEqual(ease_in_out_cubic(-1), 0.0)
        self.assertEqual(ease_in_out_cubic(2), 1.0)
        self.assertAlmostEqual(ease_in_out_cubic(0.25), 0.0625)

    def test_easing_functions_only_go_up(self):
        for function in (ease_out_cubic, ease_in_out_cubic):
            values = [function(n / 50) for n in range(51)]
            self.assertEqual(values, sorted(values))


class SpotlightTests(unittest.TestCase):
    def test_the_card_starts_invisible_and_smaller(self):
        frame = spotlight_frame(0.0, TOTAL)
        self.assertEqual(frame.alpha, 0.0)
        self.assertAlmostEqual(frame.scale, ENTER_START_SCALE)
        self.assertEqual(frame.travel, 0.0)
        self.assertEqual(frame.handoff_alpha, 0.0)

    def test_the_card_is_fully_visible_in_the_middle(self):
        frame = spotlight_frame(5.0, TOTAL)
        self.assertAlmostEqual(frame.alpha, 1.0)
        self.assertAlmostEqual(frame.scale, 1.0)
        self.assertEqual(frame.travel, 0.0)
        self.assertEqual(frame.handoff_alpha, 0.0)

    def test_the_card_ends_on_the_small_widget(self):
        frame = spotlight_frame(TOTAL, TOTAL)
        self.assertAlmostEqual(frame.travel, 1.0)
        self.assertAlmostEqual(frame.alpha, 0.0)
        self.assertAlmostEqual(frame.handoff_alpha, 1.0)

    def test_halfway_through_the_exit(self):
        frame = spotlight_frame(TOTAL - 0.35, TOTAL)
        self.assertAlmostEqual(frame.travel, 0.5, places=6)
        self.assertAlmostEqual(frame.alpha, 1 - (0.1 / 0.6), places=6)
        self.assertAlmostEqual(frame.handoff_alpha, 0.0, places=6)

    def test_the_card_travels_only_in_the_last_stretch(self):
        self.assertEqual(spotlight_frame(TOTAL - 0.8, TOTAL).travel, 0.0)
        self.assertGreater(spotlight_frame(TOTAL - 0.5, TOTAL).travel, 0.0)

    def test_travel_and_handoff_never_go_backwards(self):
        frames = [spotlight_frame(n / 10, TOTAL) for n in range(0, 101)]
        travels = [frame.travel for frame in frames]
        handoffs = [frame.handoff_alpha for frame in frames]
        self.assertEqual(travels, sorted(travels))
        self.assertEqual(handoffs, sorted(handoffs))

    def test_values_stay_in_range(self):
        for n in range(-4, 61):
            frame = spotlight_frame(n / 4, TOTAL)
            self.assertGreaterEqual(frame.alpha, 0.0)
            self.assertLessEqual(frame.alpha, 1.0)
            self.assertGreaterEqual(frame.travel, 0.0)
            self.assertLessEqual(frame.travel, 1.0)
            self.assertGreaterEqual(frame.handoff_alpha, 0.0)
            self.assertLessEqual(frame.handoff_alpha, 1.0)
            self.assertGreaterEqual(frame.scale, ENTER_START_SCALE - 1e-9)
            self.assertLessEqual(frame.scale, 1.0 + 1e-9)

    def test_negative_time_is_treated_as_zero(self):
        self.assertEqual(spotlight_frame(-3.0, TOTAL), spotlight_frame(0.0, TOTAL))

    def test_after_the_end_the_card_is_gone(self):
        frame = spotlight_frame(15.0, TOTAL)
        self.assertEqual(frame.travel, 1.0)
        self.assertEqual(frame.alpha, 0.0)
        self.assertEqual(frame.handoff_alpha, 1.0)


class SlideTests(unittest.TestCase):
    def test_slide_progress(self):
        self.assertEqual(slide_progress(0.0), 0.0)
        self.assertAlmostEqual(slide_progress(0.25), 0.5)
        self.assertEqual(slide_progress(0.5), 1.0)
        self.assertEqual(slide_progress(9.0), 1.0)
        self.assertEqual(slide_progress(-1.0), 0.0)

    def test_slide_starts_with_the_old_word_in_place(self):
        frame = slide_frame(0.0)
        self.assertAlmostEqual(frame.old_offset, 0.0)
        self.assertAlmostEqual(frame.old_alpha, 1.0)
        self.assertAlmostEqual(frame.new_offset, SLIDE_DISTANCE)
        self.assertAlmostEqual(frame.new_alpha, 0.0)

    def test_slide_ends_with_the_new_word_in_place(self):
        frame = slide_frame(1.0)
        self.assertAlmostEqual(frame.old_offset, -SLIDE_DISTANCE)
        self.assertAlmostEqual(frame.old_alpha, 0.0)
        self.assertAlmostEqual(frame.new_offset, 0.0)
        self.assertAlmostEqual(frame.new_alpha, 1.0)

    def test_old_word_leaves_left_and_new_one_comes_from_the_right(self):
        for progress in (0.1, 0.3, 0.5, 0.7, 0.9):
            frame = slide_frame(progress)
            self.assertLess(frame.old_offset, 0.0)
            self.assertGreater(frame.new_offset, 0.0)

    def test_the_crossfade_always_adds_up_to_one(self):
        for n in range(0, 11):
            frame = slide_frame(n / 10)
            self.assertAlmostEqual(frame.old_alpha + frame.new_alpha, 1.0)

    def test_fade_in(self):
        self.assertEqual(fade_in_alpha(0.0), 0.0)
        self.assertEqual(fade_in_alpha(-1.0), 0.0)
        self.assertAlmostEqual(fade_in_alpha(0.2), 0.875)
        self.assertEqual(fade_in_alpha(0.4), 1.0)
        self.assertEqual(fade_in_alpha(9.0), 1.0)


if __name__ == "__main__":
    unittest.main()