import unittest

from core.backdrop_math import MIN_SIDE, blur_sizes


class BlurSizesTests(unittest.TestCase):
    def check(self, width, height):
        small, steps = blur_sizes(width, height)
        self.assertLessEqual(small[0], width)
        self.assertLessEqual(small[1], height)
        self.assertGreaterEqual(small[0], min(width, MIN_SIDE))
        self.assertGreaterEqual(small[1], min(height, MIN_SIDE))
        self.assertEqual(steps[-1] if steps else small, (width, height))
        before = small
        for step in steps:
            self.assertGreater(step[0] + step[1], before[0] + before[1])
            self.assertLessEqual(step[0], before[0] * 2)
            self.assertLessEqual(step[1], before[1] * 2)
            self.assertLessEqual(step[0], width)
            self.assertLessEqual(step[1], height)
            before = step

    def test_common_screens(self):
        for size in ((1920, 1080), (1366, 768), (2560, 1440), (3840, 2160), (1280, 720)):
            self.check(*size)

    def test_full_hd_numbers(self):
        small, steps = blur_sizes(1920, 1080)
        self.assertEqual(small, (96, 54))
        self.assertEqual(steps[-1], (1920, 1080))
        self.assertLessEqual(len(steps), 6)

    def test_tiny_images_do_not_loop(self):
        for size in ((1, 1), (5, 3), (7, 2), (100, 4)):
            self.check(*size)

    def test_zero_is_treated_as_one(self):
        small, steps = blur_sizes(0, 0)
        self.assertEqual(small, (1, 1))
        self.assertEqual(steps, [])


if __name__ == "__main__":
    unittest.main()
