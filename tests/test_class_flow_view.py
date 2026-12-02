import unittest

from core.class_flow_view import FINISHED_TITLE, build_bar_view, format_clock
from core.class_plan import ClassPlan, Stage, default_plan
from core.class_scheduler import (
    ADJUSTED,
    AHEAD,
    DEFICIT,
    ON_TRACK,
    schedule,
)

M = 60
PLAN = default_plan()
OBJ, WARM, EXPO, ANAL, CTRL, FREE, FINAL = range(7)


def view(elapsed_min, index, started_min, skipped=(), paused=False):
    sched = schedule(PLAN, elapsed_min * M, index, started_min * M, skipped)
    return build_bar_view(sched, paused)


class FormatClockTests(unittest.TestCase):
    def test_cases(self):
        cases = [(0, "0:00"), (5, "0:05"), (60, "1:00"), (900, "15:00"),
                 (3599, "59:59"), (3600, "1:00:00"), (3905, "1:05:05"),
                 (-4, "0:00")]
        for seconds, expected in cases:
            with self.subTest(seconds=seconds):
                self.assertEqual(format_clock(seconds), expected)

    def test_floats_are_truncated(self):
        self.assertEqual(format_clock(59.9), "0:59")


class OnTrackTests(unittest.TestCase):
    def test_title_clock_and_state(self):
        v = view(31, ANAL, 30)
        self.assertEqual(v.title, "Analysis")
        self.assertEqual(v.clock, "19:00")
        self.assertEqual(v.state, ON_TRACK)
        self.assertEqual(v.status_text, "")
        self.assertFalse(v.over)
        self.assertFalse(v.paused)
        self.assertFalse(v.finished)

    def test_segments_follow_the_plan(self):
        v = view(31, ANAL, 30)
        self.assertEqual(len(v.segments), 7)
        self.assertEqual([s.name for s in v.segments],
                         [s.name for s in PLAN.stages])
        self.assertEqual([s.status for s in v.segments],
                         ["done", "done", "done", "current",
                          "pending", "pending", "pending"])
        self.assertEqual([s.essential for s in v.segments],
                         [False, False, False, True, False, True, True])

    def test_fill_of_each_segment(self):
        v = view(40, ANAL, 30)
        fills = [s.fill for s in v.segments]
        self.assertEqual(fills[:3], [1.0, 1.0, 1.0])
        self.assertAlmostEqual(fills[ANAL], 0.5)
        self.assertEqual(fills[CTRL:], [0.0, 0.0, 0.0])

    def test_weights_are_the_original_seconds(self):
        v = view(20, EXPO, 20)  # con ajuste: el ancho no cambia
        self.assertEqual([s.weight for s in v.segments],
                         [s.minutes * M for s in PLAN.stages])


class ClockTextTests(unittest.TestCase):
    def test_overrun_shows_plus_time(self):
        v = view(52, ANAL, 30)
        self.assertTrue(v.over)
        self.assertEqual(v.clock, "+2:00")
        self.assertEqual(v.segments[ANAL].fill, 1.0)

    def test_paused_flag(self):
        self.assertTrue(view(31, ANAL, 30, paused=True).paused)

    def test_start_of_class(self):
        v = view(0, OBJ, 0)
        self.assertEqual(v.title, "Objectives")
        self.assertEqual(v.clock, "5:00")


class StatusTextTests(unittest.TestCase):
    def test_adjusted(self):
        v = view(20, EXPO, 20)
        self.assertEqual(v.state, ADJUSTED)
        self.assertEqual(v.status_text, "Time adjusted")

    def test_deficit(self):
        v = view(60, ANAL, 60)  # 30 min tarde: ni apretando todo alcanza
        self.assertEqual(v.state, DEFICIT)
        self.assertEqual(v.status_text, "5 min short")

    def test_deficit_rounds_up(self):
        plan = ClassPlan((Stage("A", 10, True, 10), Stage("B", 10, True, 10)))
        sched = schedule(plan, 5 * M + 1, 0, 5 * M + 1)
        self.assertEqual(sched.projected_overrun, 301)
        self.assertEqual(build_bar_view(sched).status_text,
                         "6 min short")

    def test_ahead_in_minutes(self):
        v = view(28, ANAL, 28)
        self.assertEqual(v.state, AHEAD)
        self.assertEqual(v.status_text, "2 min ahead")

    def test_ahead_under_a_minute(self):
        sched = schedule(PLAN, 30 * M - 45, ANAL, 30 * M - 45)
        v = build_bar_view(sched)
        self.assertEqual(v.state, AHEAD)
        self.assertEqual(v.status_text, "Ahead")


class SkippedTests(unittest.TestCase):
    def test_skipped_segment(self):
        v = view(30, ANAL, 30, {CTRL})
        self.assertEqual(v.segments[CTRL].status, "skipped")
        self.assertEqual(v.segments[CTRL].fill, 0.0)

    def test_only_essential_skips_are_flagged(self):
        v = view(30, ANAL, 30, {CTRL, FREE})
        self.assertEqual(v.skipped_essential, ("Free Practice",))

    def test_nothing_flagged_without_skips(self):
        self.assertEqual(view(30, ANAL, 30).skipped_essential, ())


class FinishedTests(unittest.TestCase):
    def test_finished_class(self):
        v = view(100, 7, 100)
        self.assertTrue(v.finished)
        self.assertEqual(v.title, FINISHED_TITLE)
        self.assertEqual(v.clock, "")
        self.assertEqual(v.status_text, "")
        self.assertFalse(v.paused)
        self.assertTrue(all(s.fill == 1.0 for s in v.segments))


if __name__ == "__main__":
    unittest.main()