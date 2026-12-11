import tempfile
import unittest
from pathlib import Path

from modules.vocabulary.auto_flow import BUSY_TEXT, NO_ALTERNATIVES, AutoWordFlow
from modules.vocabulary.gemini_provider import Definition, DefinitionError
from modules.vocabulary.image_download import DownloadError
from modules.vocabulary.image_search import library_fields
from modules.vocabulary.pixabay_provider import ImageCandidate, ImageSearchError
from modules.vocabulary.vocabulary_library import VocabularyLibrary
from modules.vocabulary.vocabulary_manager import VocabularySession

DEFINITION = Definition("A place where boats stay.", "The boats are in the harbor.")
COMMIT_MS = 11000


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


class FakeClock:
    def __call__(self):
        return 100.0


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

    def __call__(self, word, meaning):
        if self.error is not None:
            raise self.error
        return DEFINITION


class FakeFetch:
    """Hace de internet: devuelve datos falsos."""

    def __init__(self, failing=()):
        self.failing = set(failing)

    def __call__(self, item):
        if item.image_id in self.failing:
            raise DownloadError("fallo")
        return b"data-" + item.image_id.encode("utf-8"), ".jpg"


class FakeDisplay:
    """Hace de la ventana de la clase, con una sesión de verdad."""

    def __init__(self):
        self.session = VocabularySession(FakeClock())
        self.calls = []

    def add(self, entry):
        self.calls.append("add")
        self.session.add(entry)

    def update(self, entry):
        self.calls.append("update")
        self.session.update(entry)

    def remove(self):
        self.calls.append("remove")
        return self.session.remove()


class DeferredRun:
    """Guarda los trabajos lentos y los ejecuta cuando el test lo pide."""

    def __init__(self):
        self.jobs = []

    def run(self, function, callback):
        self.jobs.append((function, callback))

    def run_all(self):
        while self.jobs:
            function, callback = self.jobs.pop(0)
            try:
                result, error = function(), None
            except Exception as exc:  # igual que el ayudante real
                result, error = None, exc
            callback(result, error)


class FakeHandle:
    def __init__(self, ms, callback):
        self.ms = ms
        self.callback = callback
        self.stopped = False
        self.fired = False

    def stop(self):
        self.stopped = True


class FakeScheduler:
    """Hace de los temporizadores: nada pasa hasta que el test dispara."""

    def __init__(self):
        self.handles = []

    def schedule(self, ms, callback):
        handle = FakeHandle(ms, callback)
        self.handles.append(handle)
        return handle

    def active(self):
        return [h for h in self.handles if not h.stopped and not h.fired]

    def fire(self):
        for handle in self.active():
            handle.fired = True
            handle.callback()


class AutoFlowTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.library = VocabularyLibrary(self.root / "vocabulary")
        self.display = FakeDisplay()
        self.runner = DeferredRun()
        self.scheduler = FakeScheduler()
        self.messages = []
        self.pending = self.root / "pending"
        self.search = FakeSearch([candidate(n) for n in (1, 2, 3)])
        self.define = FakeDefine()
        self.fetch = FakeFetch()
        self.flow = AutoWordFlow(
            self.library,
            self.display,
            self.search,
            self.define,
            self.fetch,
            self.pending,
            self.runner.run,
            self.scheduler.schedule,
            on_status=lambda text, error: self.messages.append((text, error)),
            commit_seconds=11.0,
        )

    def tearDown(self):
        self.library.close()  # en Windows no se puede borrar un archivo abierto
        self._tmp.cleanup()

    def images(self):
        return sorted(p.name for p in self.library.images_folder.iterdir())

    def shown(self, word="harbor"):
        """Pide una palabra nueva y termina de prepararla."""
        self.flow.show_word(word)
        self.runner.run_all()

    # ---------- palabras de la biblioteca ----------

    def test_a_library_word_is_shown_without_building(self):
        self.library.save("crowded", definition="A place full of people.")
        self.assertEqual(self.flow.show_word("Crowded"), "Mostrando: crowded")
        self.assertEqual(self.display.session.words(), ["crowded"])
        self.assertEqual(self.runner.jobs, [])
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.scheduler.handles, [])
        self.assertEqual(self.search.calls, [])

    def test_a_word_saved_again_replaces_the_old_copy_in_todays_class(self):
        saved = self.library.save("physiotherapy", definition="Old definition.",
                                  example="Old example.")
        self.flow.show_word("physiotherapy")
        self.library.delete(saved.id)           # se borra y se vuelve a guardar
        self.library.save("physiotherapy", definition="The job of helping people.",
                          example="She studies physiotherapy.")
        self.flow.show_word("physiotherapy")
        entries = self.display.session.entries
        self.assertEqual(len(entries), 1)       # sin duplicar
        self.assertEqual(entries[0].definition, "The job of helping people.")
        self.assertEqual(entries[0].example, "She studies physiotherapy.")

    def test_without_a_meaning_the_first_saved_sense_is_shown(self):
        self.library.save("bank", "money", definition="d1")
        self.library.save("bank", "river", definition="d2")
        self.assertEqual(self.flow.show_word("bank"), "Mostrando: bank — money")
        self.assertEqual(self.display.session.entries[0].meaning, "money")

    def test_the_general_sense_is_preferred(self):
        self.library.save("bank", "money")
        self.library.save("bank", "")
        self.assertEqual(self.flow.show_word("bank"), "Mostrando: bank")
        self.assertEqual(self.display.session.entries[0].meaning, "")

    def test_a_meaning_selects_that_sense(self):
        self.library.save("bank", "money")
        self.library.save("bank", "river")
        self.assertEqual(self.flow.show_word("bank", "river"), "Mostrando: bank — river")
        self.assertEqual(self.display.session.entries[0].meaning, "river")

    # ---------- palabras nuevas ----------

    def test_a_new_word_is_built_in_the_background(self):
        self.assertEqual(self.flow.show_word("  harbor  "), "Buscando «harbor»...")
        self.assertTrue(self.flow.busy)
        self.assertEqual(self.display.session.words(), [])  # nada se muestra aún
        self.assertEqual(len(self.runner.jobs), 1)
        self.runner.run_all()
        self.assertFalse(self.flow.busy)
        entry = self.display.session.current()
        self.assertEqual(entry.word, "harbor")
        self.assertEqual(entry.definition, DEFINITION.definition)
        self.assertEqual(entry.example, DEFINITION.example)
        self.assertTrue(Path(entry.image_path).is_file())
        self.assertEqual(Path(entry.image_path).parent, self.pending)
        self.assertEqual(self.messages[-1], ("Mostrando: harbor", False))
        self.assertEqual(len(self.scheduler.active()), 1)
        self.assertEqual(self.scheduler.active()[0].ms, COMMIT_MS)
        self.assertEqual(self.library.count(), 0)  # todavía no se guardó

    def test_a_slow_card_shows_how_long_it_took(self):
        import time as _time

        class SlowDefine:
            def __call__(self, word, meaning):
                _time.sleep(0.12)
                return DEFINITION

        self.flow._define = SlowDefine()
        self.flow.show_word("harbor")
        self.runner.run_all()
        text, error = self.messages[-1]
        self.assertFalse(error)
        self.assertTrue(text.startswith("Mostrando: harbor — 0,1 s (definición"))

    def test_the_meaning_reaches_the_search_and_the_library(self):
        self.flow.show_word("harbor", "port")
        self.runner.run_all()
        self.assertEqual(self.search.calls, [("harbor", "port")])
        self.scheduler.fire()
        self.assertIsNotNone(self.library.get("harbor", "port"))

    def test_it_is_saved_by_itself(self):
        self.shown()
        self.scheduler.fire()
        saved = self.library.get("harbor")
        self.assertEqual(saved.definition, DEFINITION.definition)
        self.assertEqual(saved.example, DEFINITION.example)
        self.assertEqual(saved.provider, "pixabay")
        self.assertEqual(saved.image_ref, "1001")
        self.assertEqual(saved.author, "author1")
        self.assertEqual(
            Path(self.library.image_path(saved)).read_bytes(), b"data-1001"
        )
        self.assertEqual(
            self.messages[-1], ("Guardada en la biblioteca: harbor", False)
        )

    def test_a_saved_word_comes_from_the_library_next_time(self):
        self.shown()
        self.scheduler.fire()
        self.assertEqual(self.flow.show_word("harbor"), "Mostrando: harbor")
        self.assertEqual(self.runner.jobs, [])
        self.assertEqual(len(self.search.calls), 1)

    # ---------- cambiar la imagen ----------

    def test_change_image_before_it_is_saved(self):
        self.shown()
        first = self.display.session.current().image_path
        first_handle = self.scheduler.active()[0]
        self.assertEqual(self.flow.change_image(), "Buscando otra imagen...")
        self.assertTrue(self.flow.busy)
        self.assertTrue(first_handle.stopped)  # no se guarda con la imagen vieja
        self.runner.run_all()
        second = self.display.session.current().image_path
        self.assertNotEqual(first, second)
        self.assertEqual(Path(second).read_bytes(), b"data-1002")
        self.assertEqual(len(self.scheduler.active()), 1)
        self.scheduler.fire()
        saved = self.library.get("harbor")
        self.assertEqual(saved.image_ref, "1002")
        self.assertEqual(
            Path(self.library.image_path(saved)).read_bytes(), b"data-1002"
        )

    def test_change_image_after_it_was_saved(self):
        self.shown()
        self.scheduler.fire()
        self.flow.change_image()
        self.runner.run_all()
        self.scheduler.fire()
        self.assertEqual(self.library.count(), 1)
        self.assertEqual(self.library.get("harbor").image_ref, "1002")
        self.assertEqual(len(self.images()), 1)
        saved = self.library.get("harbor")
        self.assertEqual(
            Path(self.library.image_path(saved)).read_bytes(), b"data-1002"
        )

    def test_change_image_with_a_single_candidate(self):
        self.search.candidates = [candidate(1)]
        self.shown()
        self.assertEqual(self.flow.change_image(), NO_ALTERNATIVES)
        self.assertEqual(self.runner.jobs, [])

    def test_change_image_with_nothing_shown(self):
        self.assertEqual(self.flow.change_image(), NO_ALTERNATIVES)
        self.assertEqual(self.runner.jobs, [])

    def test_change_image_that_fails_before_saving_still_saves_the_word(self):
        self.shown()
        self.fetch.failing = {"1002", "1003"}
        self.assertEqual(self.flow.change_image(), "Buscando otra imagen...")
        self.runner.run_all()
        self.assertEqual(
            self.messages[-1], ("No se pudo descargar otra imagen.", True)
        )
        self.assertEqual(len(self.scheduler.active()), 1)
        self.scheduler.fire()
        self.assertEqual(self.library.get("harbor").image_ref, "1001")

    def test_change_image_that_fails_after_saving_does_nothing_more(self):
        self.shown()
        self.scheduler.fire()
        self.fetch.failing = {"1002", "1003"}
        self.flow.change_image()
        self.runner.run_all()
        self.assertTrue(self.messages[-1][1])
        self.assertEqual(self.scheduler.active(), [])
        self.assertEqual(self.library.get("harbor").image_ref, "1001")

    # ---------- cambiar la imagen de una palabra guardada de antes ----------

    def save_old_word(self, word="kettle", number=1, **extra):
        """Una palabra que ya estaba en la biblioteca antes de esta clase."""
        image = self.library.import_image_data(
            b"data-" + str(1000 + number).encode("utf-8"), ".jpg", word
        )
        fields = extra or library_fields(candidate(number))
        return self.library.save(
            word, "", "A pot for hot water.", "Fill the kettle.",
            image_file=image, **fields,
        )

    def test_change_image_of_a_saved_word(self):
        self.save_old_word()  # tiene la imagen 1001, la primera candidata
        self.flow.show_word("kettle")
        self.assertEqual(self.flow.change_image(), "Buscando otra imagen...")
        self.assertTrue(self.flow.busy)
        self.runner.run_all()
        entry = self.display.session.current()
        self.assertEqual(Path(entry.image_path).read_bytes(), b"data-1002")
        self.assertEqual(entry.definition, "A pot for hot water.")
        self.assertEqual(entry.example, "Fill the kettle.")
        self.assertEqual(len(self.scheduler.active()), 1)
        self.scheduler.fire()
        saved = self.library.get("kettle")
        self.assertEqual(saved.image_ref, "1002")
        self.assertEqual(
            Path(self.library.image_path(saved)).read_bytes(), b"data-1002"
        )
        self.assertEqual(self.library.count(), 1)
        self.assertEqual(len(self.images()), 1)
        self.assertEqual(self.search.calls, [("kettle", "")])

    def test_a_saved_word_keeps_going_around_its_images(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        seen = []
        for _ in range(3):
            self.assertEqual(self.flow.change_image(), "Buscando otra imagen...")
            self.runner.run_all()
            seen.append(Path(self.display.session.current().image_path).read_bytes())
        self.assertEqual(seen, [b"data-1002", b"data-1003", b"data-1001"])
        self.assertEqual(self.search.calls, [("kettle", "")])  # una sola búsqueda

    def test_a_local_image_starts_from_the_first_candidate(self):
        self.save_old_word(provider="local", license_info="Imagen del profesor")
        self.flow.show_word("kettle")
        self.flow.change_image()
        self.runner.run_all()
        entry = self.display.session.current()
        self.assertEqual(Path(entry.image_path).read_bytes(), b"data-1001")
        self.scheduler.fire()
        saved = self.library.get("kettle")
        self.assertEqual(saved.provider, "pixabay")
        self.assertEqual(saved.image_ref, "1001")
        self.assertEqual(len(self.images()), 1)

    def test_a_saved_word_without_an_image_gets_one(self):
        self.library.save("kettle", definition="A pot.", example="Fill it.")
        self.flow.show_word("kettle")
        self.flow.change_image()
        self.runner.run_all()
        self.scheduler.fire()
        saved = self.library.get("kettle")
        self.assertEqual(saved.image_ref, "1001")
        self.assertEqual(saved.definition, "A pot.")
        self.assertEqual(len(self.images()), 1)

    def test_remove_word_never_deletes_a_saved_word_after_changing_its_image(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        self.flow.change_image()
        self.runner.run_all()
        self.scheduler.fire()
        self.assertEqual(self.flow.remove_word(), "Quité «kettle».")
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.library.count(), 1)

    def test_a_search_error_while_changing_a_saved_image(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        self.search.error = ImageSearchError("sin clave")
        self.flow.change_image()
        self.runner.run_all()
        self.assertEqual(self.messages[-1], ("sin clave", True))
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.scheduler.active(), [])
        self.assertEqual(self.library.get("kettle").image_ref, "1001")

    def test_a_saved_word_with_a_single_image_has_no_alternatives(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        self.search.candidates = [candidate(1)]
        self.flow.change_image()
        self.runner.run_all()
        self.assertEqual(self.messages[-1], (NO_ALTERNATIVES, True))
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.scheduler.active(), [])

    def test_a_failed_download_while_changing_a_saved_image(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        self.fetch.failing = {"1002", "1003"}
        self.flow.change_image()
        self.runner.run_all()
        self.assertEqual(
            self.messages[-1], ("No se pudo descargar otra imagen.", True)
        )
        self.assertEqual(self.scheduler.active(), [])
        self.assertEqual(self.library.get("kettle").image_ref, "1001")

    def test_a_saved_word_removed_while_its_image_changes_does_not_come_back(self):
        self.save_old_word()
        self.flow.show_word("kettle")
        self.flow.change_image()
        self.flow.remove_word()
        self.runner.run_all()
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.scheduler.active(), [])
        self.assertEqual(self.library.get("kettle").image_ref, "1001")

    def test_a_pending_card_is_saved_when_another_word_arrives(self):
        self.shown("harbor")
        self.assertEqual(self.library.count(), 0)
        self.shown("bridge")
        self.assertIsNotNone(self.library.get("harbor"))
        self.assertIsNone(self.library.get("bridge"))
        self.assertEqual(len(self.scheduler.active()), 1)
        self.scheduler.fire()
        self.assertIsNotNone(self.library.get("bridge"))
        self.assertEqual(self.library.count(), 2)

    # ---------- quitar la palabra ----------

    def test_remove_word_before_it_is_saved(self):
        self.shown()
        handle = self.scheduler.active()[0]
        self.assertEqual(self.flow.remove_word(), "Quité «harbor».")
        self.assertEqual(self.display.session.words(), [])
        self.assertTrue(handle.stopped)
        self.scheduler.fire()
        self.assertEqual(self.library.count(), 0)

    def test_remove_word_after_it_was_saved_deletes_it_from_the_library(self):
        self.shown()
        self.scheduler.fire()
        self.assertEqual(
            self.flow.remove_word(), "Quité «harbor» y la borré de la biblioteca."
        )
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.library.count(), 0)
        self.assertEqual(self.images(), [])

    def test_remove_word_never_deletes_older_library_words(self):
        self.library.save("crowded", definition="A place full of people.")
        self.flow.show_word("crowded")
        self.assertEqual(self.flow.remove_word(), "Quité «crowded».")
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.library.count(), 1)

    def test_remove_word_with_nothing_shown(self):
        self.assertEqual(
            self.flow.remove_word(), "No hay ninguna palabra que quitar."
        )

    def test_the_word_removed_while_changing_its_image_is_not_brought_back(self):
        self.shown()
        self.flow.change_image()
        self.flow.remove_word()
        self.runner.run_all()
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.scheduler.active(), [])

    # ---------- esperar, errores y cierre ----------

    def test_requests_wait_while_busy(self):
        self.flow.show_word("harbor")
        self.assertEqual(self.flow.show_word("bridge"), BUSY_TEXT)
        self.assertEqual(self.flow.change_image(), BUSY_TEXT)
        self.assertEqual(len(self.runner.jobs), 1)
        self.runner.run_all()
        self.assertFalse(self.flow.busy)

    def test_a_build_error_is_reported(self):
        self.search.error = ImageSearchError("sin clave")
        self.define.error = DefinitionError("límite de uso")
        self.shown()
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertIn("sin clave", text)
        self.assertIn("límite de uso", text)
        self.assertEqual(self.display.session.words(), [])
        self.assertFalse(self.flow.busy)
        self.assertEqual(self.scheduler.active(), [])

    def test_unexpected_error_details_are_not_shown(self):
        self.search.error = RuntimeError("detalle secreto")
        self.define.error = ValueError("otro secreto")
        self.shown()
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertNotIn("secreto", text)
        self.assertIn("inesperado", text)

    def test_a_word_without_definition_is_shown_but_not_saved(self):
        self.define.error = DefinitionError("límite de uso")
        self.shown()
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertIn("límite de uso", text)
        self.assertEqual(self.display.session.current().definition, "")
        self.scheduler.fire()
        self.assertEqual(self.library.count(), 0)
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertTrue(text.startswith("No se guardó «harbor»"))

    def test_a_word_without_image_is_shown_but_not_saved(self):
        self.search.candidates = []
        self.shown()
        self.assertEqual(self.display.session.current().image_path, "")
        self.assertEqual(self.display.session.current().definition, DEFINITION.definition)
        self.scheduler.fire()
        self.assertEqual(self.library.count(), 0)
        self.assertTrue(self.messages[-1][1])

    def test_results_that_arrive_after_closing_are_ignored(self):
        self.flow.show_word("harbor")
        self.flow.close()
        self.assertFalse(self.flow.busy)
        self.runner.run_all()
        self.assertEqual(self.display.session.words(), [])
        self.assertEqual(self.messages, [])

    def test_closing_cancels_the_save(self):
        self.shown()
        handle = self.scheduler.active()[0]
        self.flow.close()
        self.assertTrue(handle.stopped)
        self.scheduler.fire()
        self.assertEqual(self.library.count(), 0)

    def test_an_empty_word_is_rejected(self):
        self.assertEqual(self.flow.show_word("   "), "Escribe una palabra.")
        self.assertEqual(self.runner.jobs, [])
        self.assertFalse(self.flow.busy)

    def test_a_failed_save_is_reported(self):
        self.shown()
        self.library.images_folder.rmdir()  # la carpeta está vacía
        self.scheduler.fire()
        text, error = self.messages[-1]
        self.assertTrue(error)
        self.assertIn("No se pudo guardar la imagen", text)
        self.assertEqual(self.library.count(), 0)


if __name__ == "__main__":
    unittest.main()