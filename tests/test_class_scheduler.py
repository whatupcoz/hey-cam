import unittest

from core.class_plan import ClassPlan, Stage, default_plan
from core.class_scheduler import (
    ADJUSTED,
    AHEAD,
    CURRENT,
    DEFICIT,
    DONE,
    ON_TRACK,
    PENDING,
    SKIPPED,
    allocate,
    distribute,
    estimate_stage,
    schedule,
)

M = 60
PLAN = default_plan()
# Indices: 0 Objectives 5, 1 Warm-up 10, 2 Exposure 15, 3 Analysis 20,
# 4 Controlled Practice 20, 5 Free Practice 20, 6 Final Assessment 10.
OBJ, WARM, EXPO, ANAL, CTRL, FREE, FINAL = range(7)


def at(elapsed_min, index, started_min, skipped=()):
    return schedule(PLAN, elapsed_min * M, index, started_min * M, skipped)


def allotted(s):
    return {i.name: i.allotted for i in s.stages}


class DistributeTests(unittest.TestCase):
    def test_sum_is_exact(self):
        for total, weights in ((300, [420, 600]), (7, [1, 1, 1]),
                               (10, [3, 0, 5])):
            with self.subTest(total=total):
                self.assertEqual(sum(distribute(total, weights)), total)

    def test_ties_go_to_lower_index(self):
        self.assertEqual(distribute(1, [1, 1]), [1, 0])

    def test_zero_cases(self):
        self.assertEqual(distribute(0, [1, 2]), [0, 0])
        self.assertEqual(distribute(5, [0, 0]), [0, 0])
        self.assertEqual(distribute(5, []), [])

    def test_zero_weight_gets_nothing(self):
        self.assertEqual(distribute(10, [0, 4, 6])[0], 0)


class EstimateTests(unittest.TestCase):
    def test_boundaries(self):
        cases = [(0, 0), (299, 0), (300, 1), (29 * M + 59, 2),
                 (30 * M, 3), (99 * M + 59, 6), (100 * M, 7), (500 * M, 7)]
        for elapsed, expected in cases:
            with self.subTest(elapsed=elapsed):
                self.assertEqual(estimate_stage(PLAN, elapsed), expected)

    def test_skipped_stages_do_not_count(self):
        # Sin Objectives (5 min), Warm-up empieza en 0.
        self.assertEqual(estimate_stage(PLAN, 0, {OBJ}), WARM)
        self.assertEqual(estimate_stage(PLAN, 10 * M, {OBJ}), EXPO)

    def test_negative_elapsed_is_zero(self):
        self.assertEqual(estimate_stage(PLAN, -10), 0)


class Scenario01ExactScheduleTests(unittest.TestCase):
    def test_start_of_class(self):
        s = at(0, OBJ, 0)
        self.assertEqual(s.state, ON_TRACK)
        self.assertEqual(s.budget, 100 * M)
        self.assertEqual(s.remaining_total, 100 * M)
        self.assertEqual(s.spare, 0)
        self.assertEqual(s.projected_overrun, 0)
        for info in s.stages[OBJ:]:
            self.assertEqual(info.allotted, info.original)

    def test_on_time_mid_class(self):
        s = at(31, ANAL, 30)
        self.assertEqual(s.state, ON_TRACK)
        self.assertEqual(s.spent, 1 * M)
        self.assertEqual(s.current_remaining, 19 * M)
        self.assertEqual(s.remaining_total, 69 * M)

    def test_statuses(self):
        s = at(31, ANAL, 30)
        self.assertEqual(
            [i.status for i in s.stages],
            [DONE, DONE, DONE, CURRENT, PENDING, PENDING, PENDING])


class Scenario02OneStageLateTests(unittest.TestCase):
    def test_exposure_starts_5_minutes_late(self):
        s = at(20, EXPO, 20)
        self.assertEqual(s.state, ADJUSTED)
        a = allotted(s)
        self.assertEqual(a["Exposure"], 776)
        self.assertEqual(a["Controlled Practice"], 1024)
        self.assertEqual(a["Analysis"], 20 * M)
        self.assertEqual(a["Free Practice"], 20 * M)
        self.assertEqual(a["Final Assessment"], 10 * M)

    def test_allotted_time_fills_the_pool_exactly(self):
        s = at(20, EXPO, 20)
        total = sum(i.allotted for i in s.stages[EXPO:])
        self.assertEqual(total, 80 * M)


class Scenario03SeveralStagesLateTests(unittest.TestCase):
    def test_ten_minutes_late(self):
        s = at(25, EXPO, 25)
        self.assertEqual(s.state, ADJUSTED)
        a = allotted(s)
        self.assertLess(a["Exposure"], 15 * M)
        self.assertLess(a["Controlled Practice"], 20 * M)
        self.assertEqual(sum(a.values()), 75 * M)


class Scenario04FlexibleAbsorbingTests(unittest.TestCase):
    def test_only_flexible_stages_are_cut(self):
        s = at(20, EXPO, 20)
        for info in s.stages:
            if info.essential:
                self.assertEqual(info.allotted, info.original)

    def test_cut_is_proportional_to_slack(self):
        # Exposure sobra 7 min y Controlled 10: Controlled cede mas.
        s = at(20, EXPO, 20)
        cut_expo = 15 * M - allotted(s)["Exposure"]
        cut_ctrl = 20 * M - allotted(s)["Controlled Practice"]
        self.assertGreater(cut_ctrl, cut_expo)

    def test_never_below_minimum(self):
        for late in (0, 5, 10, 15, 20, 40):
            with self.subTest(late=late):
                s = at(15 + late, EXPO, 15 + late)
                for info in s.stages[EXPO:]:
                    self.assertGreaterEqual(info.allotted, info.minimum)


class Scenario05FlexibleFirstTests(unittest.TestCase):
    def test_flexible_absorbs_the_delay_before_core_stages(self):
        s = at(40, ANAL, 40)  # 10 min tarde: justo lo que cede Controlled
        a = allotted(s)
        self.assertEqual(a["Controlled Practice"], 10 * M)
        self.assertEqual(a["Analysis"], 20 * M)
        self.assertEqual(a["Free Practice"], 20 * M)
        self.assertEqual(a["Final Assessment"], 10 * M)
        self.assertEqual(s.state, ADJUSTED)
        self.assertEqual(s.projected_overrun, 0)


class Scenario06CoreSqueezeTests(unittest.TestCase):
    def test_core_is_squeezed_only_after_flexible_is_at_its_minimum(self):
        s = at(45, ANAL, 45)  # 15 min tarde, las flexibles ceden 10
        a = allotted(s)
        self.assertEqual(a["Controlled Practice"], 10 * M)
        self.assertEqual(a["Analysis"], 18 * M)
        self.assertEqual(a["Free Practice"], 18 * M)
        self.assertEqual(a["Final Assessment"], 9 * M)
        self.assertEqual(s.state, ADJUSTED)
        self.assertEqual(s.projected_overrun, 0)

    def test_the_class_still_ends_on_time(self):
        s = at(45, ANAL, 45)
        future = sum(i.allotted for i in s.stages[CTRL:])
        self.assertEqual(s.current_remaining + future, s.remaining_total)

    def test_never_below_any_minimum(self):
        for late in (0, 5, 10, 15, 20, 30, 40):
            with self.subTest(late=late):
                s = at(30 + late, ANAL, 30 + late)
                for info in s.stages[ANAL:]:
                    self.assertGreaterEqual(info.allotted, info.minimum)

    def test_deficit_only_when_everything_is_at_its_minimum(self):
        s = at(60, ANAL, 60)  # 30 min tarde: ni apretando todo alcanza
        self.assertEqual(s.state, DEFICIT)
        self.assertEqual(s.projected_overrun, 5 * M)
        for info in s.stages[ANAL:]:
            self.assertEqual(info.allotted, info.minimum)

    def test_recoverable_is_what_skipping_flexible_stages_would_free(self):
        s = at(60, ANAL, 60)
        self.assertEqual(s.recoverable, 10 * M)  # Controlled Practice

    def test_core_stage_without_room_is_not_squeezed(self):
        plan = ClassPlan((Stage("A", 10, False, 10),
                          Stage("B", 10, True, 10)))
        s = schedule(plan, 5 * M, 0, 5 * M)
        self.assertEqual(allotted(s)["B"], 10 * M)
        self.assertEqual(s.projected_overrun, 5 * M)
        self.assertEqual(s.state, DEFICIT)

    def test_core_is_squeezed_when_there_is_no_flexible_room(self):
        plan = ClassPlan((Stage("A", 10, False, 10),
                          Stage("B", 10, True, 6)))
        s = schedule(plan, 5 * M, 0, 5 * M)
        self.assertEqual(allotted(s)["B"], 6 * M)
        self.assertEqual(s.projected_overrun, 1 * M)
        self.assertEqual(s.recoverable, 0)
        self.assertEqual(s.state, DEFICIT)

    def test_squeezed_core_is_restored_when_time_comes_back(self):
        late = at(45, ANAL, 45)
        better = at(40, CTRL, 40)  # menos atraso: Analysis termino antes
        self.assertEqual(allotted(better)["Free Practice"], 20 * M)
        self.assertLess(allotted(late)["Free Practice"],
                        allotted(better)["Free Practice"])

    def test_last_stage_overrun_is_a_deficit(self):
        s = at(102, FINAL, 90)
        self.assertEqual(s.state, DEFICIT)
        self.assertEqual(s.overrun, 2 * M)
        self.assertEqual(s.projected_overrun, 2 * M)
        self.assertEqual(s.current_remaining, 0)


class Scenario07FinishingEarlyTests(unittest.TestCase):
    def test_two_minutes_early_is_ahead(self):
        s = at(28, ANAL, 28)
        self.assertEqual(s.state, AHEAD)
        self.assertEqual(s.spare, 2 * M)
        for info in s.stages[ANAL:]:
            self.assertEqual(info.allotted, info.original)

    def test_never_above_original(self):
        s = at(48, CTRL, 48)
        self.assertEqual(allotted(s)["Controlled Practice"], 20 * M)
        self.assertEqual(s.spare, 2 * M)

    def test_tiny_gain_is_still_on_track(self):
        s = schedule(PLAN, 30 * M - 20, ANAL, 30 * M - 20)
        self.assertEqual(s.state, ON_TRACK)
        self.assertEqual(s.spare, 20)

    def test_flexible_time_is_restored_after_being_late(self):
        late = at(40, ANAL, 40)
        self.assertEqual(allotted(late)["Controlled Practice"], 10 * M)
        # Analysis se terminó a los 55 min (5 min tarde en vez de 10).
        better = at(55, CTRL, 55)
        self.assertEqual(allotted(better)["Controlled Practice"], 15 * M)
        self.assertLess(allotted(late)["Controlled Practice"],
                        allotted(better)["Controlled Practice"])
        self.assertLessEqual(allotted(better)["Controlled Practice"],
                             20 * M)


class Scenario08And09CheckInTests(unittest.TestCase):
    def test_confirming_keeps_the_clock_and_plan(self):
        elapsed = 31 * M
        estimated = estimate_stage(PLAN, elapsed)
        self.assertEqual(estimated, ANAL)
        s = schedule(PLAN, elapsed, estimated, 30 * M)
        self.assertEqual(s.remaining_total, 69 * M)
        self.assertEqual(s.state, ON_TRACK)

    def test_correcting_never_resets_the_timer(self):
        elapsed = 52 * M
        self.assertEqual(estimate_stage(PLAN, elapsed), CTRL)
        # El docente dice que sigue en Analysis (empezo a los 30 min).
        s = schedule(PLAN, elapsed, ANAL, 30 * M)
        self.assertEqual(s.remaining_total, 48 * M)
        self.assertEqual(s.current_index, ANAL)
        self.assertEqual(s.current_remaining, 0)
        self.assertEqual(s.overrun, 2 * M)
        self.assertEqual(s.state, ADJUSTED)
        self.assertEqual(allotted(s)["Controlled Practice"], 18 * M)


class Scenario10PauseTests(unittest.TestCase):
    def test_same_master_time_gives_same_schedule(self):
        # Pausar detiene el reloj maestro: mismo tiempo, mismo horario.
        before = at(35, ANAL, 30)
        after = at(35, ANAL, 30)
        self.assertEqual(before, after)

    def test_plan_is_never_modified(self):
        snapshot = PLAN.to_dict()
        at(45, ANAL, 45)
        at(20, EXPO, 20)
        self.assertEqual(PLAN.to_dict(), snapshot)


class Scenario11VoiceAndManualTests(unittest.TestCase):
    def test_skipped_accepts_any_iterable(self):
        a = at(15, ANAL, 15, {EXPO})
        b = at(15, ANAL, 15, [EXPO])
        c = at(15, ANAL, 15, frozenset([EXPO]))
        self.assertEqual(a, b)
        self.assertEqual(a, c)


class Scenario13TotalNotHundredTests(unittest.TestCase):
    def test_budget_follows_the_plan_total(self):
        plan = ClassPlan((Stage("A", 40, False, 20),
                          Stage("B", 40, True, 40)))
        s = schedule(plan, 0, 0, 0)
        self.assertEqual(s.budget, 80 * M)
        self.assertEqual(s.state, ON_TRACK)
        self.assertEqual(s.remaining_total, 80 * M)


class SkippedStageTests(unittest.TestCase):
    def test_skipped_is_never_marked_done(self):
        s = at(15, ANAL, 15, {EXPO})
        self.assertEqual(s.stages[EXPO].status, SKIPPED)
        self.assertEqual(s.stages[EXPO].allotted, 0)
        self.assertEqual(s.stages[WARM].status, DONE)

    def test_skipped_time_returns_to_the_pool(self):
        s = at(15, ANAL, 15, {EXPO})
        self.assertEqual(s.state, AHEAD)
        self.assertEqual(s.spare, 15 * M)

    def test_skipping_a_future_stage(self):
        s = at(30, ANAL, 30, {CTRL})
        self.assertEqual(s.stages[CTRL].status, SKIPPED)
        self.assertEqual(s.spare, 20 * M)

    def test_current_stage_cannot_be_skipped(self):
        s = at(30, ANAL, 30, {ANAL})
        self.assertEqual(s.stages[ANAL].status, CURRENT)

    def test_going_back_unskips(self):
        s = at(15, EXPO, 15)
        self.assertEqual(s.stages[EXPO].status, CURRENT)
        self.assertEqual(s.stages[ANAL].status, PENDING)
        self.assertEqual(s.state, ON_TRACK)


class FinishedAndEdgeTests(unittest.TestCase):
    def test_finished_class(self):
        s = at(100, 7, 100)
        self.assertTrue(s.finished)
        self.assertEqual(s.remaining_total, 0)
        self.assertTrue(all(i.status == DONE for i in s.stages))

    def test_finished_late_shows_negative_remaining(self):
        self.assertEqual(at(105, 7, 105).remaining_total, -5 * M)

    def test_inputs_are_clamped(self):
        s = schedule(PLAN, -10, -3, 500)
        self.assertEqual(s.current_index, 0)
        self.assertEqual(s.remaining_total, 100 * M)
        self.assertEqual(schedule(PLAN, 100, 99, 0).current_index, 7)

    def test_invalid_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            schedule(ClassPlan(()), 0, 0, 0)
        with self.assertRaises(TypeError):
            schedule("plan", 0, 0, 0)

    def test_allocate_without_stages(self):
        self.assertEqual(allocate([], 50), ([], 50, 0, 0))
        self.assertEqual(allocate([], -50), ([], 0, 50, 0))


if __name__ == "__main__":
    unittest.main()