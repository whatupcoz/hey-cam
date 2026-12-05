import unittest

from core.phrasal_split import split_phrasal
from modules.vocabulary.open_words import parse_phrase, phrase_options


class SplitTests(unittest.TestCase):
    def test_common_cases(self):
        self.assertEqual(split_phrasal("workout"), "work out")
        self.assertEqual(split_phrasal("pickup"), "pick up")
        self.assertEqual(split_phrasal("breakup"), "break up")
        self.assertEqual(split_phrasal("checkin"), "check in")
        self.assertEqual(split_phrasal("lookafter"), "look after")
        self.assertEqual(split_phrasal("setup"), "set up")

    def test_other_words_stay(self):
        for word in ("about", "without", "outside", "input", "coming", "harbor", "up"):
            self.assertEqual(split_phrasal(word), word)

    def test_already_split(self):
        self.assertEqual(split_phrasal("work out"), "work out")


class ParsePhraseTests(unittest.TestCase):
    def test_phrasal_verb_is_split(self):
        self.assertEqual(
            parse_phrase("phrasal verb workout"), ("work out", "phrasal verb")
        )
        self.assertEqual(
            parse_phrase("freeze verb pickup"), ("pick up", "phrasal verb")
        )

    def test_other_types_are_not_split(self):
        self.assertEqual(parse_phrase("noun workout"), ("workout", "noun"))
        self.assertEqual(
            parse_phrase("compound noun checkout"), ("checkout", "compound noun")
        )

    def test_no_duplicate_option_after_split(self):
        options = phrase_options(
            ["phrasal verb workout", "phrasal verb work out", "phrasal verb work our"]
        )
        self.assertEqual(
            options,
            [("work out", "phrasal verb"), ("work our", "phrasal verb")],
        )


if __name__ == "__main__":
    unittest.main()
