import unittest

from core.grouping import HIGH, LOW, MEDIUM, NONE
from core import grouping_summary as gs


class LevelCountsTests(unittest.TestCase):
    def test_counts_in_fixed_order(self):
        levels = {1: HIGH, 2: LOW, 3: LOW, 4: NONE, 5: MEDIUM, 6: HIGH}
        self.assertEqual(
            gs.level_counts(levels),
            [(HIGH, 2), (MEDIUM, 1), (LOW, 2), (NONE, 1)],
        )

    def test_empty_gives_zeros(self):
        self.assertEqual(
            gs.level_counts({}), [(HIGH, 0), (MEDIUM, 0), (LOW, 0), (NONE, 0)]
        )

    def test_unknown_level_counts_as_unclassified(self):
        self.assertEqual(gs.level_counts({1: "raro"})[-1], (NONE, 1))


class TextTests(unittest.TestCase):
    def test_texts(self):
        self.assertEqual(gs.present_text(14, 16), "Present: 14 / 16")
        self.assertEqual(gs.level_text(NONE, 3), "Unclassified: 3")
        self.assertEqual(gs.level_text(HIGH, 8), "High: 8")


if __name__ == "__main__":
    unittest.main()
