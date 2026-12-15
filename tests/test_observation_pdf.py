import unittest

from core.observation_pdf import (
    AI_INSTRUCTIONS,
    build_ai_text,
    build_html,
    pdf_filename,
)
from core.observations import Objective, new_observation

PAST = Objective("PAST", "Past verbs")
STUDENTS = [(1, "Ana"), (2, "Luis"), (3, "Sofia"), (4, "Mateo")]


def note(number, code, modifier, time, stage=None, detail="", aspect=""):
    return new_observation(
        number, code, modifier, 4, stage=stage, detail=detail, aspect=aspect,
        objectives=[PAST], created_at=f"2026-12-12T{time}:00",
    )


NOTES = [
    note(1, "PAST", "minus", "10:30", stage="Free Practice", detail="I goed"),
    note(2, "SP", "minus", "10:35", detail="said I listening"),
    note(1, "PAST", "plus", "10:40", stage="Free Practice"),
    note(2, "SP", "minus", "10:45"),
    note(2, "P", "unclear", "10:50", detail="solo lee"),
    note(3, "SP", "mixed", "10:55"),
    note(1, "P", "plus", "11:00"),
    note(3, "AI", "plus", "11:05", detail="parece leido"),
]


def ai_text():
    return build_ai_text("TA2.1", 4, NOTES, [PAST], STUDENTS, day="2026-12-12")


def page_html():
    return build_html("TA2.1", 4, NOTES, [PAST], STUDENTS, day="2026-12-12")


class FilenameTests(unittest.TestCase):
    def test_name_has_group_lesson_and_day(self):
        self.assertEqual(
            pdf_filename("TA2.1", 4, "2026-12-12"),
            "Observaciones TA2.1 clase 04 2026-12-12.pdf",
        )

    def test_forbidden_characters_are_removed(self):
        self.assertNotIn("/", pdf_filename("A/B", 1, "2026-12-12"))

    def test_without_group(self):
        self.assertEqual(
            pdf_filename("", 4, "2026-12-12"), "Observaciones clase 04 2026-12-12.pdf"
        )


class AiTextTests(unittest.TestCase):
    def test_starts_with_instructions(self):
        self.assertTrue(ai_text().startswith(AI_INSTRUCTIONS))

    def test_names_are_used(self):
        text = ai_text()
        self.assertIn("Ana (n.º 1)", text)
        self.assertIn("Luis (n.º 2)", text)

    def test_repeats_are_counted_and_evidence_kept(self):
        text = ai_text()
        self.assertIn("Usa español (SP): A mejorar ×2. Ejemplos: “said I listening”", text)

    def test_objective_and_aspect_names(self):
        text = ai_text()
        self.assertIn("Past verbs (PAST): A mejorar. Ejemplos: “I goed”", text)
        self.assertIn("Participación (P): Bien", text)

    def test_private_notes_never_reach_the_ai(self):
        text = ai_text()
        self.assertNotIn("solo lee", text)          # modificador "Observar mas"
        self.assertNotIn("parece leido", text)      # codigo AI
        self.assertNotIn("Observar más", text.split("Bien = lo hace bien")[1])

    def test_student_with_only_private_notes_counts_as_not_observed(self):
        text = ai_text()
        self.assertIn("Sin observaciones de hoy\nMateo", text)
        notes = [note(2, "P", "unclear", "10:50")]
        text = build_ai_text("TA2.1", 4, notes, [PAST], STUDENTS)
        self.assertNotIn("Luis (n.º 2)", text)
        self.assertIn("Luis", text.split("Sin observaciones de hoy")[1])

    def test_objectives_in_header(self):
        self.assertIn("Objetivos de la clase: PAST = Past verbs", ai_text())

    def test_no_notes_lists_everyone_as_not_observed(self):
        text = build_ai_text("TA2.1", 4, [], [], STUDENTS)
        self.assertIn("Ana, Luis, Sofia, Mateo", text)


class HtmlTests(unittest.TestCase):
    def test_header(self):
        html = page_html()
        self.assertIn("Observaciones de clase", html)
        self.assertIn("TA2.1 · Clase 4 · 2026-12-12", html)
        self.assertIn("8 notas · Solo para el docente", html)

    def test_cards_and_sections(self):
        html = page_html()
        for text in ("Para actuar", "Fortalezas", "Objetivos de la clase",
                     "Detalle por estudiante", "Resumen de notas", "Para usar con una IA"):
            self.assertIn(text, html)

    def test_whole_class_theme_and_follow_up(self):
        html = page_html()
        self.assertIn("Usa español (SP): Luis ×2, Sofia", html)
        self.assertIn("Luis: Usa español (SP) ×2", html)

    def test_not_observed(self):
        html = page_html()
        self.assertIn("Sin observar hoy", html)
        self.assertIn(">Mateo<", html)

    def test_teacher_part_keeps_private_notes_marked(self):
        html = page_html()
        self.assertIn("solo lee", html)
        self.assertIn("(privada)", html)

    def test_totals_come_from_the_notes(self):
        html = page_html()
        # 3 bien (PAST, P, AI), 3 a mejorar, 1 a veces, 1 observar mas = 8
        self.assertIn('<span style="font-size:15pt; font-weight:bold;">8</span>', html)
        self.assertIn('<span style="font-size:15pt; font-weight:bold;">3</span><br/>+ Bien', html)

    def test_text_is_escaped(self):
        notes = [note(1, "P", "plus", "10:30", detail="<b>hola</b> & chao")]
        html = build_html("A&B", 4, notes, [PAST], STUDENTS)
        self.assertIn("&lt;b&gt;hola&lt;/b&gt; &amp; chao", html)
        self.assertIn("A&amp;B", html)

    def test_without_objectives_or_notes(self):
        html = build_html("TA2.1", 4, [], [], STUDENTS)
        self.assertNotIn("Objetivos de la clase</div>", html.split("Para usar con una IA")[0])
        self.assertIn("Nada pendiente en esta clase.", html)

    def test_ai_page_starts_on_a_new_page(self):
        self.assertIn("page-break-before:always", page_html())


if __name__ == "__main__":
    unittest.main()
