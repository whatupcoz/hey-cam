import random
import unittest

from core.group_timeline import (
    CHOICES,
    DEAL_GAP,
    DEAL_MAX_TOTAL,
    DEAL_NAME_FADE,
    DEFAULT_CHOICE,
    FLY_MAX_TOTAL,
    INTRO_TIME,
    LABELS,
    SLIDE_MAX_TOTAL,
    SLIDE_NAME_FADE,
    SLIDE_NAME_GAP,
    STYLES,
    DealTimeline,
    FlyTimeline,
    SlideTimeline,
    deal_order,
    intro_alpha,
    intro_progress,
    ease_in_out_cubic,
    make_timeline,
    resolve_style,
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


class SlideTimelineTests(unittest.TestCase):
    def test_a_box_is_hidden_before_its_turn(self):
        timeline = SlideTimeline([4, 4, 4])
        state = timeline.state_at(1, timeline.starts[1] - 0.01)
        self.assertFalse(state.visible)
        self.assertEqual(state.box_alpha, 0.0)
        self.assertEqual(state.slide, 0.0)

    def test_the_first_box_starts_at_zero(self):
        self.assertEqual(SlideTimeline([4]).starts[0], 0.0)

    def test_a_box_appears_at_the_center_and_ends_in_place(self):
        timeline = SlideTimeline([4, 4, 4])
        start = timeline.starts[0]
        first = timeline.state_at(0, start + 0.01)
        self.assertTrue(first.visible)
        self.assertEqual(first.slide, 0.0)
        final = timeline.state_at(0, timeline.total + 5)
        self.assertEqual(final.box_alpha, 1.0)
        self.assertEqual(final.slide, 1.0)
        self.assertTrue(all(alpha == 1.0 for alpha in final.line_alphas))

    def test_names_come_in_one_after_another(self):
        timeline = SlideTimeline([4])
        for time in (0.5, 1.0, 1.3, 1.8):
            alphas = timeline.state_at(0, time).line_alphas
            self.assertEqual(list(alphas), sorted(alphas, reverse=True))

    def test_every_name_is_fully_visible_before_the_box_moves(self):
        timeline = SlideTimeline([5, 4, 4])
        for index in range(3):
            state = timeline.state_at(index, timeline.starts[index] + timeline.slide_starts[index])
            self.assertTrue(all(alpha == 1.0 for alpha in state.line_alphas))
            self.assertAlmostEqual(state.slide, 0.0, places=6)
            
    def test_there_is_time_to_read_before_the_box_moves(self):
        timeline = SlideTimeline([4])  # sin acelerar
        last_name_done = timeline.name_delay + 3 * timeline.name_gap + timeline.name_fade
        self.assertGreaterEqual(timeline.slide_starts[0] - last_name_done, 0.15)

    def test_boxes_move_to_their_place_in_order(self):
        timeline = SlideTimeline([4] * 6)
        for index in range(5):
            self.assertLess(timeline.starts[index], timeline.starts[index + 1])
            self.assertLess(
                timeline.starts[index] + timeline.slide_starts[index],
                timeline.starts[index + 1] + timeline.slide_starts[index + 1],
            )

    def test_the_next_box_enters_while_the_previous_one_is_still_sliding(self):
        timeline = SlideTimeline([4, 4])
        slide_end = timeline.starts[0] + timeline.slide_starts[0] + timeline.slide_time
        self.assertLess(timeline.starts[1], slide_end)

    def test_a_short_animation_is_not_accelerated(self):
        timeline = SlideTimeline([4, 4, 4])
        self.assertEqual(timeline.scale, 1.0)

    def test_a_long_animation_is_accelerated_to_the_maximum(self):
        timeline = SlideTimeline([6] * 9)
        self.assertLess(timeline.scale, 1.0)
        self.assertAlmostEqual(timeline.total, SLIDE_MAX_TOTAL)

    def test_everything_is_finished_by_the_total_time(self):
        for lines in ([4] * 2, [4] * 6, [7] * 9):
            timeline = SlideTimeline(lines)
            for index in range(len(lines)):
                state = timeline.state_at(index, timeline.total)
                self.assertEqual(state.slide, 1.0)
                self.assertTrue(all(alpha == 1.0 for alpha in state.line_alphas))

    def test_no_groups_has_no_total(self):
        timeline = SlideTimeline([])
        self.assertEqual(timeline.total, 0.0)

    def test_constants_leave_room_for_each_name(self):
        self.assertGreaterEqual(SLIDE_NAME_FADE, 0.3)
        self.assertGreater(SLIDE_NAME_GAP, 0.1)


class DealTimelineTests(unittest.TestCase):
    def test_a_box_is_hidden_before_its_turn(self):
        timeline = DealTimeline([3, 3, 3])
        state = timeline.state_at(1, timeline.starts[1] - 0.01)
        self.assertFalse(state.visible)
        self.assertEqual(state.box_alpha, 0.0)

    def test_the_first_box_starts_at_zero(self):
        self.assertEqual(DealTimeline([3]).starts[0], 0.0)

    def test_boxes_appear_in_order_and_always_in_place(self):
        timeline = DealTimeline([3] * 6)
        for index in range(5):
            self.assertLess(timeline.starts[index], timeline.starts[index + 1])
        for time in (0.0, 0.5, 2.0, timeline.total):
            for index in range(6):
                self.assertEqual(timeline.state_at(index, time).slide, 1.0)

    def test_all_boxes_are_full_and_empty_before_the_first_name(self):
        timeline = DealTimeline([3] * 8)
        first_name = min(row[1] for row in timeline.name_starts)
        self.assertGreaterEqual(first_name, timeline.boxes_done)
        for index in range(8):
            state = timeline.state_at(index, first_name - 0.001)
            self.assertEqual(state.box_alpha, 1.0)
            self.assertEqual(state.line_alphas[0], 1.0)           # el título
            self.assertTrue(all(a == 0.0 for a in state.line_alphas[1:]))

    def test_names_are_dealt_one_member_per_team_at_a_time(self):
        timeline = DealTimeline([3, 3, 3])
        firsts = [timeline.name_starts[i][1] for i in range(3)]
        seconds = [timeline.name_starts[i][2] for i in range(3)]
        self.assertEqual(firsts, sorted(firsts))
        self.assertLess(max(firsts), min(seconds))

    def test_names_come_in_one_after_another(self):
        timeline = DealTimeline([4])
        starts = timeline.name_starts[0][1:]
        self.assertEqual(starts, sorted(starts))
        for first, second in zip(starts, starts[1:]):
            self.assertAlmostEqual(second - first, DEAL_GAP)

    def test_teams_with_fewer_names_are_skipped_without_gaps(self):
        timeline = DealTimeline([3, 2, 3])  # el equipo del medio tiene un solo nombre
        order = sorted(
            (timeline.name_starts[i][line], i, line)
            for i, lines in enumerate([3, 2, 3])
            for line in range(1, lines)
        )
        self.assertEqual([(i, line) for _, i, line in order],
                         [(0, 1), (1, 1), (2, 1), (0, 2), (2, 2)])

    def test_everything_is_finished_by_the_total_time(self):
        for lines in ([3] * 2, [3] * 6, [7] * 9):
            timeline = DealTimeline(lines)
            for index in range(len(lines)):
                state = timeline.state_at(index, timeline.total)
                self.assertEqual(state.box_alpha, 1.0)
                self.assertTrue(all(alpha == 1.0 for alpha in state.line_alphas))

    def test_a_typical_class_is_short(self):
        timeline = DealTimeline([3] * 4)  # 4 equipos de 2
        self.assertEqual(timeline.scale, 1.0)
        self.assertLess(timeline.total, 5.0)

    def test_a_long_animation_is_accelerated_to_the_maximum(self):
        timeline = DealTimeline([7] * 9)
        self.assertLess(timeline.scale, 1.0)
        self.assertAlmostEqual(timeline.total, DEAL_MAX_TOTAL)

    def test_no_groups_has_no_total(self):
        timeline = DealTimeline([])
        self.assertEqual(timeline.total, 0.0)

    def test_boxes_without_names_finish_with_the_boxes(self):
        timeline = DealTimeline([1, 1])
        self.assertAlmostEqual(timeline.total, timeline.boxes_done)

    def test_constants_leave_room_for_each_name(self):
        self.assertGreater(DEAL_NAME_FADE, 0.25)
        self.assertGreater(DEAL_GAP, 0.1)


class FlyTimelineTests(unittest.TestCase):
    def test_deal_order_is_one_member_per_team_at_a_time(self):
        self.assertEqual(
            deal_order([3, 2, 3]), [(0, 1), (1, 1), (2, 1), (0, 2), (2, 2)]
        )
        self.assertEqual(deal_order([]), [])
        self.assertEqual(deal_order([1, 1]), [])

    def test_boxes_are_full_and_empty_before_the_first_name_leaves(self):
        timeline = FlyTimeline([3] * 8)
        first = min(row[1] for row in timeline.name_starts)
        self.assertGreaterEqual(first, timeline.boxes_done)
        for index in range(8):
            state = timeline.state_at(index, first - 0.001)
            self.assertEqual(state.box_alpha, 1.0)
            self.assertTrue(all(p == 0.0 for p in state.line_progress[1:]))
            self.assertTrue(all(a == 0.0 for a in state.line_alphas[1:]))

    def test_a_name_flies_from_the_center_to_its_place(self):
        timeline = FlyTimeline([3])
        start = timeline.name_starts[0][1]
        before = timeline.state_at(0, start)
        middle = timeline.state_at(0, start + timeline.fly_time / 2)
        after = timeline.state_at(0, start + timeline.fly_time)
        self.assertEqual(before.line_progress[1], 0.0)
        self.assertTrue(0.0 < middle.line_progress[1] < 1.0)
        self.assertEqual(after.line_progress[1], 1.0)

    def test_progress_only_goes_forward(self):
        timeline = FlyTimeline([3, 3])
        values = [
            timeline.state_at(1, n * timeline.total / 100).line_progress[2]
            for n in range(101)
        ]
        self.assertEqual(values, sorted(values))

    def test_a_name_is_fully_visible_well_before_it_lands(self):
        timeline = FlyTimeline([3])
        start = timeline.name_starts[0][1]
        state = timeline.state_at(0, start + timeline.fly_time * 0.5)
        self.assertEqual(state.line_alphas[1], 1.0)
        self.assertLess(state.line_progress[1], 1.0)

    def test_names_take_off_one_after_another_in_deal_order(self):
        timeline = FlyTimeline([3, 3, 3])
        order = deal_order([3, 3, 3])
        starts = [timeline.name_starts[i][line] for i, line in order]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(len(set(starts)), len(starts))

    def test_everything_is_in_place_by_the_total_time(self):
        for lines in ([3] * 2, [3] * 6, [7] * 9):
            timeline = FlyTimeline(lines)
            for index in range(len(lines)):
                state = timeline.state_at(index, timeline.total)
                self.assertEqual(state.box_alpha, 1.0)
                self.assertTrue(all(p == 1.0 for p in state.line_progress))
                self.assertTrue(all(a == 1.0 for a in state.line_alphas))

    def test_a_typical_class_is_short_and_a_huge_one_is_accelerated(self):
        self.assertLess(FlyTimeline([3] * 4).total, 5.0)
        big = FlyTimeline([7] * 9)
        self.assertLess(big.scale, 1.0)
        self.assertAlmostEqual(big.total, FLY_MAX_TOTAL)

    def test_the_other_animations_do_not_report_progress(self):
        self.assertEqual(DealTimeline([3, 3]).state_at(0, 1.0).line_progress, ())
        self.assertEqual(SlideTimeline([3, 3]).state_at(0, 1.0).line_progress, ())

    def test_no_groups_has_no_total(self):
        self.assertEqual(FlyTimeline([]).total, 0.0)


class IntroTests(unittest.TestCase):
    def test_the_intro_is_short(self):
        self.assertGreater(INTRO_TIME, 0)
        self.assertLessEqual(INTRO_TIME, 1.5)

    def test_progress_goes_from_zero_to_one_and_then_ends(self):
        self.assertEqual(intro_progress(0.0), 0.0)
        self.assertAlmostEqual(intro_progress(INTRO_TIME / 2), 0.5)
        self.assertIsNone(intro_progress(INTRO_TIME))
        self.assertIsNone(intro_progress(INTRO_TIME + 3))

    def test_no_intro_when_its_duration_is_zero(self):
        self.assertIsNone(intro_progress(0.0, 0))
        self.assertIsNone(intro_progress(0.3, 0))

    def test_it_fades_in_and_out(self):
        self.assertEqual(intro_alpha(0.0), 0.0)
        self.assertEqual(intro_alpha(0.5), 1.0)
        self.assertEqual(intro_alpha(1.0), 0.0)
        values = [intro_alpha(n / 100) for n in range(0, 51)]
        self.assertEqual(values, sorted(values))


class ChoiceTests(unittest.TestCase):
    def test_every_choice_has_a_label_and_random_is_the_default(self):
        self.assertEqual(DEFAULT_CHOICE, "random")
        self.assertEqual(set(CHOICES), set(LABELS))
        self.assertEqual(CHOICES, ("random",) + STYLES)

    def test_a_fixed_choice_is_respected(self):
        for style in STYLES:
            for last in (None, "deal", "slide"):
                self.assertEqual(resolve_style(style, last), style)

    def test_random_never_repeats_the_previous_style(self):
        rng = random.Random(1)
        last = None
        for _ in range(50):
            style = resolve_style("random", last, rng)
            self.assertIn(style, STYLES)
            self.assertNotEqual(style, last)
            last = style

    def test_random_uses_both_styles(self):
        rng = random.Random(2)
        seen = {resolve_style("random", None, rng) for _ in range(30)}
        self.assertEqual(seen, set(STYLES))

    def test_an_unknown_choice_acts_like_random(self):
        self.assertIn(resolve_style("nonsense", None, random.Random(3)), STYLES)

    def test_make_timeline_builds_the_right_one(self):
        self.assertIsInstance(make_timeline("slide", [4, 4]), SlideTimeline)
        self.assertIsInstance(make_timeline("deal", [4, 4]), DealTimeline)
        self.assertIsInstance(make_timeline("fly", [4, 4]), FlyTimeline)
        self.assertIsInstance(make_timeline("???", [4, 4]), DealTimeline)

    def test_both_timelines_share_the_same_interface(self):
        for style in STYLES:
            timeline = make_timeline(style, [3, 3, 3])
            self.assertGreater(timeline.total, 0)
            state = timeline.state_at(0, timeline.total)
            self.assertEqual(state.slide, 1.0)
            self.assertEqual(state.box_alpha, 1.0)


if __name__ == "__main__":
    unittest.main()
