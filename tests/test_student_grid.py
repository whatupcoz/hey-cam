import unittest

from core import student_grid as sg


class ColumnsTests(unittest.TestCase):
    def test_narrow_is_one_column(self):
        self.assertEqual(sg.columns_for(300), 1)
        self.assertEqual(sg.columns_for(519), 1)

    def test_wide_is_two_columns(self):
        self.assertEqual(sg.columns_for(520), 2)
        self.assertEqual(sg.columns_for(900), 2)


class CellTests(unittest.TestCase):
    def test_one_column_is_a_simple_list(self):
        cells = [sg.grid_cell(i, 5, 1) for i in range(5)]
        self.assertEqual(cells, [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0)])

    def test_two_columns_the_first_is_longer_when_odd(self):
        cells = [sg.grid_cell(i, 5, 2) for i in range(5)]
        self.assertEqual(cells, [(0, 0), (1, 0), (2, 0), (0, 1), (1, 1)])

    def test_two_columns_even(self):
        cells = [sg.grid_cell(i, 4, 2) for i in range(4)]
        self.assertEqual(cells, [(0, 0), (1, 0), (0, 1), (1, 1)])

    def test_a_single_student_stays_in_the_first_column(self):
        self.assertEqual(sg.grid_cell(0, 1, 2), (0, 0))


class AmountTextTests(unittest.TestCase):
    def test_add_and_remove(self):
        self.assertEqual(sg.amount_text("Add ticket", 1, 1), "Add ticket (+1)")
        self.assertEqual(sg.amount_text("Remove ticket", -1, 3), "Remove ticket (−3)")


if __name__ == "__main__":
    unittest.main()
