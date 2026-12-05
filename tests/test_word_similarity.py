import unittest

from core import word_similarity as ws


class NormalizeTests(unittest.TestCase):
    def test_lowercase_and_spaces(self):
        self.assertEqual(ws.normalize("  Ice   CREAM "), "ice cream")

    def test_punctuation_and_apostrophes(self):
        self.assertEqual(ws.normalize("Don't!"), "dont")
        self.assertEqual(ws.normalize("pick-up"), "pick up")

    def test_empty(self):
        self.assertEqual(ws.normalize(""), "")
        self.assertEqual(ws.normalize("  "), "")


class EditDistanceTests(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(ws.edit_distance("work", "work"), 0)
        self.assertEqual(ws.edit_distance("work", "word"), 1)
        self.assertEqual(ws.edit_distance("work", "world"), 2)
        self.assertEqual(ws.edit_distance("", "cat"), 3)
        self.assertEqual(ws.edit_distance("cat", ""), 3)


class SoundKeyTests(unittest.TestCase):
    def test_silent_letters_and_digraphs(self):
        self.assertEqual(ws.sound_key("night"), ws.sound_key("knight"))
        self.assertEqual(ws.sound_key("write"), ws.sound_key("right"))
        self.assertEqual(ws.sound_key("phone"), ws.sound_key("fone"))

    def test_vowel_runs_collapse(self):
        self.assertEqual(ws.sound_key("beet"), ws.sound_key("bet"))

    def test_different_vowels_stay_different(self):
        self.assertNotEqual(ws.sound_key("book"), ws.sound_key("back"))

    def test_different_words_differ(self):
        self.assertNotEqual(ws.sound_key("cat"), ws.sound_key("dog"))


class SimilarityTests(unittest.TestCase):
    def test_identical_is_one(self):
        self.assertEqual(ws.similarity("Work", "work"), 1.0)

    def test_same_sound_other_spelling(self):
        self.assertEqual(ws.similarity("night", "knight"), ws.SAME_SOUND)

    def test_the_motivating_case(self):
        self.assertGreaterEqual(
            ws.similarity("work", "world"), ws.threshold("medium", known=True)
        )

    def test_unrelated_words_are_low(self):
        self.assertLess(ws.similarity("cat", "dog"), 0.3)
        self.assertLess(ws.similarity("apple", "table"), 0.5)
        self.assertLess(ws.similarity("happy", "sad"), 0.3)

    def test_symmetric(self):
        for a, b in (("work", "world"), ("ship", "sheep"), ("cat", "car")):
            self.assertEqual(ws.similarity(a, b), ws.similarity(b, a))

    def test_never_reaches_one_unless_same(self):
        self.assertLess(ws.similarity("night", "knight"), 1.0)


class LookAlikeTests(unittest.TestCase):
    def test_known_words_ask_with_less_resemblance(self):
        # world no es comun aqui: solo se ofrece si la app la sabe
        self.assertEqual(
            ws.look_alikes("work", ["world"], "medium", preferred=["world"]),
            ["world"],
        )
        self.assertEqual(ws.look_alikes("work", ["world"], "medium"), [])

    def test_common_words_need_a_closer_match(self):
        self.assertEqual(ws.look_alikes("boat", ["boot"], "medium"), ["boot"])
        self.assertEqual(ws.look_alikes("work", ["worry"], "medium"), [])

    def test_unrelated_words_are_left_out(self):
        found = ws.look_alikes(
            "work", ["dog", "table", "walk", "cake"], "high",
            preferred=["dog", "table", "walk", "cake"],
        )
        self.assertNotIn("dog", found)
        self.assertNotIn("table", found)

    def test_ordered_from_most_similar(self):
        known = ["world", "walk", "word"]
        found = ws.look_alikes("work", known, "high", preferred=known)
        self.assertEqual(found[0], "word")
        self.assertIn("world", found)

    def test_never_returns_the_same_word_or_repeats(self):
        known = ["work", "Work", "word", "word"]
        self.assertEqual(
            ws.look_alikes("work", known, "medium", preferred=known), ["word"]
        )

    def test_limit(self):
        known = ["word", "worm", "wore", "wok"]
        self.assertEqual(
            len(ws.look_alikes("work", known, "high", preferred=known, limit=1)), 1
        )
        self.assertEqual(
            ws.look_alikes("work", known, "high", preferred=known, limit=0), []
        )

    def test_empty_word(self):
        self.assertEqual(ws.look_alikes("", ["dog"]), [])

    def test_low_sensitivity_never_asks_about_common_words(self):
        self.assertEqual(ws.look_alikes("boat", ["boot"], "low"), [])
        self.assertEqual(
            ws.look_alikes("boat", ["boot"], "low", preferred=["boot"]), ["boot"]
        )

    def test_high_sensitivity_asks_more(self):
        self.assertEqual(ws.look_alikes("work", ["word"], "medium"), [])
        self.assertEqual(ws.look_alikes("work", ["word"], "high"), ["word"])

    def test_unknown_sensitivity_uses_default(self):
        self.assertEqual(ws.threshold("whatever"), ws.threshold("medium"))
        self.assertEqual(
            ws.threshold("whatever", known=False),
            ws.threshold("medium", known=False),
        )

    def test_preferred_words_win_ties(self):
        self.assertEqual(ws.similarity("work", "word"), ws.similarity("work", "wore"))
        found = ws.look_alikes(
            "work", ["word", "wore"], "high", preferred=["wore"]
        )
        self.assertEqual(found[0], "wore")

    def test_multiword_phrases(self):
        found = ws.look_alikes(
            "ice cream", ["ice crime", "dog"], "medium", preferred=["ice crime"]
        )
        self.assertEqual(found, ["ice crime"])


class ConfirmationTests(unittest.TestCase):
    def test_needs_confirmation_only_with_neighbors(self):
        self.assertTrue(ws.needs_confirmation("work", ["world"], preferred=["world"]))
        self.assertFalse(ws.needs_confirmation("table", ["chair", "dog"]))

    def test_choices_start_with_the_recognized_word(self):
        known = ["world", "walk", "dog"]
        options = ws.choices("Work", known, preferred=known)
        self.assertEqual(options[0], "work")
        self.assertIn("world", options)
        self.assertNotIn("dog", options)

    def test_choices_capped_at_four(self):
        known = ["word", "worm", "wore", "wok", "wort"]
        self.assertLessEqual(
            len(ws.choices("work", known, "high", preferred=known)), ws.MAX_CHOICES
        )

    def test_single_choice_means_no_confirmation(self):
        self.assertEqual(ws.choices("table", ["dog"]), ["table"])
        self.assertEqual(ws.choices("", ["dog"]), [])


if __name__ == "__main__":
    unittest.main()
