import unittest
from types import SimpleNamespace

from core.celebration import MINUS, build_celebration, position_of


def result(kind="tickets", applied=1, number=8, name="Martin"):
    return SimpleNamespace(
        kind=kind, applied=applied, number=number, name=name, total=3
    )


def student(number, tickets):
    return SimpleNamespace(number=number, tickets=tickets, freezes=0, name="x")


class BuildTests(unittest.TestCase):
    def test_ticket_awarded(self):
        c = build_celebration(result(), rank=3)
        self.assertEqual(c.style, "ticket")
        self.assertEqual(c.label, "Ticket Awarded!")
        self.assertEqual(c.amount_text, "+1")
        self.assertEqual(c.rank_text, "#8")
        self.assertEqual(c.hero, "ticket")
        self.assertEqual(c.badge_icon, "ticket")
        self.assertTrue(c.confetti)
        self.assertFalse(c.crown)

    def test_several_tickets_use_the_plural(self):
        c = build_celebration(result(applied=3))
        self.assertEqual(c.label, "Tickets Awarded!")
        self.assertEqual(c.amount_text, "+3")

    def test_crown_only_for_first_place(self):
        self.assertTrue(build_celebration(result(), rank=1).crown)
        self.assertFalse(build_celebration(result(), rank=2).crown)
        self.assertFalse(build_celebration(result(), rank=None).crown)

    def test_ticket_removed_is_muted(self):
        c = build_celebration(result(applied=-1), rank=1)
        self.assertEqual(c.style, "muted")
        self.assertEqual(c.label, "Ticket Removed")
        self.assertEqual(c.amount_text, MINUS + "1")
        self.assertFalse(c.crown)
        self.assertFalse(c.confetti)

    def test_spanish_freeze(self):
        c = build_celebration(result(kind="freezes"))
        self.assertEqual(c.style, "freeze")
        self.assertEqual(c.label, "Spanish Freeze")
        self.assertEqual(c.hero, "snowflake")
        self.assertEqual(c.badge_icon, "snowflake")
        self.assertTrue(c.snow)
        self.assertEqual(c.amount_text, "+1")

    def test_unfreeze(self):
        c = build_celebration(result(kind="freezes", applied=-1))
        self.assertEqual(c.style, "unfreeze")
        self.assertEqual(c.label, "Unfreeze!")
        self.assertEqual(c.hero, "ice")
        self.assertTrue(c.drops)
        self.assertEqual(c.amount_text, MINUS + "1")

    def test_undo_is_muted_and_keeps_the_kind(self):
        c = build_celebration(result(kind="freezes", applied=-1), undone=True)
        self.assertEqual(c.style, "muted")
        self.assertEqual(c.label, "Undone")
        self.assertEqual(c.hero, "snowflake")
        c = build_celebration(result(applied=-1), undone=True)
        self.assertEqual(c.hero, "ticket")
        self.assertFalse(c.crown)

    def test_name_spaces_are_cleaned(self):
        c = build_celebration(result(name="  Ana   María "))
        self.assertEqual(c.name, "Ana María")


class PositionTests(unittest.TestCase):
    def test_first_place(self):
        students = [student(1, 2), student(2, 5), student(3, 1)]
        self.assertEqual(position_of(students, 2), 1)
        self.assertEqual(position_of(students, 1), 2)
        self.assertEqual(position_of(students, 3), 3)

    def test_ties_share_the_place(self):
        students = [student(1, 3), student(2, 3), student(3, 1)]
        self.assertEqual(position_of(students, 1), 1)
        self.assertEqual(position_of(students, 2), 1)

    def test_no_tickets_means_no_place(self):
        self.assertIsNone(position_of([student(1, 0), student(2, 0)], 1))

    def test_unknown_student(self):
        self.assertIsNone(position_of([student(1, 2)], 9))


if __name__ == "__main__":
    unittest.main()
