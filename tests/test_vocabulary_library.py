import sqlite3
import tempfile
import unittest
from pathlib import Path

from modules.vocabulary.vocabulary_library import LibraryError, VocabularyLibrary
from modules.vocabulary.vocabulary_manager import VocabEntry


class LibraryTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.folder = self.root / "vocabulary"
        self.library = VocabularyLibrary(self.folder)

    def tearDown(self):
        self.library.close()  # en Windows no se puede borrar un archivo abierto
        self._tmp.cleanup()

    def make_file(self, name, data=b"fake image bytes"):
        path = self.root / name
        path.write_bytes(data)
        return path

    def images(self):
        return sorted(p.name for p in self.library.images_folder.iterdir())

    def test_a_new_library_is_empty(self):
        self.assertEqual(self.library.count(), 0)
        self.assertEqual(self.library.all_entries(), [])
        self.assertEqual(self.library.words(), [])
        self.assertEqual(self.library.find("crowded"), [])
        self.assertIsNone(self.library.get("crowded"))
        self.assertTrue(self.library.images_folder.is_dir())
        self.assertTrue((self.folder / "vocabulary.db").is_file())

    def test_save_and_get(self):
        saved = self.library.save(
            "crowded",
            definition="A place full of people.",
            example="The train is very crowded.",
        )
        self.assertEqual(saved.word, "crowded")
        self.assertEqual(saved.meaning, "")
        self.assertEqual(saved.definition, "A place full of people.")
        self.assertEqual(saved.example, "The train is very crowded.")
        self.assertTrue(saved.added_at)
        self.assertEqual(self.library.get("crowded"), saved)
        self.assertEqual(self.library.count(), 1)

    def test_lookup_ignores_case_and_extra_spaces(self):
        saved = self.library.save("Crowded", meaning="Full of people")
        self.assertEqual(self.library.get("  CROWDED ", " full  of people "), saved)
        self.assertEqual(self.library.find("crowded  "), [saved])

    def test_saving_the_same_word_and_meaning_updates_it(self):
        first = self.library.save("crowded", definition="old")
        second = self.library.save("Crowded", definition="new")
        self.assertEqual(self.library.count(), 1)
        self.assertEqual(second.id, first.id)
        self.assertEqual(second.definition, "new")
        self.assertEqual(self.library.get("crowded").definition, "new")

    def test_different_meanings_are_separate_entries(self):
        self.library.save("bank", "money")
        self.library.save("bank", "river")
        self.assertEqual(self.library.count(), 2)
        self.assertEqual(
            [entry.meaning for entry in self.library.find("bank")], ["money", "river"]
        )
        self.assertEqual(self.library.get("bank", "river").meaning, "river")
        self.assertIsNone(self.library.get("bank"))

    def test_words_are_unique_and_sorted(self):
        for word, meaning in (
            ("zebra", ""), ("apple", ""), ("bank", "money"), ("bank", "river")
        ):
            self.library.save(word, meaning)
        self.assertEqual(self.library.words(), ["apple", "bank", "zebra"])

    def test_an_empty_word_is_rejected(self):
        with self.assertRaises(LibraryError):
            self.library.save("   ")
        self.assertEqual(self.library.count(), 0)

    def test_source_fields_are_stored(self):
        saved = self.library.save(
            "crowded",
            provider="pixabay",
            image_ref=195893,
            author="Josch13",
            license_info="Pixabay Content License",
            source_url="https://pixabay.com/en/blossom-bloom-flower-195893/",
        )
        self.assertEqual(saved.provider, "pixabay")
        self.assertEqual(saved.image_ref, "195893")
        self.assertEqual(saved.author, "Josch13")
        self.assertEqual(saved.license_info, "Pixabay Content License")
        self.assertEqual(
            saved.source_url, "https://pixabay.com/en/blossom-bloom-flower-195893/"
        )

    def test_import_image_copies_the_file(self):
        source = self.make_file("My Photo.PNG", b"abc")
        name = self.library.import_image(source, "Crowded!")
        self.assertTrue(name.startswith("crowded-"))
        self.assertTrue(name.endswith(".png"))
        self.assertEqual((self.library.images_folder / name).read_bytes(), b"abc")
        self.assertTrue(source.exists())

    def test_import_image_rejects_bad_files(self):
        with self.assertRaises(LibraryError):
            self.library.import_image(self.make_file("notes.txt"), "word")
        with self.assertRaises(LibraryError):
            self.library.import_image(self.root / "missing.png", "word")
        self.assertEqual(self.images(), [])

    def test_import_image_data_saves_the_bytes(self):
        name = self.library.import_image_data(b"abc", ".png", "Crowded!")
        self.assertTrue(name.startswith("crowded-"))
        self.assertTrue(name.endswith(".png"))
        self.assertEqual((self.library.images_folder / name).read_bytes(), b"abc")

    def test_import_image_data_accepts_an_uppercase_extension(self):
        name = self.library.import_image_data(b"abc", ".JPG", "word")
        self.assertTrue(name.endswith(".jpg"))

    def test_import_image_data_rejects_bad_extensions_and_empty_data(self):
        with self.assertRaises(LibraryError):
            self.library.import_image_data(b"abc", ".txt", "word")
        with self.assertRaises(LibraryError):
            self.library.import_image_data(b"abc", "", "word")
        with self.assertRaises(LibraryError):
            self.library.import_image_data(b"", ".png", "word")
        self.assertEqual(self.images(), [])

    def test_import_image_data_names_are_unique(self):
        first = self.library.import_image_data(b"one", ".png", "word")
        second = self.library.import_image_data(b"two", ".png", "word")
        self.assertNotEqual(first, second)
        self.assertEqual(self.images(), sorted([first, second]))

    def test_an_imported_image_is_cleaned_up_with_its_entry(self):
        name = self.library.import_image_data(b"abc", ".png", "word")
        entry = self.library.save("word", image_file=name)
        self.assertEqual(self.images(), [name])
        self.library.delete(entry.id)
        self.assertEqual(self.images(), [])

    def test_import_image_data_failure_is_reported(self):
        self.library.images_folder.rmdir()  # la carpeta está vacía
        with self.assertRaises(LibraryError):
            self.library.import_image_data(b"abc", ".png", "word")

    def test_image_path(self):
        name = self.library.import_image(self.make_file("a.png"), "word")
        with_image = self.library.save("word", image_file=name)
        without = self.library.save("other")
        self.assertEqual(
            self.library.image_path(with_image),
            str(self.library.images_folder / name),
        )
        self.assertEqual(self.library.image_path(without), "")
        (self.library.images_folder / name).unlink()
        self.assertEqual(self.library.image_path(with_image), "")

    def test_delete_removes_the_entry_and_its_image(self):
        name = self.library.import_image(self.make_file("a.png"), "word")
        entry = self.library.save("word", image_file=name)
        self.assertTrue(self.library.delete(entry.id))
        self.assertEqual(self.library.count(), 0)
        self.assertEqual(self.images(), [])
        self.assertFalse(self.library.delete(entry.id))

    def test_a_shared_image_stays_until_the_last_entry_is_deleted(self):
        name = self.library.import_image(self.make_file("a.png"), "bank")
        first = self.library.save("bank", "money", image_file=name)
        second = self.library.save("bank", "river", image_file=name)
        self.library.delete(first.id)
        self.assertEqual(self.images(), [name])
        self.library.delete(second.id)
        self.assertEqual(self.images(), [])

    def test_replacing_the_image_removes_the_old_one(self):
        old = self.library.import_image(self.make_file("a.png"), "word")
        new = self.library.import_image(self.make_file("b.png"), "word")
        self.library.save("word", image_file=old)
        self.library.save("word", image_file=new)
        self.assertEqual(self.images(), [new])

    def test_saving_again_with_the_same_image_keeps_it(self):
        name = self.library.import_image(self.make_file("a.png"), "word")
        self.library.save("word", definition="one", image_file=name)
        self.library.save("word", definition="two", image_file=name)
        self.assertEqual(self.images(), [name])

    def test_to_session_entry(self):
        name = self.library.import_image(self.make_file("a.png"), "bank")
        saved = self.library.save(
            "bank",
            "river",
            definition="The side of a river.",
            example="We sat on the bank.",
            image_file=name,
        )
        self.assertEqual(
            self.library.to_session_entry(saved),
            VocabEntry(
                "bank",
                "The side of a river.",
                "We sat on the bank.",
                str(self.library.images_folder / name),
                "river",
            ),
        )

    def test_to_session_entry_keeps_the_type_of_the_word(self):
        saved = self.library.save("nursing", definition="Caring for patients.",
                                  category="profession")
        self.assertEqual(self.library.to_session_entry(saved).category, "profession")

    def test_entries_survive_reopening(self):
        name = self.library.import_image(self.make_file("a.png"), "word")
        self.library.save("word", definition="kept", image_file=name)
        self.library.close()
        reopened = VocabularyLibrary(self.folder)
        try:
            entry = reopened.get("word")
            self.assertEqual(entry.definition, "kept")
            self.assertTrue(reopened.image_path(entry))
        finally:
            reopened.close()

    def test_a_newer_library_is_refused(self):
        folder = self.root / "newer"
        folder.mkdir()
        raw = sqlite3.connect(str(folder / "vocabulary.db"))
        raw.execute("CREATE TABLE marker (x)")
        raw.execute("PRAGMA user_version = 5")
        raw.commit()
        raw.close()
        with self.assertRaises(LibraryError):
            VocabularyLibrary(folder)

    def test_close_can_be_called_twice(self):
        self.library.close()
        self.library.close()

    def test_stored_names_cannot_point_outside_the_images_folder(self):
        outside = self.make_file("outside.png", b"keep me")
        entry = self.library.save("word", image_file="../../outside.png")
        self.assertEqual(self.library.image_path(entry), "")
        self.assertTrue(self.library.delete(entry.id))
        self.assertTrue(outside.exists())


if __name__ == "__main__":
    unittest.main()