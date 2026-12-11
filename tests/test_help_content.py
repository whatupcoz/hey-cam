import unittest

from core.command_processor import parse_command
from core.help_content import CATEGORY_KEYS, build_categories, command_icon, primary


class HelpContentTests(unittest.TestCase):
    def setUp(self):
        self.categories = build_categories("hey jarvis")

    def test_categories_follow_the_requested_order(self):
        self.assertEqual(tuple(c.key for c in self.categories), CATEGORY_KEYS)
        labels = [c.label for c in self.categories]
        self.assertEqual(
            labels,
            ["Voice & Setup", "Timer", "Class Flow", "Leaderboard", "Rewards",
             "Grouping", "Vocabulary"],
        )

    def test_voice_setup_has_the_four_steps_with_the_phrase(self):
        voice = self.categories[0]
        self.assertEqual(len(voice.steps), 4)
        self.assertIn("F8", voice.steps[0])
        self.assertIn("hey jarvis", voice.steps[1])

    def test_every_category_has_commands_and_text(self):
        for category in self.categories:
            with self.subTest(category=category.key):
                self.assertTrue(category.title and category.subtitle)
                self.assertTrue(any(s.commands for s in category.sections))

    def test_timer_covers_the_requested_actions(self):
        timer = next(c for c in self.categories if c.key == "timer")
        phrases = [p for s in timer.sections for p in s.commands]
        for needed in ("start the timer", "pause the timer", "resume the timer",
                       "reset the timer", "add one minute", "subtract one minute"):
            self.assertIn(needed, phrases)
        self.assertTrue(any(p.startswith("set ") for p in phrases))

    def test_primary_drops_aliases_and_spanish_notes(self):
        self.assertEqual(primary("start the timer (o: start timer)"), "start the timer")
        self.assertEqual(primary("undo  (deshace la última acción)"), "undo")

    def test_timer_commands_are_understood_by_the_processor(self):
        timer = next(c for c in self.categories if c.key == "timer")
        for section in timer.sections:
            for phrase in section.commands:
                with self.subTest(phrase=phrase):
                    self.assertIsNotNone(parse_command(phrase))

    def test_icons_are_known_names(self):
        for phrase in ("add one minute", "subtract one minute", "pause the timer",
                       "start class", "hide groups", "undo", "next word"):
            self.assertRegex(command_icon(phrase), r"^[a-z0-9-]+$")


if __name__ == "__main__":
    unittest.main()
