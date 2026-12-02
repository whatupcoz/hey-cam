import unittest

from core import pill_bar as pb
from modules.timer.timer_logic import CountdownTimer

IDLE = CountdownTimer.IDLE
RUNNING = CountdownTimer.RUNNING
PAUSED = CountdownTimer.PAUSED
FINISHED = CountdownTimer.FINISHED


class TimerPillModeTests(unittest.TestCase):
    def test_starts_small(self):
        mode = pb.TimerPillMode()
        self.assertEqual(mode.update(IDLE, 0), pb.SMALL)

    def test_idle_with_default_time_stays_small(self):
        mode = pb.TimerPillMode()
        for now in range(10):
            self.assertEqual(mode.update(IDLE, now), pb.SMALL)

    def test_setting_a_time_makes_it_large_before_starting(self):
        mode = pb.TimerPillMode()
        mode.arm()
        self.assertEqual(mode.update(IDLE, 0), pb.LARGE)

    def test_running_makes_it_large_by_itself(self):
        mode = pb.TimerPillMode()
        self.assertEqual(mode.update(RUNNING, 0), pb.LARGE)

    def test_paused_stays_large(self):
        mode = pb.TimerPillMode()
        mode.update(RUNNING, 0)
        self.assertEqual(mode.update(PAUSED, 1), pb.LARGE)

    def test_reset_makes_it_small_again(self):
        mode = pb.TimerPillMode()
        mode.arm()
        mode.disarm()
        self.assertEqual(mode.update(IDLE, 0), pb.SMALL)

    def test_idle_after_arm_stays_large_until_reset(self):
        mode = pb.TimerPillMode()
        mode.arm()
        for now in range(10):
            self.assertEqual(mode.update(IDLE, now), pb.LARGE)

    def test_finished_holds_then_shrinks(self):
        mode = pb.TimerPillMode(hold=5)
        mode.update(RUNNING, 0)
        self.assertEqual(mode.update(FINISHED, 100), pb.LARGE)
        self.assertEqual(mode.update(FINISHED, 104.9), pb.LARGE)
        self.assertEqual(mode.update(FINISHED, 105), pb.SMALL)

    def test_stays_small_after_shrinking_while_still_finished(self):
        mode = pb.TimerPillMode(hold=5)
        mode.update(RUNNING, 0)
        mode.update(FINISHED, 100)
        mode.update(FINISHED, 106)
        self.assertEqual(mode.update(FINISHED, 200), pb.SMALL)

    def test_adding_time_after_finish_makes_it_large_again(self):
        mode = pb.TimerPillMode(hold=5)
        mode.update(RUNNING, 0)
        mode.update(FINISHED, 100)
        mode.update(FINISHED, 106)
        self.assertEqual(mode.update(PAUSED, 107), pb.LARGE)

    def test_starting_again_after_finish_makes_it_large(self):
        mode = pb.TimerPillMode(hold=5)
        mode.update(RUNNING, 0)
        mode.update(FINISHED, 100)
        mode.update(FINISHED, 106)
        self.assertEqual(mode.update(RUNNING, 110), pb.LARGE)

    def test_finish_clock_restarts_for_a_second_finish(self):
        mode = pb.TimerPillMode(hold=5)
        mode.update(RUNNING, 0)
        mode.update(FINISHED, 100)
        mode.update(IDLE, 101)
        mode.arm()
        mode.update(RUNNING, 102)
        self.assertEqual(mode.update(FINISHED, 200), pb.LARGE)
        self.assertEqual(mode.update(FINISHED, 204), pb.LARGE)
        self.assertEqual(mode.update(FINISHED, 205), pb.SMALL)


class EasingTests(unittest.TestCase):
    def test_ease_endpoints(self):
        self.assertEqual(pb.ease(0), 0)
        self.assertEqual(pb.ease(1), 1)

    def test_ease_is_clamped(self):
        self.assertEqual(pb.ease(-3), 0)
        self.assertEqual(pb.ease(5), 1)

    def test_ease_midpoint(self):
        self.assertAlmostEqual(pb.ease(0.5), 0.5)

    def test_advance_grows_toward_large(self):
        value = pb.advance(0.0, pb.LARGE, 0.1)
        self.assertGreater(value, 0.0)
        self.assertLess(value, 1.0)

    def test_advance_reaches_large_and_stops(self):
        value = 0.0
        for _ in range(100):
            value = pb.advance(value, pb.LARGE, 0.05)
        self.assertEqual(value, 1.0)

    def test_advance_shrinks_toward_small(self):
        value = pb.advance(1.0, pb.SMALL, 0.1)
        self.assertLess(value, 1.0)
        self.assertGreater(value, 0.0)

    def test_advance_reaches_small_and_stops(self):
        value = 1.0
        for _ in range(100):
            value = pb.advance(value, pb.SMALL, 0.05)
        self.assertEqual(value, 0.0)

    def test_advance_ignores_negative_time(self):
        self.assertEqual(pb.advance(0.4, pb.LARGE, -1), 0.4)

    def test_full_transition_takes_the_configured_time(self):
        value, elapsed = 0.0, 0.0
        while value < 1.0:
            value = pb.advance(value, pb.LARGE, 0.01)
            elapsed += 0.01
        self.assertAlmostEqual(elapsed, pb.TRANSITION_SECONDS, delta=0.02)


class LayoutTests(unittest.TestCase):
    WIDTHS = [96, 132, 132, 48]

    def test_small_timer_size(self):
        timer, _, _ = pb.compute_layout(0, self.WIDTHS)
        self.assertEqual((timer.w, timer.h), pb.TIMER_SMALL)

    def test_large_timer_size(self):
        timer, _, _ = pb.compute_layout(1, self.WIDTHS)
        self.assertEqual((timer.w, timer.h), pb.TIMER_LARGE)

    def test_other_pills_move_right_when_timer_grows(self):
        _, small, _ = pb.compute_layout(0, self.WIDTHS)
        _, large, _ = pb.compute_layout(1, self.WIDTHS)
        for a, b in zip(small, large):
            self.assertGreater(b.x, a.x)

    def test_other_pills_return_when_timer_shrinks(self):
        _, before, _ = pb.compute_layout(0, self.WIDTHS)
        _, after, _ = pb.compute_layout(0.0, self.WIDTHS)
        self.assertEqual(before, after)

    def test_shift_equals_the_growth_of_the_timer(self):
        small_timer, small, _ = pb.compute_layout(0, self.WIDTHS)
        large_timer, large, _ = pb.compute_layout(1, self.WIDTHS)
        growth = large_timer.w - small_timer.w
        self.assertEqual(large[0].x - small[0].x, growth)

    def test_pills_never_overlap(self):
        for progress in (0, 0.25, 0.5, 0.75, 1):
            timer, others, _ = pb.compute_layout(progress, self.WIDTHS)
            rects = [timer] + others
            for left, right in zip(rects, rects[1:]):
                self.assertGreaterEqual(right.x, left.x + left.w + pb.GAP)

    def test_everything_fits_inside_the_bar(self):
        for progress in (0, 0.5, 1):
            timer, others, (width, height) = pb.compute_layout(progress, self.WIDTHS)
            for rect in [timer] + others:
                self.assertGreaterEqual(rect.x, 0)
                self.assertGreaterEqual(rect.y, 0)
                self.assertLessEqual(rect.x + rect.w, width)
                self.assertLessEqual(rect.y + rect.h, height)

    def test_bar_height_is_the_same_in_every_state(self):
        heights = {pb.compute_layout(p, self.WIDTHS)[2][1] for p in (0, 0.5, 1)}
        self.assertEqual(len(heights), 1)

    def test_timer_top_edge_never_moves(self):
        tops = {pb.compute_layout(p, self.WIDTHS)[0].y for p in (0, 0.3, 0.7, 1)}
        self.assertEqual(tops, {pb.MARGIN})

    def test_small_state_has_every_pill_on_the_same_top_edge(self):
        timer, others, _ = pb.compute_layout(0, self.WIDTHS)
        for rect in others:
            self.assertEqual(rect.y, timer.y)

    def test_other_pills_center_on_the_timer(self):
        for progress in (0, 0.5, 1):
            timer, others, _ = pb.compute_layout(progress, self.WIDTHS)
            for rect in others:
                self.assertAlmostEqual(
                    rect.y + rect.h / 2, timer.y + timer.h / 2, delta=1
                )

    def test_bar_is_wider_when_timer_is_large(self):
        _, _, small = pb.compute_layout(0, self.WIDTHS)
        _, _, large = pb.compute_layout(1, self.WIDTHS)
        self.assertGreater(large[0], small[0])

    def test_with_no_other_pills(self):
        timer, others, (width, _) = pb.compute_layout(0, [])
        self.assertEqual(others, [])
        self.assertEqual(width, timer.w + 2 * pb.MARGIN)


if __name__ == "__main__":
    unittest.main()