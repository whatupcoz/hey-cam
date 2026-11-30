import tempfile
import unittest
from pathlib import Path

from core.command_processor import MAX_VOCABULARY_WORDS
from modules.vocabulary.class_words import (
    MAX_TEXT_LENGTH,
    ClassWordsError,
    ClassWordStore,
    parse_class_words,
    voice_words,
)


def many_words(count):
    return [f"{chr(97 + i // 26)}{chr(97 + i % 26)}x" for i in range(count)]


class ParseTests(unittest.TestCase):
    def test_one_word_per_line(self):
        words, rejected = parse_class_words("Harbor\n  lantern \nANCHOR\n")
        self.assertEqual(words, ["harbor", "lantern", "anchor"])
        self.assertEqual(rejected, [])

    def test_commas_and_semicolons_also_separate(self):
        words, _rejected = parse_class_words("harbor, lantern; anchor,,\n\nbridge")
        self.assertEqual(words, ["harbor", "lantern", "anchor", "bridge"])

    def test_windows_line_endings(self):
        words, _rejected = parse_class_words("harbor\r\nlantern\r\n")
        self.assertEqual(words, ["harbor", "lantern"])

    def test_duplicates_are_ignored(self):
        words, _rejected = parse_class_words("harbor\nHarbor\n harbor ")
        self.assertEqual(words, ["harbor"])

    def test_phrases_of_several_words(self):
        words, _rejected = parse_class_words("Ice   Cream\nwell-known\ndon't")
        self.assertEqual(words, ["ice cream", "well-known", "don't"])

    def test_entries_that_do_not_work_are_kept_apart(self):
        text = "harbor\n123\nharbor!\nñandú\n1harbor\nlantern\n123"
        words, rejected = parse_class_words(text)
        self.assertEqual(words, ["harbor", "lantern"])
        self.assertEqual(rejected, ["123", "harbor!", "ñandú", "1harbor"])

    def test_empty_text(self):
        for text in ("", "   \n\n ,; "):
            self.assertEqual(parse_class_words(text), ([], []))

    def test_the_list_is_capped(self):
        words, _rejected = parse_class_words("\n".join(many_words(400)))
        self.assertEqual(len(words), MAX_VOCABULARY_WORDS)
        self.assertEqual(words[0], "aax")

    def test_something_that_is_not_text_does_not_crash(self):
        self.assertEqual(parse_class_words(None), (["none"], []))


class VoiceWordsTests(unittest.TestCase):
    def test_class_words_come_first(self):
        usable, unknown = voice_words(["lantern"], ["anchor", "bridge"])
        self.assertEqual(usable, ["lantern", "anchor", "bridge"])
        self.assertEqual(unknown, [])

    def test_words_in_both_lists_appear_once(self):
        usable, _unknown = voice_words(["harbor", "lantern"], ["Lantern", "harbor"])
        self.assertEqual(usable, ["harbor", "lantern"])

    def test_without_a_filter_nothing_is_removed(self):
        usable, unknown = voice_words(["zzz"], ["qqq"], None)
        self.assertEqual(usable, ["zzz", "qqq"])
        self.assertEqual(unknown, [])

    def test_words_the_model_does_not_know_are_separated(self):
        known = {"harbor", "lantern"}
        usable, unknown = voice_words(
            ["harbor", "zzz", "zzz"], ["lantern", "qqq"], lambda word: word in known
        )
        self.assertEqual(usable, ["harbor", "lantern"])
        self.assertEqual(unknown, ["zzz", "qqq"])

    def test_every_word_of_a_phrase_must_be_known(self):
        usable, unknown = voice_words(
            ["ice cream", "ice cube"], [], lambda word: word in {"ice", "cream"}
        )
        self.assertEqual(usable, ["ice cream"])
        self.assertEqual(unknown, ["ice cube"])

    def test_words_that_are_not_valid_are_ignored(self):
        usable, unknown = voice_words(["123", "", "harbor!", "harbor"], ["ñandú"])
        self.assertEqual(usable, ["harbor"])
        self.assertEqual(unknown, [])

    def test_the_result_is_capped(self):
        usable, _unknown = voice_words(many_words(250), many_words(400)[250:])
        self.assertEqual(len(usable), MAX_VOCABULARY_WORDS)
        self.assertEqual(usable[0], "aax")


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / "vocabulary" / "class_words.txt"
        self.store = ClassWordStore(self.path)

    def tearDown(self):
        self._tmp.cleanup()

    def test_a_missing_file_is_an_empty_list(self):
        self.assertEqual(self.store.load(), "")
        self.assertEqual(self.store.words(), [])

    def test_save_keeps_the_text_as_typed(self):
        text = "Harbor\n\nlantern, anchor\n123\n"
        self.store.save(text)
        self.assertEqual(self.store.load(), text)
        self.assertEqual(self.store.words(), ["harbor", "lantern", "anchor"])

    def test_save_creates_missing_folders(self):
        self.assertFalse(self.path.parent.exists())
        self.store.save("harbor")
        self.assertTrue(self.path.is_file())

    def test_save_overwrites_and_leaves_no_temporary_file(self):
        self.store.save("harbor")
        self.store.save("lantern")
        self.assertEqual(self.store.load(), "lantern")
        self.assertEqual(
            sorted(p.name for p in self.path.parent.iterdir()), ["class_words.txt"]
        )

    def test_saving_an_empty_text_clears_the_list(self):
        self.store.save("harbor")
        self.store.save("")
        self.assertEqual(self.store.words(), [])

    def test_a_very_long_text_is_cut(self):
        self.store.save("a" * (MAX_TEXT_LENGTH + 500))
        self.assertEqual(len(self.store.load()), MAX_TEXT_LENGTH)

    def test_an_unreadable_file_is_an_empty_list(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"\xff\xfe\xfa")
        self.assertEqual(self.store.load(), "")
        self.assertEqual(self.store.words(), [])

    def test_a_failed_save_is_reported(self):
        blocker = self.root / "blocker"
        blocker.write_text("soy un archivo, no una carpeta", encoding="utf-8")
        store = ClassWordStore(blocker / "class_words.txt")
        with self.assertRaises(ClassWordsError) as caught:
            store.save("harbor")
        self.assertTrue(str(caught.exception).startswith("No se pudo guardar la lista"))


if __name__ == "__main__":
    unittest.main()