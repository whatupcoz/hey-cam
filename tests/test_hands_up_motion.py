import unittest

from core.hands_up_motion import (
    APPEAR_MS,
    LEAVE_MS,
    appear,
    approach,
    ease_out_back,
    is_finished,
    leave,
)


class EasingTests(unittest.TestCase):
    def test_starts_at_zero_and_ends_at_one(self):
        self.assertAlmostEqual(ease_out_back(0), 0.0)
        self.assertAlmostEqual(ease_out_back(1), 1.0)

    def test_overshoots_before_settling(self):
        values = [ease_out_back(step / 20) for step in range(21)]
        self.assertGreater(max(values), 1.0)

    def test_outside_the_range_is_clamped(self):
        self.assertAlmostEqual(ease_out_back(-3), 0.0)
        self.assertAlmostEqual(ease_out_back(9), 1.0)


class AppearLeaveTests(unittest.TestCase):
    def test_appearing_grows_and_fades_in(self):
        start_scale, start_opacity = appear(0)
        end_scale, end_opacity = appear(APPEAR_MS)
        self.assertLess(start_scale, 0.5)
        self.assertEqual(start_opacity, 0.0)
        self.assertAlmostEqual(end_scale, 1.0)
        self.assertEqual(end_opacity, 1.0)

    def test_fully_opaque_before_the_bounce_ends(self):
        self.assertEqual(appear(APPEAR_MS * 0.5)[1], 1.0)

    def test_leaving_fades_out_and_drops(self):
        scale, opacity, drop = leave(0)
        self.assertEqual((scale, opacity, drop), (1.0, 1.0, 0.0))
        scale, opacity, drop = leave(LEAVE_MS)
        self.assertEqual(opacity, 0.0)
        self.assertEqual(drop, 1.0)
        self.assertLess(scale, 1.0)

    def test_is_finished(self):
        self.assertFalse(is_finished(100, LEAVE_MS))
        self.assertTrue(is_finished(LEAVE_MS, LEAVE_MS))


class ApproachTests(unittest.TestCase):
    def test_moves_toward_the_target_without_passing_it(self):
        position = 0.0
        for _ in range(200):
            position = approach(position, 100.0, 0.016)
            self.assertLessEqual(position, 100.0)
        self.assertEqual(position, 100.0)

    def test_moves_in_both_directions(self):
        self.assertLess(approach(100.0, 0.0, 0.016), 100.0)
        self.assertGreater(approach(0.0, 100.0, 0.016), 0.0)

    def test_close_enough_snaps(self):
        self.assertEqual(approach(99.8, 100.0, 0.016), 100.0)


if __name__ == "__main__":
    unittest.main()
