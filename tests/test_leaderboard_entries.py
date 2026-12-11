import unittest
from collections import namedtuple

from core.ranking import board_entries

S = namedtuple("S", "name number tickets freezes")


def class_of(*pairs):
    return [S(f"Student {n}", n, tickets, 0) for n, tickets in pairs]


class RankedBoardTests(unittest.TestCase):
    def setUp(self):
        # El orden de la clase real: Martha (#1) 14, David (#12) 10,
        # Petunia (#2) y Catalina (#7) empatadas con 8, Martina (#4) 5 ...
        self.students = class_of(
            (1, 14), (12, 10), (2, 8), (7, 8), (4, 5), (3, 3), (5, 3), (15, 2),
            (8, 1), (6, 0), (9, 0),
        )
        self.entries = board_entries(self.students)

    def test_order_is_by_tickets_then_by_number(self):
        numbers = [e.student.number for e in self.entries]
        self.assertEqual(numbers, [1, 12, 2, 7, 4, 3, 5, 15, 8, 6, 9])

    def test_the_podium_leads_with_medals_and_ties_share_the_colour(self):
        medals = [e.medal for e in self.entries[:4]]
        self.assertEqual(medals, ["🥇", "🥈", "🥉", "🥉"])
        self.assertEqual([e.lead for e in self.entries[:4]], medals)

    def test_everyone_else_leads_with_their_place_not_their_number(self):
        leads = [e.lead for e in self.entries[4:]]
        self.assertEqual(leads, [str(place) for place in range(5, 12)])
        # El número 15 está en el puesto 8: no se confunde
        fifteen = [e for e in self.entries if e.student.number == 15][0]
        self.assertEqual(fifteen.lead, "8")

    def test_the_student_number_is_a_separate_small_chip(self):
        for entry in self.entries:
            self.assertEqual(entry.chip, f"#{entry.student.number}")
        self.assertNotIn("#", "".join(e.lead for e in self.entries))

    def test_nobody_without_tickets_gets_a_medal(self):
        zero = board_entries(class_of((1, 0), (2, 0), (3, 0)))
        self.assertEqual([e.medal for e in zero], ["", "", ""])
        self.assertEqual([e.lead for e in zero], ["1", "2", "3"])

    def test_empty_class(self):
        self.assertEqual(board_entries([]), [])


class ByNumberBoardTests(unittest.TestCase):
    def test_without_ranking_there_are_no_places_or_medals(self):
        students = class_of((3, 5), (1, 9), (2, 0))
        entries = board_entries(students, ranked=False)
        self.assertEqual([e.student.number for e in entries], [3, 1, 2])
        self.assertEqual({e.lead for e in entries}, {""})
        self.assertEqual({e.medal for e in entries}, {""})

    def test_without_ranking_the_number_is_only_the_small_chip(self):
        students = class_of((3, 5), (1, 9), (2, 0))
        entries = board_entries(students, ranked=False)
        self.assertEqual([e.chip for e in entries], ["#3", "#1", "#2"])

    def test_the_order_does_not_depend_on_tickets(self):
        a = board_entries(class_of((1, 0), (2, 50), (3, 7)), ranked=False)
        b = board_entries(class_of((1, 9), (2, 0), (3, 0)), ranked=False)
        self.assertEqual([e.student.number for e in a], [1, 2, 3])
        self.assertEqual([e.student.number for e in b], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
