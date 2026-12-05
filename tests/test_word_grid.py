import unittest

from core.word_grid import (
    CELL_H,
    CELL_W,
    DETAILS_MIN_SCALE,
    GAP,
    MAX_SCALE,
    best_grid,
    cell_rects,
    show_details,
)

AREA = (1700.0, 800.0)


class BestGridTests(unittest.TestCase):
    def test_every_count_fits_inside_the_area(self):
        width, height = AREA
        for count in range(1, 61):
            grid = best_grid(count, width, height)
            rects = cell_rects(grid, count, width, height)
            self.assertEqual(len(rects), count)
            self.assertGreaterEqual(grid.columns * grid.rows, count)
            for x, y, w, h in rects:
                self.assertGreaterEqual(x, -1e-6, count)
                self.assertGreaterEqual(y, -1e-6, count)
                self.assertLessEqual(x + w, width + 1e-6, count)
                self.assertLessEqual(y + h, height + 1e-6, count)

    def test_cells_never_overlap(self):
        width, height = AREA
        for count in (1, 2, 5, 7, 13, 30, 47):
            grid = best_grid(count, width, height)
            rects = cell_rects(grid, count, width, height)
            for i, (x1, y1, w1, h1) in enumerate(rects):
                for x2, y2, w2, h2 in rects[i + 1:]:
                    apart = (
                        x1 + w1 <= x2 + 1e-6 or x2 + w2 <= x1 + 1e-6
                        or y1 + h1 <= y2 + 1e-6 or y2 + h2 <= y1 + 1e-6
                    )
                    self.assertTrue(apart, (count, (x1, y1), (x2, y2)))

    def test_the_cell_keeps_its_design_shape(self):
        grid = best_grid(12, *AREA)
        self.assertAlmostEqual(grid.cell_width / grid.cell_height, CELL_W / CELL_H)
        self.assertAlmostEqual(grid.cell_width, CELL_W * grid.scale)

    def test_more_words_never_make_the_cells_bigger(self):
        scales = [best_grid(count, *AREA).scale for count in range(1, 41)]
        for before, after in zip(scales, scales[1:]):
            self.assertLessEqual(after, before + 1e-9)

    def test_one_word_is_capped(self):
        grid = best_grid(1, *AREA)
        self.assertEqual(grid.scale, MAX_SCALE)
        self.assertEqual((grid.columns, grid.rows), (1, 1))

    def test_a_wide_area_prefers_more_columns_than_rows(self):
        grid = best_grid(12, 1700, 500)
        self.assertGreater(grid.columns, grid.rows)

    def test_a_tall_area_prefers_more_rows_than_columns(self):
        grid = best_grid(6, 500, 1500)
        self.assertGreater(grid.rows, grid.columns)

    def test_invalid_input(self):
        with self.assertRaises(ValueError):
            best_grid(0, *AREA)
        with self.assertRaises(ValueError):
            best_grid(3, 0, 0)

    def test_thirty_words_still_fit_on_a_full_hd_screen(self):
        # La tarjeta de repaso mide unos 1760 x 960 en una pantalla de 1920 x 1080
        grid = best_grid(30, 1704, 856)
        self.assertGreater(grid.scale, 0.5)


class CellRectsTests(unittest.TestCase):
    def test_the_last_row_is_centered(self):
        width, height = 1000.0, 800.0
        grid = best_grid(5, width, height)
        self.assertEqual(grid.columns, 3)  # tres arriba y dos abajo
        rects = cell_rects(grid, 5, width, height)
        last = rects[3:]
        left = last[0][0]
        right = last[-1][0] + last[-1][2]
        self.assertAlmostEqual(left + right, width, places=5)

    def test_the_whole_grid_is_centered(self):
        width, height = AREA
        grid = best_grid(8, width, height)
        rects = cell_rects(grid, 8, width, height)
        left = min(r[0] for r in rects)
        right = max(r[0] + r[2] for r in rects)
        top = min(r[1] for r in rects)
        bottom = max(r[1] + r[3] for r in rects)
        self.assertAlmostEqual(left + right, width, places=5)
        self.assertAlmostEqual(top + bottom, height, places=5)

    def test_the_gap_between_neighbors(self):
        width, height = AREA
        grid = best_grid(9, width, height)
        rects = cell_rects(grid, 9, width, height)
        first, second = rects[0], rects[1]
        self.assertAlmostEqual(second[0] - (first[0] + first[2]), GAP)


class DetailsTests(unittest.TestCase):
    def test_details_only_when_cells_are_big_enough(self):
        self.assertTrue(show_details(best_grid(4, *AREA)))
        big = best_grid(80, 1000, 500)
        self.assertLess(big.scale, DETAILS_MIN_SCALE)
        self.assertFalse(show_details(big))


if __name__ == "__main__":
    unittest.main()
