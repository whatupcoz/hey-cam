import json
import tempfile
import unittest
from pathlib import Path

from core import command_processor as cp
from core.settings import DEFAULTS, Settings
from modules.vocabulary import choice
from modules.vocabulary.common_words import COMMON_WORDS


class CommonWordsTests(unittest.TestCase):
    def test_basic_content(self):
        self.assertIn("world", COMMON_WORDS)
        self.assertIn("work", COMMON_WORDS)
        self.assertEqual(len(COMMON_WORDS), len(set(COMMON_WORDS)))
        self.assertTrue(all(w == w.lower() and w.isalpha() for w in COMMON_WORDS))


class PlanChoicesTests(unittest.TestCase):
    def test_known_neighbor_is_offered(self):
        options = choice.plan_choices("work", ["work", "world"], "medium")
        self.assertEqual(options[:2], ["work", "world"])

    def test_the_recognized_word_comes_first(self):
        self.assertEqual(choice.plan_choices("Work", ["world"])[0], "work")

    def test_no_neighbors_means_no_question(self):
        self.assertEqual(choice.plan_choices("harbor", ["lantern", "anchor"]), [])

    def test_off_never_asks(self):
        self.assertEqual(choice.plan_choices("work", ["world"], "off"), [])

    def test_never_more_than_four(self):
        known = ["word", "worm", "wore", "wok", "wort", "worn"]
        self.assertLessEqual(len(choice.plan_choices("work", known, "high")), 4)

    def test_common_words_only_ask_when_very_close(self):
        self.assertEqual(choice.plan_choices("boat", [], "medium")[:2], ["boat", "boot"])
        self.assertEqual(choice.plan_choices("table", [], "medium"), [])

    def test_invalid_sensitivity_falls_back(self):
        self.assertEqual(choice.valid_sensitivity("nope"), choice.DEFAULT_SENSITIVITY)
        self.assertEqual(choice.valid_sensitivity("high"), "high")

    def test_describe(self):
        self.assertEqual(choice.describe(["work", "world"]), "1 work · 2 world")


class ChoiceStateTests(unittest.TestCase):
    def test_pick(self):
        state = choice.ChoiceState(("work", "world", "walk"))
        self.assertEqual(state.pick(1), "work")
        self.assertEqual(state.pick(3), "walk")
        self.assertEqual(state.pick(4), "")
        self.assertEqual(state.pick(0), "")
        self.assertEqual(state.pick("2"), "")

    def test_needs_between_two_and_four_options(self):
        with self.assertRaises(ValueError):
            choice.ChoiceState(("work",))
        with self.assertRaises(ValueError):
            choice.ChoiceState(("a", "b", "c", "d", "e"))


class ChoiceCommandTests(unittest.TestCase):
    def tearDown(self):
        cp.set_choice_count(0)

    def test_phrases_only_exist_while_options_are_open(self):
        self.assertIsNone(cp.parse_command("option one"))
        self.assertIsNone(cp.parse_command("cancel options"))
        cp.set_choice_count(3)
        self.assertEqual(
            cp.parse_command("option two"), cp.Command("vocabulary.choose", target=2)
        )
        self.assertEqual(
            cp.parse_command("cancel options"), cp.Command("vocabulary.cancel_choice")
        )
        cp.set_choice_count(0)
        self.assertIsNone(cp.parse_command("option two"))

    def test_only_as_many_numbers_as_options(self):
        cp.set_choice_count(2)
        self.assertIsNotNone(cp.parse_command("option two"))
        self.assertIsNone(cp.parse_command("option three"))

    def test_phrases_are_in_the_grammar_only_while_open(self):
        self.assertNotIn("option one", cp.vosk_grammar())
        cp.set_choice_count(4)
        grammar = cp.vosk_grammar()
        for phrase in ("option one", "option four", "cancel options"):
            self.assertIn(phrase, grammar)

    def test_count_is_clamped(self):
        cp.set_choice_count(99)
        self.assertIsNotNone(cp.parse_command("option four"))
        cp.set_choice_count(-1)
        self.assertIsNone(cp.parse_command("option one"))


class SettingsTests(unittest.TestCase):
    def _load(self, data):
        folder = tempfile.mkdtemp()
        path = Path(folder) / "settings.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        settings = Settings(path)
        settings.load()
        return settings

    def test_default_is_medium(self):
        self.assertEqual(DEFAULTS["vocabulary_confirmation"], "medium")
        self.assertEqual(Settings(Path(tempfile.mkdtemp()) / "x.json").get(
            "vocabulary_confirmation"), "medium")

    def test_saved_value_is_kept(self):
        for value in ("off", "low", "medium", "high"):
            settings = self._load({"vocabulary_confirmation": value})
            self.assertEqual(settings.get("vocabulary_confirmation"), value)

    def test_bad_value_is_ignored(self):
        settings = self._load({"vocabulary_confirmation": "always"})
        self.assertEqual(settings.get("vocabulary_confirmation"), "medium")
        settings = self._load({"vocabulary_confirmation": 3})
        self.assertEqual(settings.get("vocabulary_confirmation"), "medium")


if __name__ == "__main__":
    unittest.main()
