import unittest

from core.observation_report import build_report, report_filename
from core.observations import MODIFIERS, Objective, new_observation

PAST = Objective("PAST", "Past verbs")
STUDENTS = [(1, "Ana"), (2, "Luis"), (3, "Sofia"), (4, "Mateo")]
MINUS = MODIFIERS["minus"]
B = "\u2022"
D = " \u00b7 "


def note(number, code, modifier, time, stage=None, detail="", aspect=""):
    return new_observation(
        number, code, modifier, 4, stage=stage, detail=detail, aspect=aspect,
        objectives=[PAST], created_at=f"2026-12-12T{time}:00",
    )


NOTES = [
    note(1, "PAST", "minus", "10:30", stage="Free Practice"),
    note(2, "SP", "minus", "10:35", detail="said I listening"),
    note(1, "PAST", "plus", "10:40", stage="Free Practice"),
    note(2, "SP", "minus", "10:45"),
    note(2, "P", "unclear", "10:50"),
    note(3, "SP", "mixed", "10:55"),
    note(1, "P", "plus", "11:00"),
]


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.lines = build_report(
            "Grupo A2", 4, NOTES, [PAST], STUDENTS, day="2026-12-12"
        ).splitlines()

    def test_header(self):
        self.assertEqual(self.lines[0], f"OBSERVACIONES \u2014 Grupo A2{D}Clase 4")
        self.assertEqual(self.lines[1], f"Fecha: 2026-12-12{D}7 notas{D}solo para el docente")

    def test_whole_class_theme(self):
        self.assertIn(f"    {B} SP Uses Spanish: 2 Luis \u00d72, 3 Sofia", self.lines)

    def test_individual_follow_up(self):
        self.assertIn(f"    {B} 2 Luis: SP Uses Spanish \u00d72", self.lines)
        self.assertNotIn(f"    {B} 1 Ana: PAST Past verbs", self.lines)   # solo 1 nota

    def test_to_confirm(self):
        self.assertIn(f"    {B} 2 Luis: P Participation", self.lines)

    def test_not_observed(self):
        position = self.lines.index("  Sin observar hoy:")
        self.assertEqual(self.lines[position + 1], "    4 Mateo")

    def test_strengths(self):
        position = self.lines.index("FORTALEZAS")
        self.assertEqual(self.lines[position + 1], f"  {B} PAST Past verbs: 1 Ana")
        self.assertEqual(self.lines[position + 2], f"  {B} P Participation: 1 Ana")

    def test_objective_uses_the_latest_note(self):
        self.assertIn("PAST (Past verbs)", self.lines)
        self.assertIn("  + Bien: 1 Ana", self.lines)
        self.assertIn("  Sin observar: 2 Luis, 3 Sofia, 4 Mateo", self.lines)

    def test_detail_with_full_names(self):
        self.assertIn(
            f'  10:35{D}Sin etapa{D}SP Uses Spanish{D}{MINUS} A mejorar  "said I listening"',
            self.lines,
        )

    def test_private_notes_are_marked(self):
        self.assertIn(
            f"  10:50{D}Sin etapa{D}P Participation{D}? Observar m\u00e1s  [privada]",
            self.lines,
        )


class OtherReportTests(unittest.TestCase):
    def test_nothing_pending_and_no_notes(self):
        lines = build_report("G", 4, [], [], STUDENTS).splitlines()
        self.assertEqual(lines[1], f"0 notas{D}solo para el docente")
        self.assertIn("  Nada pendiente en esta clase.", lines)
        self.assertIn("    1 Ana, 2 Luis, 3 Sofia, 4 Mateo", lines)
        self.assertNotIn("OBJETIVOS DE LA CLASE", lines)

    def test_objective_with_aspect_shows_both_names(self):
        notes = [note(1, "PAST", "minus", "10:00", aspect="PR")]
        lines = build_report("G", 4, notes, [PAST], STUDENTS).splitlines()
        self.assertIn(
            f"  10:00{D}Sin etapa{D}PAST Past verbs > PR Pronunciation{D}{MINUS} A mejorar",
            lines,
        )

class FilenameTests(unittest.TestCase):
    def test_report_filename(self):
        self.assertEqual(report_filename(4, "2026-12-12"), "clase_04_2026-12-12.txt")
        self.assertEqual(report_filename(40, "2026-12-12"), "clase_18_2026-12-12.txt")



class HandsUpTextTests(unittest.TestCase):
    def test_section_appears_only_with_hands_data(self):
        plain = build_report("G", 4, [], [], STUDENTS)
        self.assertNotIn("PARTICIPACION", plain)
        hands = {1: {"raised": 3, "attended": 1, "camera": 0}}
        text = build_report("G", 4, [], [], STUDENTS, hands=hands)
        self.assertIn("PARTICIPACION (Hands Up)", text)
        self.assertIn("Participan poco", text)
        self.assertIn("no se les dio la palabra", text)


if __name__ == "__main__":
    unittest.main()
