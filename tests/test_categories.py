import sqlite3
import tempfile
import unittest
from pathlib import Path

from core import command_processor as cp
from core.word_categories import (
    CATEGORIES,
    context_hint,
    split_entry,
    valid_category,
)
from modules.vocabulary.auto_lookup import AutoCard, build_card, save_card
from modules.vocabulary.class_words import parse_class_entries, parse_class_words
from modules.vocabulary.gemini_provider import build_request
from modules.vocabulary.vocabulary_library import VocabularyLibrary
from modules.vocabulary.voice_vocabulary import VoiceVocabulary


class CategoryBasicsTests(unittest.TestCase):
    def test_valid_category(self):
        self.assertEqual(valid_category("Phrasal  Verb"), "phrasal verb")
        self.assertEqual(valid_category("banana"), "")
        self.assertEqual(valid_category(None), "")

    def test_split_entry(self):
        self.assertEqual(split_entry("pick up"), ("", "pick up"))
        self.assertEqual(split_entry("phrasal verb: pick  up"), ("phrasal verb", "pick up"))
        self.assertEqual(split_entry("Adjective:crowded"), ("adjective", "crowded"))
        self.assertEqual(split_entry("fruit: apple"), (None, "fruit: apple"))

    def test_hints(self):
        for name in CATEGORIES:
            self.assertTrue(context_hint(name))
        self.assertEqual(context_hint(""), "")
        self.assertIn("phrasal verb", context_hint("phrasal verb"))


class ClassListTests(unittest.TestCase):
    def test_entries_with_and_without_category(self):
        text = "harbor\nphrasal verb: pick up\nadjective: crowded\n"
        entries, rejected = parse_class_entries(text)
        self.assertEqual(
            entries,
            [("harbor", ""), ("pick up", "phrasal verb"), ("crowded", "adjective")],
        )
        self.assertEqual(rejected, [])

    def test_unknown_category_is_rejected(self):
        entries, rejected = parse_class_entries("fruit: apple\nbook")
        self.assertEqual(entries, [("book", "")])
        self.assertEqual(rejected, ["fruit: apple"])

    def test_repeated_word_gets_the_category(self):
        entries, _ = parse_class_entries("pick up\nphrasal verb: pick up")
        self.assertEqual(entries, [("pick up", "phrasal verb")])

    def test_parse_class_words_still_returns_words(self):
        words, rejected = parse_class_words("harbor\nphrasal verb: pick up\n123")
        self.assertEqual(words, ["harbor", "pick up"])
        self.assertEqual(rejected, ["123"])


class GrammarTests(unittest.TestCase):
    def tearDown(self):
        cp.set_vocabulary_categories({})
        cp.set_vocabulary_words([])

    def test_category_phrase_exists_only_with_category(self):
        cp.set_vocabulary_categories({"pick up": "phrasal verb"})
        cp.set_vocabulary_words(["pick up", "harbor"])
        command = cp.parse_command("phrasal verb pick up")
        self.assertEqual(command.action, "vocabulary.show")
        self.assertEqual(command.text, "pick up")
        self.assertEqual(command.category, "phrasal verb")
        self.assertIsNone(cp.parse_command("phrasal verb harbor"))
        self.assertIsNone(cp.parse_command("adjective pick up"))

    def test_alternative_spoken_forms(self):
        cp.set_vocabulary_categories({"pick up": "phrasal verb"})
        cp.set_vocabulary_words(["pick up"])
        for phrase in ("phrase verb pick up", "freeze verb pick up"):
            command = cp.parse_command(phrase)
            self.assertEqual(command.text, "pick up", phrase)
            self.assertEqual(command.category, "phrasal verb")
        cp.set_vocabulary_categories({})
        self.assertIsNone(cp.parse_command("freeze verb pick up"))

    def test_normal_frames_carry_the_category(self):
        cp.set_vocabulary_categories({"pick up": "phrasal verb"})
        cp.set_vocabulary_words(["pick up"])
        self.assertEqual(cp.parse_command("define pick up").category, "phrasal verb")
        self.assertEqual(
            cp.parse_command("what does pick up mean").text, "pick up"
        )

    def test_without_categories_nothing_changes(self):
        cp.set_vocabulary_words(["harbor"])
        command = cp.parse_command("define harbor")
        self.assertEqual(command, cp.Command("vocabulary.show", text="harbor"))
        self.assertIn("define harbor", cp.vosk_grammar())

    def test_order_of_setters_does_not_matter(self):
        cp.set_vocabulary_words(["pick up"])
        cp.set_vocabulary_categories({"pick up": "phrasal verb"})
        self.assertIsNotNone(cp.parse_command("phrasal verb pick up"))

    def test_grammar_includes_category_phrase(self):
        cp.set_vocabulary_categories({"crowded": "adjective"})
        cp.set_vocabulary_words(["crowded"])
        self.assertIn("adjective crowded", cp.vosk_grammar())


class LibraryCategoryTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.library = VocabularyLibrary(self.dir.name)
        self.addCleanup(self.library.close)

    def test_save_with_category(self):
        entry = self.library.save("pick up", "", "to lift", category="phrasal verb")
        self.assertEqual(entry.category, "phrasal verb")
        self.assertEqual(self.library.categories(), {"pick up": "phrasal verb"})

    def test_unknown_category_is_dropped(self):
        entry = self.library.save("apple", category="fruit")
        self.assertEqual(entry.category, "")

    def test_update_without_category_keeps_it(self):
        self.library.save("pick up", category="phrasal verb")
        entry = self.library.save("pick up", definition="to lift")
        self.assertEqual(entry.category, "phrasal verb")
        self.assertEqual(entry.definition, "to lift")

    def test_update_with_category_changes_it(self):
        self.library.save("pick up", category="phrasal verb")
        entry = self.library.save("pick up", category="expression")
        self.assertEqual(entry.category, "expression")

    def test_entries_without_category_are_not_listed(self):
        self.library.save("harbor")
        self.assertEqual(self.library.categories(), {})
        self.assertEqual(self.library.all_entries()[0].category, "")

    def test_old_library_gets_the_column(self):
        folder = Path(self.dir.name) / "old"
        (folder / "images").mkdir(parents=True)
        db = sqlite3.connect(str(folder / "vocabulary.db"))
        db.executescript(
            """
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                word TEXT NOT NULL,
                meaning TEXT NOT NULL DEFAULT '',
                word_key TEXT NOT NULL,
                meaning_key TEXT NOT NULL,
                definition TEXT NOT NULL DEFAULT '',
                example TEXT NOT NULL DEFAULT '',
                image_file TEXT NOT NULL DEFAULT '',
                provider TEXT NOT NULL DEFAULT '',
                image_ref TEXT NOT NULL DEFAULT '',
                author TEXT NOT NULL DEFAULT '',
                license_info TEXT NOT NULL DEFAULT '',
                source_url TEXT NOT NULL DEFAULT '',
                added_at TEXT NOT NULL,
                UNIQUE (word_key, meaning_key)
            );
            INSERT INTO entries (word, word_key, meaning_key, added_at)
                VALUES ('harbor', 'harbor', '', '2026-01-01T00:00:00');
            PRAGMA user_version = 1;
            """
        )
        db.commit()
        db.close()
        library = VocabularyLibrary(folder)
        self.addCleanup(library.close)
        self.assertEqual(library.all_entries()[0].category, "")
        entry = library.save("pick up", category="phrasal verb")
        self.assertEqual(entry.category, "phrasal verb")
        self.assertEqual(library.get("harbor").word, "harbor")


class FakeCandidate:
    image_id = "1"


class AutoCardTests(unittest.TestCase):
    def test_category_reaches_define(self):
        calls = []

        class Text:
            definition = "to lift"
            example = "Pick it up."
            image_query = ""

        def define(word, meaning, category=""):
            calls.append((word, meaning, category))
            return Text()

        card = build_card(
            "pick up", "", lambda w, m: [FakeCandidate()], define,
            lambda c: (b"x", ".png"), category="phrasal verb",
        )
        self.assertEqual(calls, [("pick up", "", "phrasal verb")])
        self.assertEqual(card.category, "phrasal verb")

    def test_without_category_define_gets_two_arguments(self):
        calls = []

        class Text:
            definition = "a port"
            example = "x"
            image_query = ""

        def define(word, meaning):
            calls.append((word, meaning))
            return Text()

        card = build_card(
            "harbor", "", lambda w, m: [FakeCandidate()], define,
            lambda c: (b"x", ".png"),
        )
        self.assertEqual(calls, [("harbor", "")])
        self.assertEqual(card.category, "")

    def test_save_card_stores_category(self):
        with tempfile.TemporaryDirectory() as folder:
            library = VocabularyLibrary(folder)
            try:
                card = AutoCard(
                    word="pick up", definition="to lift", example="x",
                    category="phrasal verb",
                )
                saved = save_card(card, library)
                self.assertEqual(saved.category, "phrasal verb")
                # una tarjeta sin tipo no borra el que ya tenía
                again = save_card(AutoCard(word="pick up", definition="lift"), library)
                self.assertEqual(again.category, "phrasal verb")
            finally:
                library.close()


class GeminiRequestTests(unittest.TestCase):
    def test_type_hint_in_prompt(self):
        _, body = build_request("pick up", "", category="phrasal verb")
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertIn("Type: phrasal verb", prompt)

    def test_no_type_no_line(self):
        _, body = build_request("harbor")
        self.assertNotIn("Type:", body["contents"][0]["parts"][0]["text"])


class FakeStore:
    def __init__(self, text):
        self.text = text

    def load(self):
        return self.text


class VoiceVocabularyTests(unittest.TestCase):
    def make(self, text, library_words, library_categories):
        applied, cats = [], []
        voice = VoiceVocabulary(
            FakeStore(text),
            lambda: library_words,
            lambda: None,
            applied.append,
            library_categories=lambda: library_categories,
            apply_categories=cats.append,
        )
        voice.refresh()
        return voice, applied, cats

    def test_class_category_beats_library(self):
        voice, _, _ = self.make(
            "phrasal verb: pick up", ["pick up"], {"pick up": "expression"}
        )
        self.assertEqual(voice.category_of("pick up"), "phrasal verb")

    def test_library_category_is_used(self):
        voice, _, cats = self.make("", ["pick up"], {"Pick Up": "phrasal verb"})
        self.assertEqual(voice.category_of("pick up"), "phrasal verb")
        self.assertEqual(cats[-1], {"pick up": "phrasal verb"})

    def test_only_usable_words_get_categories(self):
        _, _, cats = self.make("", [], {"ghost": "noun"})
        self.assertEqual(cats[-1], {})

    def test_old_constructor_still_works(self):
        applied = []
        voice = VoiceVocabulary(
            FakeStore("harbor"), lambda: [], lambda: None, applied.append
        )
        voice.refresh()
        self.assertEqual(applied[-1], ["harbor"])
        self.assertEqual(voice.category_of("harbor"), "")

    def test_rejected_category_line_is_reported(self):
        voice, _, _ = self.make("fruit: apple", [], {})
        self.assertIn("fruit: apple", voice.summary())


if __name__ == "__main__":
    unittest.main()
