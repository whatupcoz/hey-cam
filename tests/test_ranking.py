import unittest

from core.ranking import medal, rank_students
from core.tracker_store import StudentRow


def row(number, tickets, freezes=0):
    return StudentRow(number, f"Student {number}", tickets, freezes)


class RankingTests(unittest.TestCase):
    def test_sorted_by_tickets_then_by_number(self):
        ranked = rank_students([row(1, 2), row(2, 5), row(3, 5), row(4, 0)])
        self.assertEqual([s.number for _, s in ranked], [2, 3, 1, 4])

    def test_ties_share_the_position(self):
        ranked = rank_students([row(1, 2), row(2, 5), row(3, 5), row(4, 0)])
        self.assertEqual([position for position, _ in ranked], [1, 1, 2, 3])

    def test_empty_list(self):
        self.assertEqual(rank_students([]), [])

    def test_medals_only_for_the_top_three_with_tickets(self):
        self.assertEqual(medal(1, 5), "🥇")
        self.assertEqual(medal(2, 3), "🥈")
        self.assertEqual(medal(3, 1), "🥉")
        self.assertEqual(medal(4, 9), "")
        self.assertEqual(medal(1, 0), "")

    def test_nobody_gets_a_medal_when_everyone_is_at_zero(self):
        ranked = rank_students([row(1, 0), row(2, 0)])
        self.assertEqual([medal(p, s.tickets) for p, s in ranked], ["", ""])


if __name__ == "__main__":
    unittest.main()