import importlib.util
import unittest
from pathlib import Path

from core.command_processor import set_vocabulary_categories, set_vocabulary_words

PATH = Path(__file__).resolve().parent.parent / "tools" / "voice_check.py"
spec = importlib.util.spec_from_file_location("voice_check", PATH)
voice_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(voice_check)


class DescribeOutcomeTests(unittest.TestCase):
    def setUp(self):
        set_vocabulary_words([])
        set_vocabulary_categories({})

    def tearDown(self):
        self.setUp()

    def test_too_many_words_explains_the_limit(self):
        result, reason = voice_check.describe_outcome(
            "x", ["what's the meaning of one two three four"]
        )
        self.assertEqual(result, "NO HARIA NADA")
        self.assertIn("4 palabras", reason)

    def test_two_words_outside_the_list_are_now_searched(self):
        result, reason = voice_check.describe_outcome(
            "what's the meaning of fast up", ["what's the meaning of bus stop"]
        )
        self.assertIn("'bus stop'", result)
        self.assertEqual(reason, "")

    def test_one_word_outside_the_list_is_searched(self):
        result, reason = voice_check.describe_outcome(
            "x", ["what's the meaning of toothbrush"]
        )
        self.assertIn("'toothbrush'", result)
        self.assertEqual(reason, "")

    def test_type_first_accepts_several_words(self):
        result, _ = voice_check.describe_outcome("x", ["compound noun bus stop"])
        self.assertIn("'bus stop' (compound noun)", result)

    def test_only_the_type_says_the_word_is_missing(self):
        result, reason = voice_check.describe_outcome("x", ["compound noun"])
        self.assertEqual(result, "NO HARIA NADA")
        self.assertIn("falta la palabra", reason)

    def test_nothing_heard(self):
        result, reason = voice_check.describe_outcome("x", [])
        self.assertEqual(result, "NO HARIA NADA")
        self.assertIn("no oyo nada", reason)

    def test_a_listed_word_is_shown_and_disagreement_offers_a_choice(self):
        set_vocabulary_words(["ice cream"])
        result, _ = voice_check.describe_outcome(
            "define ice cream", ["define ice cream"]
        )
        self.assertIn("palabra de la lista", result)
        result, _ = voice_check.describe_outcome(
            "define ice cream", ["define notebook"]
        )
        self.assertIn("elegir", result)


if __name__ == "__main__":
    unittest.main()
