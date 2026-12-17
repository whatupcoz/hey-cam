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

    def test_the_other_two_forms_are_accepted_too(self):
        self.assertEqual(extract_open_word("what does umbrella mean"), "umbrella")
        self.assertEqual(extract_open_word("define umbrella"), "umbrella")

    def test_extra_text_before_or_after_is_not_accepted(self):
        self.assertEqual(extract_open_word("so what's the meaning of umbrella"), "")
        self.assertEqual(
            extract_open_word("what's the meaning of umbrella please"), "umbrella"
        )
        self.assertEqual(
            extract_open_word("what's the meaning of umbrella is it"), ""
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

    def test_up_to_three_words_are_accepted(self):
        self.assertEqual(extract_open_word("what's the meaning of ice cream"), "ice cream")
        self.assertEqual(
            extract_open_word("what's the meaning of bus stop"), "bus stop"
        )
        self.assertEqual(
            extract_open_word("what's the meaning of mother in law"), "mother in law"
        )

    def test_more_than_three_words_are_ignored(self):
        self.assertEqual(
            extract_open_word("what's the meaning of one two three four"), ""
        )
        self.assertEqual(
            extract_open_word("what's the meaning of big red bus stop"), ""
        )

    def test_filler_at_the_edges_is_dropped(self):
        self.assertEqual(
            extract_open_word("what's the meaning of the bus stop"), "bus stop"
        )
        self.assertEqual(extract_open_word("define a haircut"), "haircut")
        self.assertEqual(extract_open_word("what's the meaning of this bus"), "")
        self.assertEqual(extract_open_word("what's the meaning of bus and"), "")

    def test_readings_of_the_voice_check(self):
        # lo que el reconocedor libre oyo de verdad (voice_check, 2026-12-17)
        self.assertEqual(
            extract_open_word("what's the meaning of living room"), "living room"
        )
        self.assertEqual(
            extract_open_word("what's the meaning of leaving room"), "leaving room"
        )
        self.assertEqual(extract_open_word("what does tooth brush mean"), "tooth brush")
        self.assertEqual(extract_open_word("define ice cream"), "ice cream")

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