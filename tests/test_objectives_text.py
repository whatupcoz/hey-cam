import unittest

from core.objectives_text import codes_text, planned_items, summary_text

PAST = ("PAST", "Past verbs")
BE = ("BE", "Verb to be")


class ObjectivesTextTests(unittest.TestCase):
    def test_codes_are_joined(self):
        self.assertEqual(codes_text([PAST, BE]), "PAST, BE")
        self.assertEqual(codes_text([]), "")

    def test_summary_with_objectives(self):
        self.assertEqual(
            summary_text("Grupo 1", 4, [PAST, BE]),
            "Grupo 1 · Class 4 · PAST, BE",
        )

    def test_summary_without_objectives_or_group(self):
        self.assertEqual(summary_text("", 2, []), "Class 2 · no objectives yet")

    def test_planned_items_are_sorted_and_skip_empty(self):
        plan = {5: [BE], 2: [PAST, BE], 3: []}
        self.assertEqual(
            planned_items(plan),
            [(2, "Class 2: PAST, BE"), (5, "Class 5: BE")],
        )

    def test_no_plan_gives_no_items(self):
        self.assertEqual(planned_items({}), [])


if __name__ == "__main__":
    unittest.main()
