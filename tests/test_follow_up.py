import unittest

from core import command_processor as cp


class FollowUpGrammarTests(unittest.TestCase):
    def tearDown(self):
        cp.set_choice_count(0)

    def test_closed_when_there_are_no_options(self):
        self.assertFalse(cp.choice_open())
        self.assertEqual(cp.choice_grammar(), ["[unk]"])

    def test_open_with_options(self):
        cp.set_choice_count(3)
        self.assertTrue(cp.choice_open())

    def test_grammar_is_tiny_and_only_has_the_options(self):
        cp.set_choice_count(4)
        grammar = cp.choice_grammar()
        self.assertEqual(
            sorted(grammar),
            sorted([
                "option one", "option two", "option three", "option four",
                "cancel options", "[unk]",
            ]),
        )

    def test_grammar_follows_the_option_count(self):
        cp.set_choice_count(2)
        grammar = cp.choice_grammar()
        self.assertIn("option two", grammar)
        self.assertNotIn("option three", grammar)

    def test_every_grammar_phrase_is_a_command(self):
        cp.set_choice_count(4)
        for phrase in cp.choice_grammar():
            if phrase != "[unk]":
                self.assertIsNotNone(cp.parse_command(phrase), phrase)

    def test_closing_the_options_closes_the_grammar(self):
        cp.set_choice_count(3)
        cp.set_choice_count(0)
        self.assertFalse(cp.choice_open())
        self.assertEqual(cp.choice_grammar(), ["[unk]"])


if __name__ == "__main__":
    unittest.main()
