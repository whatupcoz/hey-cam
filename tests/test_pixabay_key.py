import tempfile
import unittest
from pathlib import Path

from core.settings import default_settings_path
from modules.vocabulary.pixabay_key import (
    ENV_NAME,
    KeyStore,
    KeyStoreError,
    clean_key,
    default_key_path,
    mask,
)

KEY = "AbC123_-xyz789"
OTHER_KEY = "Zz9988776655"
ENV_KEY = "EnvKey-123456"


class ValidationTests(unittest.TestCase):
    def test_clean_key_accepts_the_usual_shapes(self):
        for key in ("abcd1234", "A" * 100, KEY, "0123456789-_abcdef"):
            self.assertEqual(clean_key(key), key)

    def test_clean_key_accepts_keys_with_dots(self):
        # Las claves nuevas de Google empiezan con "AQ." y llevan un punto
        for key in ("AQ.Ab12cd34Ef56", "a.b.c.d.e.f.g.h"):
            self.assertEqual(clean_key(key), key)

    def test_clean_key_strips_surrounding_whitespace(self):
        self.assertEqual(clean_key(f"  {KEY}\r\n"), KEY)

    def test_clean_key_rejects_bad_shapes(self):
        for text in (
            "",
            "   ",
            "abcd123",              # 7 caracteres: muy corta
            "A" * 101,              # muy larga
            "has space1234",
            "bad!chars12345",
            "ñandú123456",
            "with\nnewline1234",
            12345,
            None,
        ):
            self.assertEqual(clean_key(text), "", repr(text))

    def test_mask_hides_all_but_the_last_four(self):
        self.assertEqual(mask("abcd1234efgh"), "\u2022" * 8 + "efgh")
        self.assertNotIn("abcd1234", mask("abcd1234efgh"))

    def test_mask_of_nothing_and_of_short_text(self):
        self.assertEqual(mask(""), "")
        self.assertEqual(mask(None), "")
        self.assertEqual(mask("abc"), "\u2022" * 3)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.path = self.root / "data" / "pixabay_key.txt"

    def tearDown(self):
        self._tmp.cleanup()

    def make(self, environ=None):
        # Siempre un entorno falso: las pruebas nunca leen el entorno real
        return KeyStore(self.path, {} if environ is None else environ)

    def test_no_key_anywhere(self):
        store = self.make()
        self.assertEqual(store.get(), "")
        self.assertEqual(store.source(), "")

    def test_save_then_get(self):
        store = self.make()
        store.save(KEY)
        self.assertEqual(store.get(), KEY)
        self.assertEqual(store.source(), "file")
        self.assertEqual(self.path.read_text(encoding="utf-8"), KEY)

    def test_save_strips_whitespace_and_newlines(self):
        store = self.make()
        store.save(f"  {KEY}\r\n")
        self.assertEqual(self.path.read_text(encoding="utf-8"), KEY)
        self.assertEqual(store.get(), KEY)

    def test_save_overwrites_and_leaves_no_temporary_file(self):
        store = self.make()
        store.save(KEY)
        store.save(OTHER_KEY)
        self.assertEqual(store.get(), OTHER_KEY)
        self.assertEqual(
            sorted(p.name for p in self.path.parent.iterdir()), ["pixabay_key.txt"]
        )

    def test_save_creates_missing_folders(self):
        self.path = self.root / "a" / "b" / "c" / "pixabay_key.txt"
        store = self.make()
        store.save(KEY)
        self.assertTrue(self.path.is_file())

    def test_invalid_keys_are_rejected_and_never_written(self):
        store = self.make()
        for text in ("", "short", "has space 12345", "bad!chars12345"):
            with self.assertRaises(KeyStoreError):
                store.save(text)
        self.assertFalse(self.path.exists())

    def test_a_rejected_save_keeps_the_previous_key(self):
        store = self.make()
        store.save(KEY)
        with self.assertRaises(KeyStoreError):
            store.save("nope")
        self.assertEqual(store.get(), KEY)

    def test_error_messages_never_contain_the_key(self):
        store = self.make()
        with self.assertRaises(KeyStoreError) as caught:
            store.save("bad key with spaces!")
        self.assertNotIn("bad key", str(caught.exception))

    def test_environment_has_priority_over_the_file(self):
        store = self.make()
        store.save(KEY)
        self.assertEqual(store.get(), KEY)
        store = self.make({ENV_NAME: ENV_KEY})
        self.assertEqual(store.get(), ENV_KEY)
        self.assertEqual(store.source(), "environment")

    def test_the_environment_alone_is_enough(self):
        store = self.make({ENV_NAME: ENV_KEY})
        self.assertEqual(store.get(), ENV_KEY)
        self.assertFalse(self.path.exists())

    def test_an_invalid_environment_value_falls_back_to_the_file(self):
        store = self.make({ENV_NAME: "bad key"})
        self.assertEqual(store.get(), "")
        store.save(KEY)
        self.assertEqual(store.get(), KEY)
        self.assertEqual(store.source(), "file")

    def test_garbage_in_the_file_is_ignored(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("esto no es una clave!!", encoding="utf-8")
        store = self.make()
        self.assertEqual(store.get(), "")
        self.assertEqual(store.source(), "")

    def test_a_file_that_is_not_text_is_ignored(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_bytes(b"\xff\xfe\xfa")
        self.assertEqual(self.make().get(), "")

    def test_a_trailing_newline_in_the_file_is_fine(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(KEY + "\n", encoding="utf-8")
        self.assertEqual(self.make().get(), KEY)

    def test_clear_removes_the_file_only(self):
        store = self.make({ENV_NAME: ENV_KEY})
        store.save(KEY)
        store.clear()
        self.assertFalse(self.path.exists())
        self.assertEqual(store.get(), ENV_KEY)  # el entorno no se toca
        self.assertEqual(store.source(), "environment")

    def test_clear_without_a_file_is_fine(self):
        self.make().clear()

    def test_a_failed_save_is_reported_without_the_key(self):
        blocker = self.root / "blocker"
        blocker.write_text("soy un archivo, no una carpeta", encoding="utf-8")
        store = KeyStore(blocker / "pixabay_key.txt", {})
        with self.assertRaises(KeyStoreError) as caught:
            store.save(KEY)
        self.assertNotIn(KEY, str(caught.exception))

    def test_another_service_uses_its_own_environment_variable(self):
        store = KeyStore(
            self.path,
            {"GEMINI_API_KEY": ENV_KEY, ENV_NAME: OTHER_KEY},
            env_name="GEMINI_API_KEY",
        )
        self.assertEqual(store.get(), ENV_KEY)
        self.assertEqual(store.source(), "environment")

    def test_another_service_ignores_the_pixabay_variable(self):
        store = KeyStore(self.path, {ENV_NAME: ENV_KEY}, env_name="GEMINI_API_KEY")
        self.assertEqual(store.get(), "")
        self.assertEqual(store.source(), "")

    def test_two_services_keep_separate_files_and_keys(self):
        pixabay = KeyStore(self.path, {})
        gemini = KeyStore(
            self.root / "data" / "gemini_key.txt", {}, env_name="GEMINI_API_KEY"
        )
        pixabay.save(KEY)
        gemini.save(OTHER_KEY)
        self.assertEqual(pixabay.get(), KEY)
        self.assertEqual(gemini.get(), OTHER_KEY)
        gemini.clear()
        self.assertEqual(gemini.get(), "")
        self.assertEqual(pixabay.get(), KEY)

    def test_default_path_is_next_to_the_settings(self):
        path = default_key_path()
        self.assertEqual(path.name, "pixabay_key.txt")
        self.assertEqual(path.parent, default_settings_path().parent)


if __name__ == "__main__":
    unittest.main()