import unittest

from core.group_timeline import (
    MAX_TOTAL,
    NAME_FADE,
    NAME_GAP,
    Timeline,
    ease_in_out_cubic,
)


class EasingTests(unittest.TestCase):
    def test_starts_at_zero_and_ends_at_one(self):
        self.assertEqual(ease_in_out_cubic(0), 0)
        self.assertAlmostEqual(ease_in_out_cubic(0.5), 0.5)
        self.assertEqual(ease_in_out_cubic(1), 1)

    def test_it_never_leaves_the_zero_to_one_range(self):
        self.assertEqual(ease_in_out_cubic(-3), 0)
        self.assertEqual(ease_in_out_cubic(7), 1)

    def test_it_only_goes_up(self):
        values = [ease_in_out_cubic(n / 50) for n in range(51)]
        self.assertEqual(values, sorted(values))


class TimelineTests(unittest.TestCase):
    def test_a_box_is_hidden_before_its_turn(self):
        timeline = Timeline([4, 4, 4])
        state = timeline.state_at(1, timeline.starts[1] - 0.01)
        self.assertFalse(state.visible)
        self.assertEqual(state.box_alpha, 0.0)
        self.assertEqual(state.slide, 0.0)

    def test_the_first_box_starts_at_zero(self):
        self.assertEqual(Timeline([4]).starts[0], 0.0)

    def test_a_box_appears_at_the_center_and_ends_in_place(self):
        timeline = Timeline([4, 4, 4])
        start = timeline.starts[0]
        first = timeline.state_at(0, start + 0.01)
        self.assertTrue(first.visible)
        self.assertEqual(first.slide, 0.0)
        final = timeline.state_at(0, timeline.total + 5)
        self.assertEqual(final.box_alpha, 1.0)
        self.assertEqual(final.slide, 1.0)
        self.assertTrue(all(alpha == 1.0 for alpha in final.line_alphas))

    def test_names_come_in_one_after_another(self):
        timeline = Timeline([4])
        for time in (0.5, 1.0, 1.3, 1.8):
            alphas = timeline.state_at(0, time).line_alphas
            self.assertEqual(list(alphas), sorted(alphas, reverse=True))

    def test_every_name_is_fully_visible_before_the_box_moves(self):
        timeline = Timeline([5, 4, 4])
        for index in range(3):
            state = timeline.state_at(index, timeline.starts[index] + timeline.slide_starts[index])
            self.assertTrue(all(alpha == 1.0 for alpha in state.line_alphas))
            self.assertAlmostEqual(state.slide, 0.0, places=6)
            
    def test_there_is_time_to_read_before_the_box_moves(self):
        timeline = Timeline([4])  # sin acelerar
        last_name_done = timeline.name_delay + 3 * timeline.name_gap + timeline.name_fade
        self.assertGreaterEqual(timeline.slide_starts[0] - last_name_done, 0.9)

    def test_boxes_move_to_their_place_in_order(self):
        timeline = Timeline([4] * 6)
        for index in range(5):
            self.assertLess(timeline.starts[index], timeline.starts[index + 1])
            self.assertLess(
                timeline.starts[index] + timeline.slide_starts[index],
                timeline.starts[index + 1] + timeline.slide_starts[index + 1],
            )

    def test_the_next_box_enters_while_the_previous_one_is_still_sliding(self):
        timeline = Timeline([4, 4])
        slide_end = timeline.starts[0] + timeline.slide_starts[0] + timeline.slide_time
        self.assertLess(timeline.starts[1], slide_end)

    def test_a_short_animation_is_not_accelerated(self):
        timeline = Timeline([4, 4, 4])
        self.assertEqual(timeline.scale, 1.0)

    def test_a_long_animation_is_accelerated_to_the_maximum(self):
        timeline = Timeline([6] * 9)
        self.assertLess(timeline.scale, 1.0)
        self.assertAlmostEqual(timeline.total, MAX_TOTAL)

    def test_everything_is_finished_by_the_total_time(self):
        for lines in ([4] * 2, [4] * 6, [7] * 9):
            timeline = Timeline(lines)
            for index in range(len(lines)):
                state = timeline.state_at(index, timeline.total)
                self.assertEqual(state.slide, 1.0)
                self.assertTrue(all(alpha == 1.0 for alpha in state.line_alphas))

    def test_no_groups_has_no_total(self):
        timeline = Timeline([])
        self.assertEqual(timeline.total, 0.0)

    def test_constants_leave_room_for_each_name(self):
        self.assertGreater(NAME_FADE, 0.3)
        self.assertGreater(NAME_GAP, 0.15)


if __name__ == "__main__":
    unittest.main()