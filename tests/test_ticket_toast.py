import unittest
from types import SimpleNamespace

from core.ticket_toast import FREEZE, GAIN, MUTED, build_toast


def result(kind, applied, name="David", number=12):
    return SimpleNamespace(kind=kind, applied=applied, name=name, number=number)


class ToastTests(unittest.TestCase):
    def test_tickets_gained(self):
        toast = build_toast(result("tickets", 2))
        self.assertEqual((toast.icon, toast.name, toast.amount_text, toast.tone),
                         ("ticket", "David", "+2 tickets", GAIN))

    def test_one_ticket_is_singular(self):
        self.assertEqual(build_toast(result("tickets", 1)).amount_text, "+1 ticket")

    def test_tickets_removed_are_muted(self):
        toast = build_toast(result("tickets", -3))
        self.assertEqual(toast.amount_text, "−3 tickets")
        self.assertEqual(toast.tone, MUTED)

    def test_freeze_and_unfreeze(self):
        self.assertEqual(build_toast(result("freezes", 1)).amount_text, "Spanish Freeze")
        toast = build_toast(result("freezes", -1))
        self.assertEqual((toast.amount_text, toast.tone, toast.icon),
                         ("Unfrozen", FREEZE, "snowflake"))

    def test_undone_and_no_change(self):
        toast = build_toast(result("tickets", -1), undone=True)
        self.assertEqual((toast.amount_text, toast.tone), ("Undone", MUTED))
        self.assertEqual(build_toast(result("tickets", 0)).amount_text, "No change")

    def test_name_spaces_are_cleaned_and_no_total_or_number_is_shown(self):
        toast = build_toast(result("tickets", 2, name="  Ana   Maria "))
        self.assertEqual(toast.name, "Ana Maria")
        self.assertFalse(hasattr(toast, "number"))
        self.assertFalse(hasattr(toast, "total"))


if __name__ == "__main__":
    unittest.main()
