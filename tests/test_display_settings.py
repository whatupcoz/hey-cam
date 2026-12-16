import tempfile
import unittest
from pathlib import Path

from core.settings import DEFAULTS, Settings


class DisplaySettingsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "HeyCam" / "settings.json"

    def tearDown(self):
        self._tmp.cleanup()

    def write_raw(self, text):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(text, encoding="utf-8")

    def test_students_see_timer_and_vocabulary_by_default(self):
        settings = Settings(self.path)
        settings.load()
        self.assertTrue(settings.get("show_timer_to_students"))
        self.assertTrue(settings.get("show_vocabulary_to_students"))

    def test_defaults_include_the_display_options(self):
        self.assertIn("show_timer_to_students", DEFAULTS)
        self.assertIn("show_vocabulary_to_students", DEFAULTS)

    def test_choices_are_remembered(self):
        settings = Settings(self.path)
        settings.set("show_timer_to_students", False)
        settings.set("show_vocabulary_to_students", False)
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertFalse(loaded.get("show_timer_to_students"))
        self.assertFalse(loaded.get("show_vocabulary_to_students"))

    def test_hands_up_is_shown_by_default_and_the_choice_is_remembered(self):
        settings = Settings(self.path)
        settings.load()
        self.assertIs(settings.get("show_hands_up_to_students"), True)
        settings.set("show_hands_up_to_students", False)
        self.assertTrue(settings.save())
        loaded = Settings(self.path)
        loaded.load()
        self.assertIs(loaded.get("show_hands_up_to_students"), False)

    def test_hands_up_value_that_is_not_a_boolean_is_ignored(self):
        self.write_raw('{"show_hands_up_to_students": "no"}')
        settings = Settings(self.path)
        settings.load()
        self.assertIs(settings.get("show_hands_up_to_students"), True)

    def test_values_that_are_not_booleans_are_ignored(self):
        self.write_raw(
            '{"show_timer_to_students": "no", "show_vocabulary_to_students": 0}'
        )
        settings = Settings(self.path)
        settings.load()
        self.assertTrue(settings.get("show_timer_to_students"))
        self.assertTrue(settings.get("show_vocabulary_to_students"))

    def test_an_old_file_without_the_options_keeps_the_defaults(self):
        self.write_raw('{"sound_enabled": false}')
        settings = Settings(self.path)
        settings.load()
        self.assertFalse(settings.get("sound_enabled"))
        self.assertTrue(settings.get("show_timer_to_students"))
        self.assertTrue(settings.get("show_vocabulary_to_students"))


if __name__ == "__main__":
    unittest.main()