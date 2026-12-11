import unittest

from core.class_plan import default_plan
from core.stage_icons import DEFAULT_ICON, difference_text, stage_icon


class StageIconTests(unittest.TestCase):
    def test_default_stages_have_their_own_icons(self):
        icons = [stage_icon(s.name) for s in default_plan().stages]
        self.assertEqual(
            icons,
            ["target", "rocket", "play", "chart-column", "dumbbell", "users", "flag"],
        )

    def test_custom_names_use_the_default_icon(self):
        self.assertEqual(stage_icon("Game time"), DEFAULT_ICON)
        self.assertEqual(stage_icon(""), DEFAULT_ICON)

    def test_difference_text(self):
        self.assertEqual(difference_text(0, 100), "Matches the 100 min class")
        self.assertEqual(difference_text(-14, 100), "14 min short of 100")
        self.assertEqual(difference_text(5, 100), "5 min over 100")


if __name__ == "__main__":
    unittest.main()
