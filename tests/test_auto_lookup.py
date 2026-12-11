import tempfile
import threading
import unittest
from pathlib import Path

from modules.vocabulary.auto_lookup import (
    AutoCard,
    AutoLookupError,
    build_card,
    clear_pending,
    next_image,
    save_card,
    timing_text,
    to_session_entry,
    write_pending,
)
from modules.vocabulary.gemini_provider import Definition, DefinitionError
from modules.vocabulary.image_download import DownloadError
from modules.vocabulary.image_search import LICENSE_TEXT
from modules.vocabulary.pixabay_provider import ImageCandidate, ImageSearchError
from modules.vocabulary.vocabulary_library import VocabularyLibrary
from modules.vocabulary.vocabulary_manager import VocabEntry

DEFINITION = Definition("A place full of people.", "The train is very crowded.")


def candidate(number):
    return ImageCandidate(
        provider="pixabay",
        image_id=str(1000 + number),
        preview_url=f"https://cdn.pixabay.com/photo/{number}_150.jpg",
        image_url=f"https://pixabay.com/get/{number}_1280.jpg",
        page_url=f"https://pixabay.com/photos/id-{1000 + number}/",
        author=f"author{number}",
        tags="tag",
        width=4000,
        height=2250,
    )


class FakeSearch:
    """Hace de Pixabay: devuelve lo que se le diga y anota las búsquedas."""

    def __init__(self, candidates=None, error=None):
        self.candidates = candidates if candidates is not None else []
        self.error = error
        self.calls = []

    def __call__(self, word, meaning):
        self.calls.append((word, meaning))
        if self.error is not None:
            raise self.error
        return list(self.candidates)


class FakeDefine:
    """Hace de Gemini: devuelve una definición o falla."""

    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def __call__(self, word, meaning):
        self.calls.append((word, meaning))
        if self.error is not None:
            raise self.error
        return DEFINITION


class FakeFetch:
    """Hace de internet: devuelve datos falsos y anota cada descarga."""

    def __init__(self, failing=()):
        self.failing = set(failing)
        self.calls = []

    def __call__(self, item):
        self.calls.append(item.image_id)
        if item.image_id in self.failing:
            raise DownloadError("fallo")
        return b"data-" + item.image_id.encode("utf-8"), ".jpg"


def make_card(count=3, failing=(), word="crowded", meaning=""):
    fetch = FakeFetch(failing)
    card = build_card(
        word,
        meaning,
        FakeSearch([candidate(n) for n in range(1, count + 1)]),
        FakeDefine(),
        fetch,
    )
    return card, fetch


class BuildCardTests(unittest.TestCase):
    def test_a_complete_card(self):
        candidates = [candidate(1), candidate(2), candidate(3)]
        fetch = FakeFetch()
        card = build_card(
            "crowded", "train", FakeSearch(candidates), FakeDefine(), fetch
        )
        self.assertEqual(card.word, "crowded")
        self.assertEqual(card.meaning, "train")
        self.assertEqual(card.definition, "A place full of people.")
        self.assertEqual(card.example, "The train is very crowded.")
        self.assertEqual(card.candidates, tuple(candidates))
        self.assertEqual(card.index, 0)
        self.assertEqual(card.image_data, b"data-1001")
        self.assertEqual(card.image_ext, ".jpg")
        self.assertEqual(card.notes, ())
        self.assertTrue(card.has_image)
        self.assertEqual(fetch.calls, ["1001"])

    def test_search_and_define_receive_the_word_and_meaning(self):
        search = FakeSearch([candidate(1)])
        define = FakeDefine()
        build_card("bank", "river", search, define, FakeFetch())
        self.assertEqual(search.calls, [("bank", "river")])
        self.assertEqual(define.calls, [("bank", "river")])

    def test_the_next_image_is_tried_when_the_first_fails(self):
        card, fetch = make_card(count=3, failing={"1001"})
        self.assertEqual(card.index, 1)
        self.assertEqual(card.image_data, b"data-1002")
        self.assertEqual(card.notes, ())
        self.assertEqual(fetch.calls, ["1001", "1002"])

    def test_only_three_images_are_tried(self):
        card, fetch = make_card(count=4, failing={"1001", "1002", "1003"})
        self.assertEqual(fetch.calls, ["1001", "1002", "1003"])
        self.assertEqual(card.index, -1)
        self.assertFalse(card.has_image)
        self.assertEqual(card.image_data, b"")
        self.assertIn("No se pudo descargar la imagen.", card.notes)
        self.assertEqual(card.definition, "A place full of people.")

    def test_a_search_error_still_gives_a_card_with_the_definition(self):
        fetch = FakeFetch()
        card = build_card(
            "crowded", "", FakeSearch(error=ImageSearchError("sin clave")),
            FakeDefine(), fetch,
        )
        self.assertEqual(card.candidates, ())
        self.assertEqual(card.index, -1)
        self.assertEqual(card.notes, ("sin clave",))
        self.assertEqual(card.definition, "A place full of people.")
        self.assertEqual(fetch.calls, [])

    def test_no_results_still_gives_a_card_with_the_definition(self):
        card = build_card(
            "zzzz", "", FakeSearch([]), FakeDefine(), FakeFetch()
        )
        self.assertEqual(card.notes, ("No se encontraron imágenes.",))
        self.assertFalse(card.has_image)
        self.assertEqual(card.definition, "A place full of people.")

    def test_a_definition_error_still_gives_a_card_with_the_image(self):
        card = build_card(
            "crowded", "", FakeSearch([candidate(1)]),
            FakeDefine(error=DefinitionError("límite de uso")), FakeFetch(),
        )
        self.assertEqual(card.definition, "")
        self.assertEqual(card.example, "")
        self.assertTrue(card.has_image)
        self.assertEqual(card.notes, ("límite de uso",))

    def test_unexpected_error_details_are_not_shown(self):
        card = build_card(
            "crowded", "",
            FakeSearch(error=RuntimeError("detalle secreto")),
            FakeDefine(error=ValueError("otro secreto")),
            FakeFetch(),
        ) if False else None
        # Con las dos partes caídas no hay tarjeta; se prueba cada una por separado
        card = build_card(
            "crowded", "",
            FakeSearch(error=RuntimeError("detalle secreto")),
            FakeDefine(), FakeFetch(),
        )
        self.assertEqual(card.notes, ("Ocurrió un error inesperado.",))
        card = build_card(
            "crowded", "", FakeSearch([candidate(1)]),
            FakeDefine(error=ValueError("otro secreto")), FakeFetch(),
        )
        self.assertEqual(card.notes, ("Ocurrió un error inesperado.",))
        self.assertNotIn("secreto", " ".join(card.notes))

    def test_nothing_working_is_an_error(self):
        with self.assertRaises(AutoLookupError) as caught:
            build_card(
                "crowded", "",
                FakeSearch(error=ImageSearchError("sin clave")),
                FakeDefine(error=DefinitionError("límite de uso")),
                FakeFetch(),
            )
        self.assertIn("sin clave", str(caught.exception))
        self.assertIn("límite de uso", str(caught.exception))

    def test_no_image_and_no_definition_is_an_error(self):
        with self.assertRaises(AutoLookupError) as caught:
            build_card(
                "crowded", "", FakeSearch([]),
                FakeDefine(error=DefinitionError("límite de uso")), FakeFetch(),
            )
        self.assertIn("No se encontraron imágenes.", str(caught.exception))


class NextImageTests(unittest.TestCase):
    def test_next_image_moves_forward_and_wraps(self):
        card, fetch = make_card(count=4)
        indexes = []
        for _ in range(4):
            card = next_image(card, fetch)
            indexes.append(card.index)
        self.assertEqual(indexes, [1, 2, 3, 0])
        self.assertEqual(card.image_data, b"data-1001")

    def test_failing_images_are_skipped(self):
        card, fetch = make_card(count=4, failing={"1002"})
        card = next_image(card, fetch)
        self.assertEqual(card.index, 2)
        self.assertEqual(card.image_data, b"data-1003")

    def test_a_single_image_has_no_alternatives(self):
        card, fetch = make_card(count=1)
        with self.assertRaises(AutoLookupError) as caught:
            next_image(card, fetch)
        self.assertIn("No hay otras", str(caught.exception))

    def test_an_alternative_that_fails_is_an_error(self):
        card, fetch = make_card(count=2, failing={"1002"})
        with self.assertRaises(AutoLookupError) as caught:
            next_image(card, fetch)
        self.assertIn("No se pudo descargar otra imagen.", str(caught.exception))

    def test_a_card_without_image_starts_from_the_first(self):
        card = AutoCard(
            word="x", candidates=(candidate(1), candidate(2), candidate(3)), index=-1
        )
        card = next_image(card, FakeFetch())
        self.assertEqual(card.index, 0)
        self.assertEqual(card.image_data, b"data-1001")

    def test_only_three_alternatives_are_tried(self):
        card, fetch = make_card(count=5, failing={"1002", "1003", "1004"})
        with self.assertRaises(AutoLookupError):
            next_image(card, fetch)
        self.assertEqual(fetch.calls[1:], ["1002", "1003", "1004"])

    def test_other_fields_are_kept_and_the_original_is_unchanged(self):
        card, fetch = make_card(count=3, meaning="train")
        other = next_image(card, fetch)
        self.assertIsNot(other, card)
        self.assertEqual(card.index, 0)
        self.assertEqual(other.index, 1)
        self.assertEqual(other.word, card.word)
        self.assertEqual(other.meaning, "train")
        self.assertEqual(other.definition, card.definition)
        self.assertEqual(other.example, card.example)
        self.assertEqual(other.notes, card.notes)
        self.assertEqual(other.candidates, card.candidates)


class PendingTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_write_pending_saves_the_image(self):
        card, _fetch = make_card()
        folder = self.root / "pending"
        path = Path(write_pending(card, folder))
        self.assertEqual(path.parent, folder)
        self.assertTrue(path.name.startswith("pending-crowded-1001"))
        self.assertTrue(path.name.endswith(".jpg"))
        self.assertEqual(path.read_bytes(), b"data-1001")

    def test_each_image_has_its_own_file_name(self):
        card, fetch = make_card()
        first = write_pending(card, self.root)
        second = write_pending(next_image(card, fetch), self.root)
        self.assertNotEqual(first, second)
        self.assertTrue(Path(first).is_file())
        self.assertTrue(Path(second).is_file())

    def test_no_image_gives_an_empty_path(self):
        folder = self.root / "pending"
        self.assertEqual(write_pending(AutoCard(word="x"), folder), "")
        self.assertFalse(folder.exists())

    def test_a_folder_that_cannot_be_created_is_an_error(self):
        card, _fetch = make_card()
        blocker = self.root / "blocker"
        blocker.write_text("soy un archivo, no una carpeta", encoding="utf-8")
        with self.assertRaises(AutoLookupError):
            write_pending(card, blocker / "pending")

    def test_clear_pending_removes_only_pending_files(self):
        for name in ("pending-a.jpg", "pending-b.png", "keep.txt"):
            (self.root / name).write_bytes(b"x")
        clear_pending(self.root)
        self.assertEqual([p.name for p in self.root.iterdir()], ["keep.txt"])

    def test_clear_pending_on_a_missing_folder_is_fine(self):
        clear_pending(self.root / "missing")


class SaveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.library = VocabularyLibrary(self.root / "vocabulary")

    def tearDown(self):
        self.library.close()  # en Windows no se puede borrar un archivo abierto
        self._tmp.cleanup()

    def images(self):
        return sorted(p.name for p in self.library.images_folder.iterdir())

    def test_to_session_entry(self):
        card, _fetch = make_card(meaning="train")
        self.assertEqual(
            to_session_entry(card, "C:/x.png"),
            VocabEntry(
                "crowded",
                "A place full of people.",
                "The train is very crowded.",
                "C:/x.png",
                "train",
            ),
        )

    def test_save_card_with_image(self):
        card, _fetch = make_card(meaning="train")
        entry = save_card(card, self.library)
        self.assertEqual(entry.word, "crowded")
        self.assertEqual(entry.meaning, "train")
        self.assertEqual(entry.definition, "A place full of people.")
        self.assertEqual(entry.example, "The train is very crowded.")
        self.assertEqual(entry.provider, "pixabay")
        self.assertEqual(entry.image_ref, "1001")
        self.assertEqual(entry.author, "author1")
        self.assertEqual(entry.license_info, LICENSE_TEXT)
        self.assertEqual(entry.source_url, "https://pixabay.com/photos/id-1001/")
        path = Path(self.library.image_path(entry))
        self.assertEqual(path.read_bytes(), b"data-1001")
        self.assertEqual(self.library.get("crowded", "train"), entry)

    def test_save_card_without_image(self):
        card = AutoCard(word="plain", definition="Easy.", example="It is plain.")
        entry = save_card(card, self.library)
        self.assertEqual(entry.image_file, "")
        self.assertEqual(entry.provider, "")
        self.assertEqual(self.library.image_path(entry), "")
        self.assertEqual(entry.definition, "Easy.")

    def test_saving_the_same_card_twice_updates_it(self):
        card, _fetch = make_card()
        save_card(card, self.library)
        save_card(card, self.library)
        self.assertEqual(self.library.count(), 1)
        self.assertEqual(len(self.images()), 1)

class SecondSearchTests(unittest.TestCase):
    """Palabras con varios sentidos: la foto debe ser del sentido de la
    definición (Gemini dice con qué texto buscarla)."""

    class DefineWithQuery:
        def __init__(self, query, error=None):
            self.query = query
            self.error = error

        def __call__(self, word, meaning):
            if self.error is not None:
                raise self.error
            return Definition("A stick for a ball.", "He has a bat.", self.query)

    class SearchByText:
        """Devuelve candidatos distintos según el texto buscado."""

        def __init__(self, results, failing=()):
            self.results = results
            self.failing = set(failing)
            self.calls = []

        def __call__(self, word, meaning):
            self.calls.append((word, meaning))
            if word in self.failing:
                raise ImageSearchError("fallo")
            return list(self.results.get(word, []))

    def build(self, query, results, meaning="", failing=(), define_error=None):
        search = self.SearchByText(results, failing)
        define = self.DefineWithQuery(query, define_error)
        card = build_card("bat", meaning, search, define, FakeFetch())
        return card, search

    def test_a_different_query_makes_a_second_search_and_uses_its_images(self):
        card, search = self.build(
            "baseball bat", {"bat": [candidate(1)], "baseball bat": [candidate(7)]}
        )
        self.assertEqual(search.calls, [("bat", ""), ("baseball bat", "")])
        self.assertEqual(card.candidates, (candidate(7),))
        self.assertEqual(card.image_data, b"data-1007")

    def test_the_same_query_as_the_word_does_not_search_again(self):
        card, search = self.build("Bat", {"bat": [candidate(1)]})
        self.assertEqual(search.calls, [("bat", "")])
        self.assertEqual(card.candidates, (candidate(1),))

    def test_no_query_does_not_search_again(self):
        _card, search = self.build("", {"bat": [candidate(1)]})
        self.assertEqual(len(search.calls), 1)

    def test_a_given_meaning_already_decides_the_sense(self):
        _card, search = self.build(
            "baseball bat", {"bat": [candidate(1)]}, meaning="animal"
        )
        self.assertEqual(search.calls, [("bat", "animal")])

    def test_if_the_second_search_fails_the_first_images_stay(self):
        card, _search = self.build(
            "baseball bat", {"bat": [candidate(1)]}, failing={"baseball bat"}
        )
        self.assertEqual(card.candidates, (candidate(1),))
        self.assertEqual(card.notes, ())

    def test_if_the_second_search_is_empty_the_first_images_stay(self):
        card, _search = self.build("baseball bat", {"bat": [candidate(1)]})
        self.assertEqual(card.candidates, (candidate(1),))

    def test_no_second_search_when_the_definition_failed(self):
        card, search = self.build(
            "baseball bat", {"bat": [candidate(1)]},
            define_error=DefinitionError("sin clave"),
        )
        self.assertEqual(len(search.calls), 1)
        self.assertTrue(card.has_image)

    def test_no_second_search_when_the_first_one_failed(self):
        card, search = self.build(
            "baseball bat", {"baseball bat": [candidate(7)]}, failing={"bat"}
        )
        self.assertEqual(search.calls, [("bat", "")])
        self.assertFalse(card.has_image)


class PrefetchTests(unittest.TestCase):
    """La foto se descarga mientras Gemini todavía define."""

    class DefineAfterFetch:
        """Gemini lento: no contesta hasta que la primera foto ya se pidió."""

        def __init__(self, fetched, query=""):
            self.fetched = fetched
            self.query = query
            self.waited_for_fetch = None

        def __call__(self, word, meaning):
            self.waited_for_fetch = self.fetched.wait(timeout=5)
            return Definition("A stick for a ball.", "He has a bat.", self.query)

    class SignalFetch(FakeFetch):
        def __init__(self, fetched):
            super().__init__()
            self.fetched = fetched

        def __call__(self, item):
            try:
                return super().__call__(item)
            finally:
                self.fetched.set()

    def test_the_photo_is_requested_while_the_definition_is_pending(self):
        fetched = threading.Event()
        define = self.DefineAfterFetch(fetched)
        fetch = self.SignalFetch(fetched)
        card = build_card("bat", "", FakeSearch([candidate(1)]), define, fetch)
        self.assertTrue(define.waited_for_fetch)
        self.assertEqual(fetch.calls, ["1001"])  # y no se pide otra vez
        self.assertEqual(card.image_data, b"data-1001")

    def test_a_failed_photo_is_not_tried_twice(self):
        fetch = FakeFetch(failing={"1001"})
        card = build_card(
            "bat", "", FakeSearch([candidate(1), candidate(2)]), FakeDefine(), fetch
        )
        self.assertEqual(fetch.calls, ["1001", "1002"])
        self.assertEqual(card.index, 1)

    def test_a_different_query_downloads_the_new_first_photo(self):
        fetched = threading.Event()
        define = self.DefineAfterFetch(fetched, query="baseball bat")
        fetch = self.SignalFetch(fetched)
        search = SecondSearchTests.SearchByText(
            {"bat": [candidate(1)], "baseball bat": [candidate(7)]}
        )
        card = build_card("bat", "", search, define, fetch)
        self.assertEqual(card.image_data, b"data-1007")
        self.assertEqual(fetch.calls, ["1001", "1007"])

    def test_the_same_photo_in_both_searches_is_downloaded_once(self):
        fetched = threading.Event()
        define = self.DefineAfterFetch(fetched, query="baseball bat")
        fetch = self.SignalFetch(fetched)
        search = SecondSearchTests.SearchByText(
            {"bat": [candidate(1)], "baseball bat": [candidate(1), candidate(7)]}
        )
        card = build_card("bat", "", search, define, fetch)
        self.assertEqual(fetch.calls, ["1001"])
        self.assertEqual(card.image_data, b"data-1001")

    def test_a_search_error_does_not_download_anything(self):
        fetch = FakeFetch()
        build_card(
            "bat", "", FakeSearch(error=ImageSearchError("sin clave")),
            FakeDefine(), fetch,
        )
        self.assertEqual(fetch.calls, [])


class TimingTests(unittest.TestCase):
    def test_a_built_card_records_its_times(self):
        card, _fetch = make_card()
        self.assertGreaterEqual(card.total_seconds, 0.0)
        self.assertGreaterEqual(card.text_seconds, 0.0)
        self.assertGreaterEqual(card.image_seconds, 0.0)

    def test_times_come_from_the_clock(self):
        ticks = iter([10.0] + [12.5] * 10)
        card = build_card(
            "crowded", "", FakeSearch([candidate(1)]), FakeDefine(), FakeFetch(),
            clock=lambda: next(ticks),
        )
        self.assertEqual(card.total_seconds, 2.5)

    def test_instant_cards_show_no_time(self):
        self.assertEqual(timing_text(AutoCard(word="a", total_seconds=0.01)), "")
        self.assertEqual(timing_text(AutoCard(word="a")), "")

    def test_the_time_is_in_spanish_with_each_step(self):
        card = AutoCard(
            word="a", total_seconds=3.14, text_seconds=2.4, image_seconds=1.1
        )
        self.assertEqual(
            timing_text(card), "3,1 s (definición 2,4 s, imagen 1,1 s)"
        )

    def test_only_the_total_when_the_steps_are_unknown(self):
        self.assertEqual(timing_text(AutoCard(word="a", total_seconds=0.8)), "0,8 s")

    def test_another_image_has_only_its_own_time(self):
        card = AutoCard(
            word="a", candidates=(candidate(1), candidate(2)), index=0,
            total_seconds=5.0, text_seconds=4.0, image_seconds=3.0,
        )
        ticks = iter([1.0, 1.75])
        new = next_image(card, FakeFetch(), clock=lambda: next(ticks))
        self.assertEqual(new.total_seconds, 0.75)
        self.assertEqual(timing_text(new), "0,8 s")


if __name__ == "__main__":
    unittest.main()