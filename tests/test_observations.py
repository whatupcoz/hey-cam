import unittest

from core.observations import (
    MAX_OBJECTIVES,
    MODIFIER_LABELS,
    MODIFIERS,
    Objective,
    ObservationError,
    check_note,
    clean_code,
    clean_objectives,
    counts,
    is_private,
    new_observation,
    note_text,
    objective_summary,
    stage_for,
)

PAST = Objective("PAST", "Past verbs")


class CleanCodeTests(unittest.TestCase):
    def test_codes_are_upper_case_letters_and_numbers(self):
        self.assertEqual(clean_code("past"), "PAST")
        self.assertEqual(clean_code(" be-2 "), "BE2")

    def test_empty_code_is_rejected(self):
        with self.assertRaises(ObservationError):
            clean_code("  ")

    def test_too_long_code_is_rejected(self):
        with self.assertRaises(ObservationError):
            clean_code("TOOLONG")


class ObjectiveTests(unittest.TestCase):
    def test_empty_rows_and_repeats_are_ignored(self):
        result = clean_objectives(
            [("past", "Past verbs"), ("", ""), ("PAST", "again")]
        )
        self.assertEqual(result, [PAST])

    def test_label_defaults_to_the_code(self):
        self.assertEqual(clean_objectives([("be", "")]), [Objective("BE", "BE")])

    def test_general_code_cannot_be_an_objective(self):
        with self.assertRaises(ObservationError):
            clean_objectives([("sp", "Spanish")])

    def test_too_many_objectives_are_rejected(self):
        rows = [(f"OB{i}", "x") for i in range(MAX_OBJECTIVES + 1)]
        with self.assertRaises(ObservationError):
            clean_objectives(rows)


class CheckNoteTests(unittest.TestCase):
    def test_general_code(self):
        self.assertEqual(check_note("pr", "minus"), ("PR", "minus", ""))

    def test_grammar_is_a_general_code(self):
        self.assertEqual(check_note("gr", "minus"), ("GR", "minus", ""))
        self.assertEqual(
            check_note("PV", "minus", [Objective("PV", "Past verbs")], aspect="GR"),
            ("PV", "minus", "GR"),
        )

    def test_objective_with_aspect(self):
        self.assertEqual(
            check_note("past", "minus", [PAST], aspect="pr"),
            ("PAST", "minus", "PR"),
        )

    def test_unknown_code_is_rejected(self):
        with self.assertRaises(ObservationError):
            check_note("XYZ", "plus")

    def test_objective_of_another_class_is_rejected(self):
        with self.assertRaises(ObservationError):
            check_note("PAST", "plus")   # hoy no hay objetivo PAST

    def test_aspect_only_on_objectives(self):
        with self.assertRaises(ObservationError):
            check_note("P", "plus", aspect="PR")

    def test_aspect_must_be_a_general_code(self):
        with self.assertRaises(ObservationError):
            check_note("PAST", "plus", [PAST], aspect="BE")

    def test_unknown_modifier_is_rejected(self):
        with self.assertRaises(ObservationError):
            check_note("P", "great")

    def test_removed_modifiers_are_rejected(self):
        for old in ("up", "down", "flag", "star"):
            with self.assertRaises(ObservationError):
                check_note("P", old)


class NewObservationTests(unittest.TestCase):
    def test_values_are_cleaned(self):
        o = new_observation("7", "sp", "minus", 40, stage="",
                            detail="  said   'I am agree'  ")
        self.assertEqual(o.number, 7)
        self.assertEqual(o.code, "SP")
        self.assertEqual(o.lesson, 18)
        self.assertIsNone(o.stage)
        self.assertEqual(o.detail, "said 'I am agree'")

    def test_bad_student_numbers_are_rejected(self):
        for bad in (0, -3, "x", None):
            with self.assertRaises(ObservationError):
                new_observation(bad, "P", "plus", 1)


class StageTests(unittest.TestCase):
    NAMES = ["Objectives", "Warm-up", "Exposure", "Analysis"]

    def test_no_stage_before_the_class_starts(self):
        self.assertIsNone(stage_for(False, False, 0, self.NAMES))

    def test_no_stage_after_the_class_ends(self):
        self.assertIsNone(stage_for(True, True, 4, self.NAMES))

    def test_current_stage_while_running(self):
        self.assertEqual(stage_for(True, False, 3, self.NAMES), "Analysis")

    def test_index_out_of_range_gives_no_stage(self):
        self.assertIsNone(stage_for(True, False, 9, self.NAMES))


class PrivacyAndTextTests(unittest.TestCase):
    def note(self, code="P", modifier="plus", aspect=""):
        return new_observation(1, code, modifier, 1, objectives=[PAST],
                               aspect=aspect)

    def test_private_notes(self):
        self.assertTrue(is_private(self.note(modifier="unclear")))
        self.assertTrue(is_private(self.note(code="AI", modifier="minus")))
        self.assertTrue(is_private(self.note(code="PAST", aspect="AI")))
        self.assertFalse(is_private(self.note()))

    def test_note_text(self):
        self.assertEqual(note_text(self.note()), "P+")
        self.assertEqual(
            note_text(self.note(code="PAST", modifier="minus", aspect="PR")),
            "PAST > PR" + MODIFIERS["minus"],
        )


class LabelTests(unittest.TestCase):
    def test_four_modifiers_each_with_a_label(self):
        self.assertEqual(len(MODIFIERS), 4)
        self.assertEqual(set(MODIFIER_LABELS), set(MODIFIERS))


class SummaryTests(unittest.TestCase):
    def make(self, number, code, modifier):
        return new_observation(number, code, modifier, 4, objectives=[PAST])

    def test_counts(self):
        notes = [self.make(1, "SP", "minus"), self.make(1, "SP", "minus"),
                 self.make(2, "P", "plus")]
        tally = counts(notes)
        self.assertEqual(tally[(1, "SP", "", "minus")], 2)
        self.assertEqual(tally[(2, "P", "", "plus")], 1)

    def test_objective_summary_uses_the_latest_note(self):
        notes = [
            self.make(1, "PAST", "minus"),
            self.make(1, "PAST", "plus"),    # la mas reciente gana
            self.make(2, "PAST", "minus"),
            self.make(3, "PR", "minus"),     # codigo general: no cuenta
            self.make(5, "PAST", "plus"),    # ausente hoy: no cuenta
        ]
        summary = objective_summary(notes, [PAST], numbers=[1, 2, 3, 4])
        self.assertEqual(summary["PAST"]["plus"], [1])
        self.assertEqual(summary["PAST"]["minus"], [2])
        self.assertEqual(summary["PAST"]["not_observed"], [3, 4])


if __name__ == "__main__":
    unittest.main()