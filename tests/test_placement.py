import unittest

from core.placement import (
    SCREEN_MARGIN,
    bottom_left,
    clamp,
    inside,
    settle,
    top_center,
    top_right,
)

SCREEN = (0, 0, 1920, 1080)
SECOND = (1920, 0, 1366, 768)  # una pantalla a la derecha de la principal


class CornerTests(unittest.TestCase):
    def test_bottom_left_leaves_the_shared_margin(self):
        self.assertEqual(
            bottom_left(SCREEN, 150), (SCREEN_MARGIN, 1080 - 150 - SCREEN_MARGIN)
        )
        # en una pantalla a la derecha de la principal
        self.assertEqual(
            bottom_left(SECOND, 100), (1920 + SCREEN_MARGIN, 768 - 100 - SCREEN_MARGIN)
        )

    def test_top_right_leaves_the_shared_margin(self):
        x, y = top_right(SCREEN, 560)
        self.assertEqual((x, y), (1920 - 560 - SCREEN_MARGIN, SCREEN_MARGIN))

    def test_top_right_on_a_second_screen(self):
        x, y = top_right(SECOND, 560)
        self.assertEqual(x + 560 + SCREEN_MARGIN, 1920 + 1366)
        self.assertEqual(y, SECOND[1] + SCREEN_MARGIN)

    def test_top_center_is_centered_and_at_the_margin(self):
        x, y = top_center(SCREEN, 440)
        self.assertEqual(x, (1920 - 440) // 2)
        self.assertEqual(y, SCREEN_MARGIN)

    def test_a_custom_margin_is_used(self):
        self.assertEqual(top_right(SCREEN, 100, margin=50), (1770, 50))


class ClampTests(unittest.TestCase):
    def test_a_window_already_inside_does_not_move(self):
        self.assertEqual(clamp(500, 200, 300, 100, SCREEN), (500, 200))

    def test_a_window_past_the_right_edge_is_pulled_back(self):
        x, _y = clamp(1800, 100, 560, 150, SCREEN)
        self.assertEqual(x + 560, 1920 - SCREEN_MARGIN)

    def test_a_window_past_the_bottom_edge_is_pulled_up(self):
        _x, y = clamp(100, 1070, 300, 150, SCREEN)
        self.assertEqual(y + 150, 1080 - SCREEN_MARGIN)

    def test_a_window_past_the_left_and_top_edges_gets_the_margin(self):
        self.assertEqual(
            clamp(-50, 0, 300, 100, SCREEN), (SCREEN_MARGIN, SCREEN_MARGIN)
        )

    def test_it_works_on_a_screen_that_does_not_start_at_zero(self):
        x, y = clamp(3200, 700, 560, 150, SECOND)
        self.assertEqual(x + 560, 1920 + 1366 - SCREEN_MARGIN)
        self.assertEqual(y + 150, 768 - SCREEN_MARGIN)
        x, _y = clamp(1900, 10, 300, 100, SECOND)
        self.assertEqual(x, 1920 + SCREEN_MARGIN)

    def test_a_window_bigger_than_the_area_sticks_to_the_top_left(self):
        self.assertEqual(
            clamp(100, 100, 3000, 2000, SCREEN), (SCREEN_MARGIN, SCREEN_MARGIN)
        )

    def test_the_vocabulary_widget_saved_near_the_right_edge(self):
        # El caso real: se guardó el centro del widget cerca del borde y la
        # mitad derecha quedaba fuera de la pantalla
        laptop = (0, 0, 1366, 768)
        saved_center = 1350
        x, _y = clamp(saved_center - 280, 24, 560, 150, laptop)
        self.assertLessEqual(x + 560, 1366 - SCREEN_MARGIN)


class SettleTests(unittest.TestCase):
    def test_a_window_a_little_too_low_is_pulled_up_to_the_margin(self):
        # El caso real: la franja se guardó con el margen anterior
        x, y = settle(700, SCREEN_MARGIN + 8, 440, 48, SCREEN)
        self.assertEqual((x, y), (700, SCREEN_MARGIN))

    def test_near_the_right_edge_it_sticks_to_the_margin(self):
        x, _y = settle(1920 - 560 - SCREEN_MARGIN - 10, 300, 560, 150, SCREEN)
        self.assertEqual(x + 560, 1920 - SCREEN_MARGIN)

    def test_near_the_left_and_bottom_edges_it_sticks_too(self):
        x, y = settle(SCREEN_MARGIN + 5, 1080 - 100 - SCREEN_MARGIN - 5, 300, 100, SCREEN)
        self.assertEqual(x, SCREEN_MARGIN)
        self.assertEqual(y + 100, 1080 - SCREEN_MARGIN)

    def test_a_window_far_from_the_edges_does_not_move(self):
        self.assertEqual(settle(700, 400, 300, 100, SCREEN), (700, 400))

    def test_a_window_past_the_edge_lands_on_the_margin(self):
        x, y = settle(1900, -30, 560, 150, SCREEN)
        self.assertEqual(x + 560, 1920 - SCREEN_MARGIN)
        self.assertEqual(y, SCREEN_MARGIN)

    def test_without_snap_it_only_clamps(self):
        self.assertEqual(
            settle(500, SCREEN_MARGIN + 8, 300, 100, SCREEN, snap=0),
            (500, SCREEN_MARGIN + 8),
        )


class InsideTests(unittest.TestCase):
    def test_points_inside_and_outside(self):
        self.assertTrue(inside(SCREEN, 0, 0))
        self.assertTrue(inside(SCREEN, 1919, 1079))
        self.assertFalse(inside(SCREEN, 1920, 500))
        self.assertFalse(inside(SCREEN, -1, 500))
        self.assertFalse(inside(SECOND, 100, 100))


if __name__ == "__main__":
    unittest.main()
