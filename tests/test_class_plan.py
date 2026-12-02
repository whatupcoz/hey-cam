import unittest

from core.class_plan import (
    ClassPlan,
    PlanError,
    Stage,
    clean_name,
    default_plan,
    load_plan,
)


class DefaultPlanTests(unittest.TestCase):
    def test_default_has_seven_stages_and_100_minutes(self):
        plan = default_plan()
        self.assertEqual(len(plan.stages), 7)
        self.assertEqual(plan.total_minutes, 100)
        self.assertEqual(plan.difference(), 0)

    def test_default_names_and_minutes(self):
        plan = default_plan()
        self.assertEqual(
            [(s.name, s.minutes) for s in plan.stages],
            [
                ("Objectives", 5),
                ("Warm-up", 10),
                ("Exposure", 15),
                ("Analysis", 20),
                ("Controlled Practice", 20),
                ("Free Practice", 20),
                ("Final Assessment", 10),
            ],
        )

    def test_core_stages_are_the_essential_ones(self):
        essential = {s.name for s in default_plan().stages if s.essential}
        self.assertEqual(
            essential, {"Analysis", "Free Practice", "Final Assessment"})

    def test_essential_stages_have_the_core_floor(self):
        for stage in default_plan().stages:
            if stage.essential:
                    self.assertEqual(stage.minimum, -(-stage.minutes * 70 // 100))

    def test_default_is_valid(self):
        self.assertEqual(default_plan().problems(), [])
        self.assertTrue(default_plan().is_valid())

    def test_default_minimums_never_exceed_minutes(self):
        for stage in default_plan().stages:
            self.assertLessEqual(stage.minimum, stage.minutes)

    def test_default_minimum_total_is_60(self):
        self.assertEqual(default_plan().minimum_total, 60)


class DifferenceTests(unittest.TestCase):
    def test_total_below_100_is_negative(self):
        plan = ClassPlan((Stage("A", 40), Stage("B", 50)))
        self.assertEqual(plan.difference(), -10)

    def test_total_above_100_is_positive(self):
        plan = ClassPlan((Stage("A", 60), Stage("B", 50)))
        self.assertEqual(plan.difference(), 10)

    def test_total_not_100_is_not_an_error(self):
        plan = ClassPlan((Stage("A", 40), Stage("B", 50)))
        self.assertEqual(plan.problems(), [])

    def test_custom_target(self):
        plan = ClassPlan((Stage("A", 45),))
        self.assertEqual(plan.difference(target=50), -5)


class ProblemsTests(unittest.TestCase):
    def test_empty_plan(self):
        self.assertEqual(ClassPlan(()).problems(),
                         ["El plan no tiene etapas."])

    def test_blank_name(self):
        plan = ClassPlan((Stage("   ", 10),))
        self.assertIn("El nombre de una etapa está vacío.", plan.problems())

    def test_long_name(self):
        plan = ClassPlan((Stage("x" * 31, 10),))
        self.assertTrue(any("demasiado largo" in p for p in plan.problems()))

    def test_minutes_out_of_range(self):
        for minutes in (0, -5, 241, "10", None, True):
            with self.subTest(minutes=minutes):
                plan = ClassPlan((Stage("A", minutes),))
                self.assertTrue(
                    any("minutos" in p for p in plan.problems()))

    def test_minimum_above_minutes(self):
        plan = ClassPlan((Stage("A", 10, True, 11),))
        self.assertTrue(any("mínimo" in p for p in plan.problems()))

    def test_minimum_zero(self):
        plan = ClassPlan((Stage("A", 10, False, 0),))
        self.assertTrue(any("mínimo" in p for p in plan.problems()))

    def test_duplicate_names_ignore_case_and_spaces(self):
        plan = ClassPlan((Stage("Warm-up", 10), Stage("  warm-UP ", 10)))
        found = [p for p in plan.problems() if "dos etapas" in p]
        self.assertEqual(len(found), 1)

    def test_too_many_stages(self):
        stages = tuple(Stage(f"S{i}", 5) for i in range(13))
        self.assertTrue(
            any("más de 12" in p for p in ClassPlan(stages).problems()))

    def test_twelve_stages_are_fine(self):
        stages = tuple(Stage(f"S{i}", 5) for i in range(12))
        self.assertEqual(ClassPlan(stages).problems(), [])


class LookupTests(unittest.TestCase):
    def test_index_of_ignores_case_and_spaces(self):
        plan = default_plan()
        self.assertEqual(plan.index_of("free  practice"), 5)
        self.assertEqual(plan.index_of("FINAL ASSESSMENT"), 6)

    def test_index_of_missing(self):
        self.assertEqual(default_plan().index_of("Homework"), -1)

    def test_clean_name(self):
        self.assertEqual(clean_name("  Wrap   up "), "Wrap up")


class StorageTests(unittest.TestCase):
    def test_round_trip(self):
        plan = default_plan()
        self.assertEqual(ClassPlan.from_dict(plan.to_dict()), plan)

    def test_to_dict_is_plain_data(self):
        data = default_plan().to_dict()
        self.assertEqual(data["stages"][3], {
            "name": "Analysis",
            "minutes": 20,
            "essential": True,
            "minimum": 14,
        })

    def test_from_dict_rejects_garbage(self):
        for data in (None, [], "x", {}, {"stages": "x"},
                     {"stages": [1]}):
            with self.subTest(data=data):
                with self.assertRaises(PlanError):
                    ClassPlan.from_dict(data)

    def test_from_dict_rejects_invalid_stage(self):
        data = {"stages": [{"name": "A", "minutes": 0}]}
        with self.assertRaises(PlanError):
            ClassPlan.from_dict(data)

    def test_from_dict_defaults_for_missing_flags(self):
        plan = ClassPlan.from_dict(
            {"stages": [{"name": "A", "minutes": 10}]})
        self.assertFalse(plan.stages[0].essential)
        self.assertEqual(plan.stages[0].minimum, 1)

    def test_load_plan_falls_back_to_default(self):
        self.assertEqual(load_plan(None), default_plan())
        self.assertEqual(load_plan({"stages": []}), default_plan())

    def test_load_plan_keeps_valid_data(self):
        plan = ClassPlan((Stage("Only", 30, True, 20),))
        self.assertEqual(load_plan(plan.to_dict()), plan)


if __name__ == "__main__":
    unittest.main()