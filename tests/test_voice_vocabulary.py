import unittest

from modules.vocabulary.class_words import ClassWordsError
from modules.vocabulary.voice_vocabulary import LIST_LIMIT, VoiceVocabulary


class FakeStore:
    """Hace del archivo de la lista de la clase."""

    def __init__(self, text="", error=None):
        self.text = text
        self.error = error

    def load(self):
        return self.text

    def save(self, text):
        if self.error is not None:
            raise self.error
        self.text = text


class VoiceVocabularyTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.library = []
        self.model = None  # None = el modelo no cargó; si no, las palabras que conoce
        self.applied = []
        self.voice = VoiceVocabulary(
            self.store,
            lambda: list(self.library),
            self.knows_provider,
            self.applied.append,
        )

    def knows_provider(self):
        if self.model is None:
            return None
        return lambda word: word in self.model

    def test_class_words_come_before_library_words(self):
        self.store.text = "lantern\nharbor"
        self.library = ["anchor", "harbor"]
        self.voice.refresh()
        self.assertEqual(self.voice.usable, ["lantern", "harbor", "anchor"])
        self.assertEqual(self.applied[-1], ["lantern", "harbor", "anchor"])

    def test_without_the_model_nothing_is_removed(self):
        self.store.text = "qqq"
        self.library = ["zzz"]
        summary = self.voice.refresh()
        self.assertEqual(self.voice.usable, ["qqq", "zzz"])
        self.assertEqual(self.voice.unknown, [])
        self.assertFalse(self.voice.model_ready)
        self.assertIn("todavía está cargando", summary)

    def test_words_the_model_does_not_know_are_separated(self):
        self.model = {"harbor"}
        self.store.text = "harbor\nzzz"
        self.library = ["qqq"]
        summary = self.voice.refresh()
        self.assertEqual(self.voice.usable, ["harbor"])
        self.assertEqual(self.voice.unknown, ["zzz", "qqq"])
        self.assertEqual(self.applied[-1], ["harbor"])
        self.assertTrue(self.voice.model_ready)
        self.assertIn("1 palabra se puede pedir por voz.", summary)
        self.assertIn(
            "No se pueden decir (el modelo de voz no las conoce): zzz, qqq", summary
        )
        self.assertNotIn("cargando", summary)

    def test_the_model_finishing_later(self):
        self.store.text = "harbor\nzzz"
        self.voice.refresh()
        self.assertEqual(self.voice.usable, ["harbor", "zzz"])
        self.model = {"harbor"}
        summary = self.voice.refresh()
        self.assertEqual(self.voice.usable, ["harbor"])
        self.assertEqual(self.voice.unknown, ["zzz"])
        self.assertNotIn("cargando", summary)
        self.assertEqual(self.applied[-1], ["harbor"])

    def test_entries_that_do_not_work_are_reported(self):
        self.store.text = "harbor\n123\nharbor!"
        summary = self.voice.refresh()
        self.assertEqual(self.voice.rejected, ["123", "harbor!"])
        self.assertIn(
            "Entradas que no sirven (solo letras, sin números ni acentos): "
            "123, harbor!",
            summary,
        )

    def test_nothing_to_ask_for(self):
        summary = self.voice.refresh()
        self.assertEqual(self.applied[-1], [])
        self.assertIn("No hay palabras para pedir por voz.", summary)

    def test_a_single_word(self):
        self.model = {"harbor"}
        self.store.text = "harbor"
        summary = self.voice.refresh()
        self.assertEqual(summary.splitlines()[0], "1 palabra se puede pedir por voz.")

    def test_only_unknown_words(self):
        self.model = set()
        self.store.text = "zzz"
        summary = self.voice.refresh()
        self.assertEqual(self.applied[-1], [])
        self.assertEqual(
            summary.splitlines()[0], "0 palabras se pueden pedir por voz."
        )
        self.assertNotIn("No hay palabras", summary)
        self.assertIn("zzz", summary)

    def test_long_lists_are_shortened(self):
        self.model = set()
        words = [f"a{chr(97 + i)}x" for i in range(20)]
        self.store.text = "\n".join(words)
        summary = self.voice.refresh()
        self.assertIn(f"y {20 - LIST_LIMIT} más", summary)
        self.assertIn(words[LIST_LIMIT - 1], summary)
        self.assertNotIn(words[LIST_LIMIT], summary)

    def test_save_class_text_saves_and_refreshes(self):
        result = self.voice.save_class_text("harbor\nlantern")
        self.assertEqual(self.store.text, "harbor\nlantern")
        self.assertEqual(self.applied[-1], ["harbor", "lantern"])
        self.assertEqual(result, self.voice.summary())
        self.assertEqual(self.voice.load_class_text(), "harbor\nlantern")

    def test_a_failed_save_is_reported_and_nothing_changes(self):
        self.store.error = ClassWordsError("No se pudo guardar la lista: boom")
        with self.assertRaises(ClassWordsError):
            self.voice.save_class_text("harbor")
        self.assertEqual(self.applied, [])

    def test_library_changes_are_picked_up(self):
        self.voice.refresh()
        self.library.append("anchor")
        self.voice.refresh()
        self.assertEqual(self.applied[-1], ["anchor"])

    def test_refresh_returns_the_summary(self):
        self.store.text = "harbor"
        self.assertEqual(self.voice.refresh(), self.voice.summary())

    def test_phrases_of_several_words_need_every_word_known(self):
        self.store.text = "ice cream"
        self.model = {"ice", "cream"}
        self.voice.refresh()
        self.assertEqual(self.voice.usable, ["ice cream"])
        self.model = {"ice"}
        self.voice.refresh()
        self.assertEqual(self.voice.usable, [])
        self.assertEqual(self.voice.unknown, ["ice cream"])


if __name__ == "__main__":
    unittest.main()