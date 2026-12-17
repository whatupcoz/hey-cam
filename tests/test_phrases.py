import unittest
from types import SimpleNamespace

from core import command_processor as cp
from core.word_categories import spoken_prefixes
from modules.vocabulary.open_words import (
    extract_heard_word,
    parse_phrase,
    phrase_options,
)
from modules.vocabulary.phrase_choice import phrase_choices


def cmd(text="", heard="", heard_category="", category="", options=()):
    return SimpleNamespace(
        text=text, heard=heard, heard_category=heard_category,
        category=category, options=options,
    )


class ParsePhraseTests(unittest.TestCase):
    def test_prefixes_cover_the_aliases(self):
        prefixes = spoken_prefixes()
        self.assertEqual(prefixes["phrase verb"], "phrasal verb")
        self.assertEqual(prefixes["freeze verb"], "phrasal verb")
        self.assertEqual(prefixes["adjective"], "adjective")

    def test_category_and_phrase(self):
        self.assertEqual(
            parse_phrase("phrasal verb come over"), ("come over", "phrasal verb")
        )
        self.assertEqual(
            parse_phrase("freeze verb look after"), ("look after", "phrasal verb")
        )
        self.assertEqual(
            parse_phrase("compound noun ice cream"), ("ice cream", "compound noun")
        )
        self.assertEqual(parse_phrase("adjective crowded"), ("crowded", "adjective"))

    def test_prepositions_are_fine_inside_a_phrase(self):
        self.assertEqual(
            parse_phrase("phrasal verb get on with"), ("get on with", "phrasal verb")
        )
        self.assertEqual(parse_phrase("phrasal verb turn on"), ("turn on", "phrasal verb"))

    def test_limits(self):
        self.assertIsNone(parse_phrase("phrasal verb"))
        self.assertIsNone(parse_phrase("phrasal verb one two three four five"))
        self.assertIsNone(parse_phrase("phrasal verb the"))
        self.assertIsNone(parse_phrase("phrasal verb 123"))

    def test_plain_frame_has_no_category(self):
        self.assertEqual(parse_phrase("what's the meaning of harbor"), ("harbor", ""))
        self.assertEqual(parse_phrase("what's the meaning of pick up"), ("pick up", ""))
        self.assertEqual(parse_phrase("define harbor"), ("harbor", ""))
        self.assertIsNone(parse_phrase("what's the meaning of one two three four"))

    def test_loose_accepts_the_other_frames(self):
        self.assertEqual(parse_phrase("define harbor", loose=True), ("harbor", ""))
        self.assertEqual(
            parse_phrase("what does harbor mean", loose=True), ("harbor", "")
        )

    def test_old_functions_still_work(self):
        self.assertEqual(extract_heard_word("define harbor"), "harbor")

    def test_misheard_type_names_from_the_voice_check(self):
        # lo que el reconocedor libre oyo de verdad (voice_check, 2026-12-17)
        cases = {
            "compound known bus stop": ("bus stop", "compound noun"),
            "compound now and bus stop": ("bus stop", "compound noun"),
            "compound down bus stop": ("bus stop", "compound noun"),
            "the compound noun bus stop": ("bus stop", "compound noun"),
            "you compare noun ice cream": ("ice cream", "compound noun"),
            "compound known toothbrush": ("toothbrush", "compound noun"),
            "compound known mother in law": ("mother in law", "compound noun"),
            "freeze up verb come over": ("come over", "phrasal verb"),
            "free so verb look after": ("look after", "phrasal verb"),
            "freezer verb pick up": ("pick up", "phrasal verb"),
        }
        for text, expected in cases.items():
            self.assertEqual(parse_phrase(text), expected, text)

    def test_only_the_type_is_not_a_request(self):
        for text in ("compound known", "compound now and", "freeze up verb"):
            self.assertIsNone(parse_phrase(text), text)

    def test_the_new_spoken_forms_are_not_in_the_closed_list(self):
        from core.word_categories import spoken_forms
        self.assertNotIn("compound known", spoken_forms("compound noun"))
        self.assertIn("compound known", spoken_prefixes())

    def test_unrelated_text(self):
        self.assertIsNone(parse_phrase("start the timer"))
        self.assertIsNone(parse_phrase(""))


class PhraseOptionsTests(unittest.TestCase):
    def test_distinct_phrases_in_order(self):
        texts = [
            "phrasal verb come over",
            "phrase verb come over",   # la misma frase: no se repite
            "phrasal verb come a lot",
            "adjective come over",
            "something else",
        ]
        self.assertEqual(
            phrase_options(texts),
            [
                ("come over", "phrasal verb"),
                ("come a lot", "phrasal verb"),
            ],
        )

    def test_at_most_four(self):
        texts = ["phrasal verb " + w for w in ("aa", "bb", "cc", "dd", "ee", "ff")]
        self.assertEqual(len(phrase_options(texts)), 4)

    def test_nothing_useful(self):
        self.assertEqual(phrase_options(["hello there", ""]), [])


class PhraseChoicesTests(unittest.TestCase):
    def setUp(self):
        self.cats = {"pick up": "phrasal verb"}
        self.of = lambda word: self.cats.get(word, "")
        self.single = lambda word, heard: []

    def test_several_open_readings_ask(self):
        options = (("come over", "phrasal verb"), ("come on", "phrasal verb"))
        pairs = phrase_choices(
            cmd("come over", category="phrasal verb", options=options),
            self.of, self.single,
        )
        self.assertEqual(pairs, list(options))

    def test_single_open_reading_with_several_words_is_shown_directly(self):
        pairs = phrase_choices(
            cmd("come over", options=(("come over", "phrasal verb"),)),
            self.of, self.single,
        )
        self.assertEqual(pairs, [])

    def test_single_open_word_uses_homophone_rule(self):
        pairs = phrase_choices(
            cmd("week", options=(("week", "noun"),)),
            self.of,
            lambda word, heard: ["week", "weak"],
        )
        self.assertEqual(pairs, [("week", "noun"), ("weak", "")])

    def test_listed_phrase_heard_the_same_does_not_ask(self):
        self.assertEqual(
            phrase_choices(cmd("pick up", heard="pick up"), self.of, self.single), []
        )

    def test_listed_phrase_heard_differently_asks(self):
        pairs = phrase_choices(
            cmd("pick up", heard="come over", heard_category="phrasal verb"),
            self.of, self.single,
        )
        self.assertEqual(
            pairs, [("pick up", "phrasal verb"), ("come over", "phrasal verb")]
        )

    def test_single_word_goes_through_single_options(self):
        pairs = phrase_choices(
            cmd("wake", heard="work"), self.of, lambda w, h: ["wake", "work"]
        )
        self.assertEqual(pairs, [("wake", ""), ("work", "")])


class CommandFieldsTests(unittest.TestCase):
    def test_new_fields_default_empty(self):
        command = cp.Command("vocabulary.show", text="harbor")
        self.assertEqual(command.options, ())
        self.assertEqual(command.heard_category, "")


if __name__ == "__main__":
    unittest.main()
