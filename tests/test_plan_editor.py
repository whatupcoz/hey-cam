import unittest

from core.class_plan import (
    MAX_NAME_LENGTH,
    MAX_STAGE_MINUTES,
    MAX_STAGES,
    ClassPlan,
    PlanError,
    Stage,
    default_plan,
)
from core.plan_editor import (
    add_stage,
    move_stage,
    remove_stage,
    rename_stage,
    set_essential,
    set_minimum,
    set_minutes,
    slack_minutes,
    total_text,
)

PLAN = default_plan()
OBJ, WARM, EXPO, ANAL, CTRL, FREE, FINAL = range(7)


class AddStageTests(unittest.TestCase):
    def test_appends_with_a_free_name(self):
        plan = add_stage(PLAN)
        self.assertEqual(len(plan.stages), 8)
        self.assertEqual(plan.stages[-1],
                         Stage("Stage 8", 10, False, 5))

    def test_free_name_skips_taken_ones(self):
        plan = add_stage(PLAN, name="Stage 8")
        plan = add_stage(plan)
        self.assertEqual(plan.stages[-1].name, "Stage 9")

    def test_given_name_is_cleaned_and_truncated(self):
        plan = add_stage(PLAN, name="  Games   time  ")
        self.assertEqual(plan.stages[-1].name, "Games time")
        long = add_stage(PLAN, name="x" * 99)
        self.assertEqual(len(long.stages[-1].name), MAX_NAME_LENGTH)

    def test_essential_gets_the_core_floor(self):
        stage = add_stage(PLAN, minutes=12, essential=True).stages[-1]
        self.assertEqual((stage.essential, stage.minimum), (True, 9))

    def test_minutes_are_clamped(self):
        self.assertEqual(add_stage(PLAN, minutes=0).stages[-1].minutes, 1)
        self.assertEqual(add_stage(PLAN, minutes=999).stages[-1].minutes,
                         MAX_STAGE_MINUTES)

    def test_small_flexible_stage_keeps_minimum_at_least_one(self):
        self.assertEqual(add_stage(PLAN, minutes=1).stages[-1].minimum, 1)

    def test_maximum_number_of_stages(self):
        plan = PLAN
        while len(plan.stages) < MAX_STAGES:
            plan = add_stage(plan)
        with self.assertRaises(PlanError):
            add_stage(plan)

    def test_original_plan_is_untouched(self):
        add_stage(PLAN)
        self.assertEqual(len(PLAN.stages), 7)


class RemoveStageTests(unittest.TestCase):
    def test_removes_the_chosen_one(self):
        plan = remove_stage(PLAN, WARM)
        self.assertEqual([s.name for s in plan.stages],
                         ["Objectives", "Exposure", "Analysis",
                          "Controlled Practice", "Free Practice",
                          "Final Assessment"])
        self.assertEqual(len(PLAN.stages), 7)

    def test_invalid_index(self):
        for index in (-1, 7, 99, "1", None):
            with self.subTest(index=index):
                with self.assertRaises(PlanError):
                    remove_stage(PLAN, index)

    def test_cannot_remove_the_last_stage(self):
        plan = ClassPlan((Stage("Only", 30, True, 30),))
        with self.assertRaises(PlanError):
            remove_stage(plan, 0)


class MoveStageTests(unittest.TestCase):
    def test_move_down_and_up(self):
        down = move_stage(PLAN, OBJ, 1)
        self.assertEqual([s.name for s in down.stages][:2],
                         ["Warm-up", "Objectives"])
        up = move_stage(down, 1, -1)
        self.assertEqual(up, PLAN)

    def test_edges_do_nothing(self):
        self.assertIs(move_stage(PLAN, 0, -1), PLAN)
        self.assertIs(move_stage(PLAN, FINAL, 1), PLAN)
        self.assertIs(move_stage(PLAN, 2, 0), PLAN)

    def test_invalid_index(self):
        with self.assertRaises(PlanError):
            move_stage(PLAN, 9, 1)


class RenameTests(unittest.TestCase):
    def test_rename_cleans_and_truncates(self):
        plan = rename_stage(PLAN, WARM, "  Quick   start ")
        self.assertEqual(plan.stages[WARM].name, "Quick start")
        plan = rename_stage(PLAN, WARM, "y" * 99)
        self.assertEqual(len(plan.stages[WARM].name), MAX_NAME_LENGTH)

    def test_duplicates_are_allowed_but_reported(self):
        plan = rename_stage(PLAN, WARM, "objectives")
        self.assertTrue(any("dos etapas" in p for p in plan.problems()))

    def test_blank_name_is_reported(self):
        plan = rename_stage(PLAN, WARM, "   ")
        self.assertTrue(any("vacío" in p for p in plan.problems()))


class SetMinutesTests(unittest.TestCase):
    def test_essential_at_its_default_floor_follows_the_new_duration(self):
        stage = set_minutes(PLAN, ANAL, 25).stages[ANAL]
        self.assertEqual((stage.minutes, stage.minimum), (25, 18))

    def test_essential_with_a_custom_floor_keeps_it(self):
        plan = set_minimum(PLAN, ANAL, 17)
        stage = set_minutes(plan, ANAL, 25).stages[ANAL]
        self.assertEqual((stage.minutes, stage.minimum), (25, 17))

    def test_fully_protected_stage_stays_protected(self):
        plan = set_minimum(PLAN, ANAL, 20)
        stage = set_minutes(plan, ANAL, 25).stages[ANAL]
        self.assertEqual((stage.minutes, stage.minimum), (25, 25))

    def test_flexible_keeps_its_minimum(self):
        stage = set_minutes(PLAN, EXPO, 20).stages[EXPO]
        self.assertEqual((stage.minutes, stage.minimum), (20, 8))

    def test_minimum_never_exceeds_the_new_duration(self):
        stage = set_minutes(PLAN, EXPO, 5).stages[EXPO]
        self.assertEqual((stage.minutes, stage.minimum), (5, 5))

    def test_clamped(self):
        self.assertEqual(set_minutes(PLAN, EXPO, 0).stages[EXPO].minutes, 1)
        self.assertEqual(set_minutes(PLAN, EXPO, 9999).stages[EXPO].minutes,
                         MAX_STAGE_MINUTES)

    def test_total_changes(self):
        self.assertEqual(set_minutes(PLAN, EXPO, 20).total_minutes, 105)

    def test_edited_plan_stays_valid(self):
        for index in range(7):
            for minutes in (1, 7, 60):
                with self.subTest(index=index, minutes=minutes):
                    plan = set_minutes(PLAN, index, minutes)
                    self.assertEqual(plan.problems(), [])


class SetEssentialTests(unittest.TestCase):
    def test_to_essential_uses_the_core_floor(self):
        stage = set_essential(PLAN, EXPO, True).stages[EXPO]
        self.assertEqual((stage.essential, stage.minimum), (True, 11))

    def test_to_flexible_uses_half_as_minimum(self):
        stage = set_essential(PLAN, ANAL, False).stages[ANAL]
        self.assertEqual((stage.essential, stage.minimum), (False, 10))

    def test_same_value_changes_nothing(self):
        self.assertIs(set_essential(PLAN, ANAL, True), PLAN)

    def test_small_stage_keeps_minimum_at_least_one(self):
        plan = ClassPlan((Stage("A", 1, True, 1),))
        self.assertEqual(set_essential(plan, 0, False).stages[0].minimum, 1)


class SetMinimumTests(unittest.TestCase):
    def test_sets_and_clamps(self):
        self.assertEqual(set_minimum(PLAN, CTRL, 12).stages[CTRL].minimum, 12)
        self.assertEqual(set_minimum(PLAN, CTRL, 0).stages[CTRL].minimum, 1)
        self.assertEqual(set_minimum(PLAN, CTRL, 99).stages[CTRL].minimum, 20)

    def test_invalid_index(self):
        with self.assertRaises(PlanError):
            set_minimum(PLAN, 50, 3)


class SummaryTests(unittest.TestCase):
    def test_slack_of_the_default_plan(self):
        self.assertEqual(slack_minutes(PLAN), 25)

    def test_slack_ignores_essential_stages(self):
        plan = set_minimum(PLAN, ANAL, 5)  # esencial con minimo bajo
        self.assertEqual(slack_minutes(plan), 25)

    def test_slack_follows_minimums(self):
        self.assertEqual(slack_minutes(set_minimum(PLAN, CTRL, 15)), 20)

    def test_total_text(self):
        self.assertEqual(total_text(PLAN), "Total: 100 min (coincide con 100)")
        self.assertEqual(total_text(set_minutes(PLAN, EXPO, 10)),
                         "Total: 95 min (faltan 5 para 100)")
        self.assertEqual(total_text(set_minutes(PLAN, EXPO, 25)),
                         "Total: 110 min (sobran 10 sobre 100)")


class ChainTests(unittest.TestCase):
    def test_a_realistic_editing_session(self):
        plan = PLAN
        plan = rename_stage(plan, OBJ, "Goals")
        plan = set_minutes(plan, OBJ, 3)
        plan = move_stage(plan, FREE, -1)
        plan = add_stage(plan, "Games", 12)
        plan = remove_stage(plan, WARM)
        self.assertEqual(plan.problems(), [])
        self.assertEqual(plan.index_of("goals"), 0)
        self.assertEqual(plan.stages[-1].name, "Games")
        self.assertEqual(PLAN.total_minutes, 100)


if __name__ == "__main__":
    unittest.main()