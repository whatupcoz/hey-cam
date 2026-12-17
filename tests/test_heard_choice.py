import unittest

from core.command_processor import Command
from modules.vocabulary import choice
from modules.vocabulary.open_words import extract_heard_word


class ExtractHeardWordTests(unittest.TestCase):
    def test_the_four_ways_to_ask(self):
        self.assertEqual(extract_heard_word("what's the meaning of wake"), "wake")
        self.assertEqual(extract_heard_word("what is the meaning of wake"), "wake")
        self.assertEqual(extract_heard_word("what does wake mean"), "wake")
        self.assertEqual(extract_heard_word("define wake"), "wake")

    def test_case_and_spaces(self):
        self.assertEqual(extract_heard_word("  Define   WAKE "), "wake")

    def test_other_phrases_give_nothing(self):
        self.assertEqual(extract_heard_word("start the timer"), "")
        self.assertEqual(extract_heard_word(""), "")
        self.assertEqual(extract_heard_word("define"), "")

    def test_up_to_three_words(self):
        self.assertEqual(extract_heard_word("define ice cream"), "ice cream")
        self.assertEqual(extract_heard_word("define one two three four"), "")

    def test_filler_and_short_words_are_ignored(self):
        self.assertEqual(extract_heard_word("what's the meaning of this"), "")
        self.assertEqual(extract_heard_word("define a"), "")

    def test_numbers_are_ignored(self):
        self.assertEqual(extract_heard_word("define 3"), "")


class CommandHeardFieldTests(unittest.TestCase):
    def test_default_is_empty_and_old_commands_still_equal(self):
        self.assertEqual(Command("vocabulary.show", text="work").heard, "")
        self.assertEqual(
            Command("vocabulary.show", text="work"),
            Command("vocabulary.show", text="work", heard=""),
        )
        self.assertNotEqual(
            Command("vocabulary.show", text="work"),
            Command("vocabulary.show", text="work", heard="wake"),
        )


class PlanWithHeardTests(unittest.TestCase):
    KNOWN = ["work", "world"]

    def test_disagreement_always_asks_with_both_words(self):
        options = choice.plan_choices("work", self.KNOWN, "medium", heard="wake")
        self.assertEqual(options[:2], ["work", "wake"])

    def test_disagreement_asks_even_with_nothing_similar(self):
        options = choice.plan_choices("harbor", [], "low", heard="arbor")
        self.assertEqual(options[:2], ["harbor", "arbor"])

    def test_disagreement_keeps_similar_words_after_the_two(self):
        options = choice.plan_choices("work", self.KNOWN, "medium", heard="wake")
        self.assertIn("world", options)
        self.assertEqual(len(options), len(set(options)))
        self.assertLessEqual(len(options), 4)

    def test_heard_word_is_not_repeated(self):
        options = choice.plan_choices("work", self.KNOWN, "medium", heard="world")
        self.assertEqual(options.count("world"), 1)
        self.assertEqual(options[:2], ["work", "world"])

    def test_agreement_does_not_ask_unless_sensitivity_is_high(self):
        self.assertEqual(
            choice.plan_choices("work", self.KNOWN, "medium", heard="work"), []
        )
        self.assertEqual(
            choice.plan_choices("work", self.KNOWN, "low", heard="Work"), []
        )
        high = choice.plan_choices("work", self.KNOWN, "high", heard="work")
        self.assertEqual(high[0], "work")
        self.assertIn("world", high)

    def test_without_a_second_opinion_the_old_rule_applies(self):
        self.assertEqual(
            choice.plan_choices("work", self.KNOWN, "medium", heard="")[:2],
            ["work", "world"],
        )

    def test_off_never_asks(self):
        self.assertEqual(
            choice.plan_choices("work", self.KNOWN, "off", heard="wake"), []
        )


if __name__ == "__main__":
    unittest.main()
