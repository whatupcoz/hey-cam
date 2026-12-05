import unittest

from modules.vocabulary import choice


class FillOptionsTests(unittest.TestCase):
    def test_the_real_word_can_be_among_the_extras(self):
        # el docente dijo "wake"; los dos reconocedores oyeron "week"
        options = choice.plan_choices("week", [], "medium", heard="week")
        self.assertEqual(options[:2], ["week", "weak"])
        self.assertIn("wake", options)

    def test_disagreement_also_gets_close_words(self):
        options = choice.plan_choices("work", [], "medium", heard="wake")
        self.assertEqual(options[:2], ["work", "wake"])
        self.assertGreater(len(options), 2)

    def test_never_more_than_four_and_no_repeats(self):
        options = choice.plan_choices("week", ["weak", "wake"], heard="week")
        self.assertLessEqual(len(options), 4)
        self.assertEqual(len(options), len(set(options)))

    def test_fill_keeps_the_given_options_first(self):
        out = choice.fill_options(["a1", "b2"], "week", [])
        self.assertEqual(out[:2], ["a1", "b2"])

    def test_fill_skips_unrelated_words(self):
        out = choice.fill_options(["harbor"], "harbor", [])
        self.assertNotIn("dog", out)

    def test_no_question_means_no_fill(self):
        self.assertEqual(choice.plan_choices("harbor", [], heard="harbor"), [])


if __name__ == "__main__":
    unittest.main()
