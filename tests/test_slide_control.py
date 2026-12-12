import unittest

from core.slide_control import KEYS, LABELS, VK_B, VK_RIGHT, plan_key


class SlideControlTests(unittest.TestCase):
    def test_next_in_the_slideshow(self):
        key, problem = plan_key("next", "screenClass")
        self.assertEqual(key, (VK_RIGHT, True))
        self.assertIsNone(problem)

    def test_black_screen_in_the_slideshow(self):
        key, _ = plan_key("black", "screenClass")
        self.assertEqual(key, (VK_B, False))

    def test_never_in_edit_mode(self):
        key, problem = plan_key("black", "PPTFrameClass")
        self.assertIsNone(key)
        self.assertIn("PPTFrameClass", problem)

    def test_never_in_other_windows(self):
        for window in ("Chrome_WidgetWin_1", "", None):
            key, _ = plan_key("next", window)
            self.assertIsNone(key)

    def test_unknown_action(self):
        key, problem = plan_key("delete", "screenClass")
        self.assertIsNone(key)
        self.assertTrue(problem)

    def test_every_action_has_a_label(self):
        self.assertEqual(set(KEYS), set(LABELS))


if __name__ == "__main__":
    unittest.main()