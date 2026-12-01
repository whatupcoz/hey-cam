import unittest

from core.command_processor import Command
from modules.vocabulary.open_words import (
    STOP_WORDS,
    extract_open_word,
    open_word_command,
)


class ExtractOpenWordTests(unittest.TestCase):
    def test_the_two_valid_forms(self):
        self.assertEqual(extract_open_word("what's the meaning of umbrella"), "umbrella")
        self.assertEqual(
            extract_open_word("what is the meaning of umbrella"), "umbrella"
        )

    def test_case_and_spaces_do_not_matter(self):
        self.assertEqual(
            extract_open_word("  What's  The Meaning  Of   Umbrella "), "umbrella"
        )

    def test_other_forms_are_not_accepted(self):
        self.assertEqual(extract_open_word("what does umbrella mean"), "")
        self.assertEqual(extract_open_word("define umbrella"), "")

    def test_extra_text_before_or_after_is_not_accepted(self):
        self.assertEqual(extract_open_word("so what's the meaning of umbrella"), "")
        self.assertEqual(
            extract_open_word("what's the meaning of umbrella please"), ""
        )
        self.assertEqual(
            extract_open_word("let's check the meaning of umbrella"), ""
        )

    def test_filler_words_are_ignored(self):
        for word in ("this", "it", "the", "word", "here", "that", "those"):
            self.assertEqual(
                extract_open_word(f"what's the meaning of {word}"), "", word
            )

    def test_the_filler_list_has_only_lowercase_words(self):
        for word in STOP_WORDS:
            self.assertEqual(word, word.lower())
            self.assertEqual(word, word.strip())

    def test_several_words_are_ignored(self):
        self.assertEqual(extract_open_word("what's the meaning of well as"), "")
        self.assertEqual(extract_open_word("what's the meaning of ice cream"), "")

    def test_unknown_marks_are_ignored(self):
        self.assertEqual(extract_open_word("what's the meaning of [unk]"), "")
        self.assertEqual(extract_open_word("what's the meaning of crowded [unk]"), "")

    def test_one_letter_words_are_ignored(self):
        self.assertEqual(extract_open_word("what's the meaning of x"), "")

    def test_numbers_and_symbols_are_ignored(self):
        self.assertEqual(extract_open_word("what's the meaning of 123"), "")
        self.assertEqual(extract_open_word("what's the meaning of umbrella!"), "")
        self.assertEqual(extract_open_word("what's the meaning of a;b"), "")

    def test_apostrophes_and_hyphens_are_allowed(self):
        self.assertEqual(extract_open_word("what's the meaning of don't"), "don't")
        self.assertEqual(
            extract_open_word("what's the meaning of well-known"), "well-known"
        )

    def test_empty_or_odd_input(self):
        for text in ("", "   ", None, "[unk]", "what's the meaning of"):
            self.assertEqual(extract_open_word(text), "", repr(text))


class OpenWordCommandTests(unittest.TestCase):
    def test_the_command_carries_the_word(self):
        command = open_word_command("umbrella")
        self.assertEqual(command, Command("vocabulary.show", text="umbrella"))
        self.assertEqual(command.action, "vocabulary.show")
        self.assertEqual(command.text, "umbrella")


if __name__ == "__main__":
    unittest.main()