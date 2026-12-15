import unittest

from core.hands_report import LOW_HANDS, ai_line, hands_summary

STUDENTS = [(1, "Martha"), (2, "Petunia"), (3, "Francisco"), (4, "Martina")]


def hand(raised, attended=0, camera=0):
    return {"raised": raised, "attended": attended, "camera": camera}


class SummaryTests(unittest.TestCase):
    def test_no_data_means_no_summary(self):
        self.assertIsNone(hands_summary({}, STUDENTS))
        self.assertIsNone(hands_summary(None, STUDENTS))
        self.assertIsNone(hands_summary({1: hand(0, 0)}, STUDENTS))

    def test_totals_and_who_raised(self):
        data = {1: hand(3, 2), 2: hand(1, 1)}
        summary = hands_summary(data, STUDENTS)
        self.assertEqual(summary["raised"], 4)
        self.assertEqual(summary["attended"], 3)
        self.assertEqual(summary["with_hand"], 2)
        self.assertEqual(summary["class_size"], 4)

    def test_low_participation_includes_students_with_no_hands(self):
        data = {1: hand(4, 3), 2: hand(1, 1)}
        summary = hands_summary(data, STUDENTS)
        # los que no aparecen en los datos cuentan como 0; primero los de 0
        self.assertEqual(summary["low"], [(3, 0), (4, 0), (2, 1)])
        self.assertEqual(LOW_HANDS, 1)

    def test_raised_but_not_called(self):
        data = {1: hand(4, 1), 2: hand(2, 1), 3: hand(3, 3)}
        summary = hands_summary(data, STUDENTS)
        self.assertEqual(summary["not_called"], [(1, 4, 1)])

    def test_camera_flag(self):
        self.assertFalse(hands_summary({1: hand(2, 1)}, STUDENTS)["camera_used"])
        self.assertTrue(hands_summary({1: hand(2, 1, 1)}, STUDENTS)["camera_used"])

    def test_everyone_is_listed_in_order(self):
        summary = hands_summary({2: hand(1, 1)}, STUDENTS)
        self.assertEqual([n for n, _, _ in summary["everyone"]], [1, 2, 3, 4])


class AiLineTests(unittest.TestCase):
    def test_only_students_with_data_get_a_line(self):
        data = {1: hand(3, 2), 2: hand(1, 1)}
        self.assertEqual(
            ai_line(data, 1), "Hands Up: levantó la mano 3 veces; se le dio la palabra 2 veces"
        )
        self.assertEqual(
            ai_line(data, 2), "Hands Up: levantó la mano 1 vez; se le dio la palabra 1 vez"
        )
        self.assertIsNone(ai_line(data, 3))
        self.assertIsNone(ai_line(None, 3))


if __name__ == "__main__":
    unittest.main()
