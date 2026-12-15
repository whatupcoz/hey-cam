import unittest
from types import SimpleNamespace

from core.group_cards import (
    GroupCard,
    build_cards,
    detail_text,
    objectives_line,
    students_text,
)


class GroupCardsTests(unittest.TestCase):
    def test_students_text(self):
        self.assertEqual(students_text(0), "No students yet")
        self.assertEqual(students_text(1), "1 student")
        self.assertEqual(students_text(17), "17 students")

    def test_detail_text(self):
        card = GroupCard(1, "Grupo 1", 17, 4, "PAST")
        self.assertEqual(detail_text(card), "17 students · Class 4 of 18")

    def test_objectives_line(self):
        self.assertEqual(objectives_line(GroupCard(1, "G", 1, 1, "PAST, BE")), "PAST, BE")
        self.assertEqual(objectives_line(GroupCard(1, "G", 1, 1, "")), "No objectives yet")

    def test_build_cards(self):
        classes = [SimpleNamespace(id=1, name="Grupo 1"), SimpleNamespace(id=2, name="Grupo 2")]
        cards = build_cards(
            classes,
            student_count=lambda i: {1: 17, 2: 0}[i],
            lesson_of=lambda i: {1: 4, 2: 1}[i],
            objectives_of=lambda i, lesson: [("PAST", "Past verbs")] if i == 1 else [],
        )
        self.assertEqual(
            cards,
            [GroupCard(1, "Grupo 1", 17, 4, "PAST"), GroupCard(2, "Grupo 2", 0, 1, "")],
        )

    def test_objectives_that_fail_do_not_break_the_cards(self):
        def broken(class_id, lesson):
            raise RuntimeError("no db")

        cards = build_cards([SimpleNamespace(id=1, name="G")], lambda i: 3, lambda i: 2, broken)
        self.assertEqual(cards[0].objectives, "")


if __name__ == "__main__":
    unittest.main()
