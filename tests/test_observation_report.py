import unittest

from core.observation_report import build_report
from core.observations import MODIFIERS, Objective, new_observation

PAST = Objective("PAST", "Past verbs")
STUDENTS = [(1, "Ana"), (2, "Luis"), (3, "Sofia"), (4, "Mateo")]
MINUS = MODIFIERS["minus"]


def note(number, code, modifier, time, stage=None, detail=""):
    return new_observation(
        number, code, modifier, 4, stage=stage, detail=detail,
        objectives=[PAST], created_at=f"2026-12-12T{time}:00",
    )


NOTES = [
    note(1, "PAST", "minus", "10:30", stage="Free Practice"),
    note(2, "SP", "minus", "10:35", detail="said I listening"),
    note(1, "PAST", "plus", "10:40", stage="Free Practice"),
    note(2, "SP", "minus", "10:45"),
    note(2, "P", "unclear", "10:50"),
]


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.lines = build_report(
            "Grupo A2", 4, NOTES, [PAST], STUDENTS, day="2026-12-12"
        ).splitlines()

    def test_header(self):
        self.assertEqual(self.lines[0], "OBSERVACIONES \u2014 Grupo A2 \u00b7 Clase 4")
        self.assertEqual(
            self.lines[1],
            "Fecha: 2026-12-12 \u00b7 5 notas \u00b7 solo para el docente",
        )

    def test_objective_uses_the_latest_note(self):
        self.assertIn("PAST (Past verbs)", self.lines)
        self.assertIn("  + Bien: 1 Ana", self.lines)
        self.assertIn(f"  {MINUS} A mejorar: \u2014", self.lines)
        self.assertIn("  Sin observar: 2 Luis, 3 Sofia, 4 Mateo", self.lines)

    def test_each_note_with_time_stage_and_detail(self):
        self.assertIn(
            f"  10:30 \u00b7 Free Practice \u00b7 PAST{MINUS} (A mejorar)", self.lines
        )
        self.assertIn(
            f'  10:35 \u00b7 Sin etapa \u00b7 SP{MINUS} (A mejorar)  "said I listening"',
            self.lines,
        )

    def test_repeated_notes_are_counted(self):
        self.assertIn(f"  Se repite: SP{MINUS} \u00d72", self.lines)

    def test_private_notes_are_marked(self):
        self.assertIn(
            "  10:50 \u00b7 Sin etapa \u00b7 P? (Observar m\u00e1s)  [privada]",
            self.lines,
        )

    def test_students_without_notes(self):
        position = self.lines.index("SIN NOTAS HOY")
        self.assertEqual(self.lines[position + 1], "  3 Sofia, 4 Mateo")


class EmptyReportTests(unittest.TestCase):
    def test_no_objectives_and_no_notes(self):
        lines = build_report("Grupo A2", 4, [], [], STUDENTS).splitlines()
        self.assertNotIn("OBJETIVOS DE LA CLASE", lines)
        self.assertEqual(lines[1], "0 notas \u00b7 solo para el docente")
        self.assertIn("  1 Ana, 2 Luis, 3 Sofia, 4 Mateo", lines)

    def test_one_note_is_singular(self):
        lines = build_report("G", 1, NOTES[:1], [PAST], STUDENTS).splitlines()
        self.assertTrue(lines[1].startswith("1 nota \u00b7"))


if __name__ == "__main__":
    unittest.main()