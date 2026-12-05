import unittest

from modules.vocabulary import choice


class HomophoneTests(unittest.TestCase):
    def test_finds_words_that_sound_the_same(self):
        self.assertEqual(choice.homophones("week", []), ["weak"])
        self.assertEqual(choice.homophones("weak", []), ["week"])

    def test_known_words_come_first(self):
        found = choice.homophones("meat", ["meet"])
        self.assertEqual(found, ["meet"])

    def test_never_returns_the_same_word(self):
        self.assertNotIn("week", choice.homophones("Week", ["week"]))

    def test_without_common_words_only_known_ones(self):
        self.assertEqual(choice.homophones("week", [], include_common=False), [])
        self.assertEqual(
            choice.homophones("week", ["weak"], include_common=False), ["weak"]
        )

    def test_unrelated_word_has_none(self):
        self.assertEqual(choice.homophones("harbor", ["lantern"]), [])


class AgreementWithHomophoneTests(unittest.TestCase):
    def test_both_recognizers_agree_but_a_homophone_exists(self):
        options = choice.plan_choices("week", [], "medium", heard="week")
        self.assertEqual(options[:2], ["week", "weak"])

    def test_works_at_the_default_level_for_the_reported_case(self):
        options = choice.plan_choices("week", ["work"], heard="week")
        self.assertEqual(options[:2], ["week", "weak"])

    def test_low_only_uses_known_homophones(self):
        self.assertEqual(choice.plan_choices("week", [], "low", heard="week"), [])
        self.assertEqual(
            choice.plan_choices("week", ["weak"], "low", heard="week")[:2],
            ["week", "weak"],
        )

    def test_off_never_asks(self):
        self.assertEqual(choice.plan_choices("week", [], "off", heard="week"), [])

    def test_no_homophone_and_agreement_means_no_question(self):
        self.assertEqual(choice.plan_choices("harbor", [], "medium", heard="harbor"), [])

    def test_capped_at_four(self):
        options = choice.plan_choices("week", ["weak", "wek", "weck"], heard="week")
        self.assertLessEqual(len(options), 4)


if __name__ == "__main__":
    unittest.main()
