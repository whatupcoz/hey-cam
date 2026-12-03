import unittest

from core.class_flow_rows import NO_TIME, build_rows, overall_fraction
from core.class_plan import ClassPlan, Stage
from core.class_scheduler import schedule


def _plan():
    return ClassPlan((
        Stage("Warm up", 10, False, 5),
        Stage("Main", 30, True, 20),
        Stage("Wrap up", 10, False, 5),
    ))


class ClassFlowRowsTests(unittest.TestCase):
    def test_one_row_per_stage_with_status(self):
        sched = schedule(_plan(), 600, 1, 600)
        rows = build_rows(sched)
        self.assertEqual([r.name for r in rows], ["Warm up", "Main", "Wrap up"])
        self.assertEqual([r.status for r in rows], ["done", "current", "pending"])
        self.assertTrue(rows[1].essential)

    def test_times_are_formatted(self):
        sched = schedule(_plan(), 0, 0, 0)
        rows = build_rows(sched)
        self.assertEqual(rows[0].time, "10:00")
        self.assertEqual(rows[1].time, "30:00")

    def test_skipped_stage_has_no_time(self):
        sched = schedule(_plan(), 900, 2, 900, skipped=frozenset({1}))
        rows = build_rows(sched)
        self.assertEqual(rows[1].status, "skipped")
        self.assertEqual(rows[1].time, NO_TIME)

    def test_fraction_starts_at_zero_and_grows(self):
        start = overall_fraction(schedule(_plan(), 0, 0, 0))
        half = overall_fraction(schedule(_plan(), 1500, 1, 600))
        self.assertEqual(start, 0.0)
        self.assertAlmostEqual(half, 0.5)

    def test_fraction_is_capped_when_over_time(self):
        late = overall_fraction(schedule(_plan(), 4000, 2, 3000))
        self.assertEqual(late, 1.0)

    def test_finished_class_is_complete(self):
        sched = schedule(_plan(), 3000, 3, 3000)
        self.assertEqual(overall_fraction(sched), 1.0)
        self.assertEqual(len(build_rows(sched)), 3)


if __name__ == "__main__":
    unittest.main()
