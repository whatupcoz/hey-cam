import unittest

from core.text_fit import (
    TITLE_SCALE,
    card_fits,
    fit_text_size,
    line_spacing,
    title_size,
)


def measure(text, pixel_size, bold):
    """Una letra de mentira: cada carácter mide 0.6 del tamaño (0.7 en negrita)
    y cada línea mide 1.3 veces el tamaño."""
    width = len(text) * pixel_size * (0.7 if bold else 0.6)
    return width, int(pixel_size * 1.3)


class SizesTests(unittest.TestCase):
    def test_the_title_is_bigger_than_the_names(self):
        for size in (12, 20, 44, 64):
            self.assertGreater(title_size(size), size)
        self.assertEqual(title_size(20), int(20 * TITLE_SCALE))

    def test_the_spacing_grows_with_the_size_and_has_a_floor(self):
        self.assertEqual(line_spacing(5), 2)
        self.assertEqual(line_spacing(10), 2)
        self.assertEqual(line_spacing(40), 8)


class FitTests(unittest.TestCase):
    def test_a_big_box_gets_the_limit(self):
        cards = [("Team Red", ["Ana", "Luis"])]
        self.assertEqual(fit_text_size(cards, 2000, 2000, measure, 44, 12), 44)

    def test_no_cards_gets_the_limit(self):
        self.assertEqual(fit_text_size([], 300, 300, measure, 44, 12), 44)

    def test_a_long_title_with_short_names_sets_the_size(self):
        # El caso del laptop: nombres cortos, pero "Team Turquoise" no cabía
        cards = [("Team Turquoise", ["Ana", "Leo"])]
        size = fit_text_size(cards, 150, 2000, measure, 44, 12)
        self.assertLess(size, 44)
        self.assertLessEqual(measure("Team Turquoise", title_size(size), True)[0], 150)
        # y un punto más grande ya no cabría
        self.assertGreater(
            measure("Team Turquoise", title_size(size + 1), True)[0], 150
        )

    def test_a_long_name_sets_the_size(self):
        cards = [("Team Red", ["Maria Fernanda"])]
        size = fit_text_size(cards, 120, 2000, measure, 44, 12)
        self.assertLessEqual(measure("Maria Fernanda", size, False)[0], 120)
        self.assertGreater(measure("Maria Fernanda", size + 1, False)[0], 120)

    def test_many_names_are_limited_by_the_height(self):
        cards = [("Team Red", ["Ana"] * 8)]
        size = fit_text_size(cards, 2000, 200, measure, 44, 12)
        self.assertTrue(card_fits(*cards[0], size, 2000, 200, measure))
        self.assertFalse(card_fits(*cards[0], size + 1, 2000, 200, measure))

    def test_all_the_cards_must_fit(self):
        easy = ("Team Red", ["Ana"])
        hard = ("Team Turquoise", ["Ana"] * 6)
        both = fit_text_size([easy, hard], 220, 260, measure, 44, 12)
        only_hard = fit_text_size([hard], 220, 260, measure, 44, 12)
        only_easy = fit_text_size([easy], 220, 260, measure, 44, 12)
        self.assertEqual(both, only_hard)
        self.assertLess(both, only_easy)

    def test_when_nothing_fits_it_returns_the_floor(self):
        cards = [("Team Turquoise", ["Maria Fernanda"] * 10)]
        self.assertEqual(fit_text_size(cards, 40, 40, measure, 44, 12), 12)

    def test_the_result_stays_between_the_floor_and_the_limit(self):
        for width in (30, 100, 300, 1000):
            for height in (30, 100, 300, 1000):
                size = fit_text_size(
                    [("Team Green", ["Ana", "Luis", "Maria"])],
                    width,
                    height,
                    measure,
                    44,
                    12,
                )
                self.assertGreaterEqual(size, 12)
                self.assertLessEqual(size, 44)

    def test_a_card_without_names_only_needs_the_title(self):
        self.assertTrue(card_fits("Team Red", [], 20, 300, 60, measure))
        self.assertFalse(card_fits("Team Red", [], 20, 300, 10, measure))


if __name__ == "__main__":
    unittest.main()
