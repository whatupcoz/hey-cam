import logging

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

from core.command_processor import (
    set_choice_count,
    set_vocabulary_categories,
    set_vocabulary_words,
)
from interface.background_task import run_in_background
from interface.vocab_summary import VocabularySummary
from interface.vocabulary_display import VocabularyDisplay, default_ambient_position
from interface.vocabulary_panel import VocabularyPanel
from modules.vocabulary.auto_flow import AutoWordFlow
from modules.vocabulary.auto_lookup import clear_pending
from modules.vocabulary.choice import (
    EXPIRE_SECONDS,
    ChoiceState,
    describe,
    plan_choices,
    valid_sensitivity,
)
from modules.vocabulary.class_words import ClassWordStore
from modules.vocabulary.gemini_provider import ENV_NAME as GEMINI_ENV_NAME
from modules.vocabulary.gemini_provider import GeminiProvider
from modules.vocabulary.gemini_provider import default_key_path as gemini_key_path
from modules.vocabulary.image_search import fetch_image, search_with_previews
from modules.vocabulary.pixabay_key import KeyStore
from modules.vocabulary.pixabay_provider import PixabayProvider
from modules.vocabulary.vocabulary_library import LibraryError, VocabularyLibrary
from modules.vocabulary.phrase_choice import phrase_choices
from modules.vocabulary.voice_vocabulary import VoiceVocabulary

log = logging.getLogger(__name__)

NO_WORDS = "Todavía no hay palabras en la clase."
NO_LIBRARY = "No se pudo abrir la biblioteca de vocabulario."
UNKNOWN_COMMAND = "Ese comando de vocabulario no está disponible."


class _Timer:
    """Un temporizador de una sola vez que se puede cancelar."""

    def __init__(self, milliseconds, callback):
        self._timer = QTimer()
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(callback)
        self._timer.start(milliseconds)

    def stop(self):
        self._timer.stop()


def _schedule(milliseconds, callback):
    return _Timer(milliseconds, callback)


class VocabularyController:
    """Abre y cierra el vocabulario: la biblioteca, las ventanas para la clase,
    la búsqueda de imágenes, las definiciones automáticas, el panel privado del
    profesor y los comandos de voz.

    Las ventanas se crean la primera vez que se necesitan, así que no suman nada
    al arranque de Hey Cam si no se usan. Lo único que se prepara al arrancar es
    la lista de palabras que se pueden pedir por voz, y un problema con la
    biblioteca nunca afecta al timer.
    """

    def __init__(self, parent, settings):
        self._parent = parent
        self._settings = settings
        self._voice_widget = None
        self.library = None
        self.display = None
        self.panel = None
        self.flow = None
        self.summary = None
        self.voice = None
        self._pending_folder = None
        self._presenting = True  # lo decide AppController (ajustes y pantalla despejada)
        self._choice = None      # opciones de palabras parecidas esperando respuesta
        self._choice_timer = None
        self._choice_categories = {}  # frase -> tipo, de las opciones a la vista
        self.get_group = lambda: ""   # funcion() -> nombre del grupo (lo pone AppController)

    # ---------- piezas que se crean cuando se necesitan ----------

    def _ensure_library(self, show_errors):
        if self.library is not None:
            return True
        try:
            self.library = VocabularyLibrary()
        except LibraryError as error:
            if show_errors:
                QMessageBox.warning(self._parent, "Hey Cam", str(error))
            else:
                log.warning("Vocabulario por voz no disponible: %s", error)
            return False
        return True

    def _knows(self):
        """La función con la que el modelo de voz dice si conoce una palabra, o
        None si todavía no cargó."""
        recognizer = getattr(self._voice_widget, "recognizer", None)
        return recognizer.knows_word if recognizer is not None else None

    def _ensure_voice(self):
        if self.voice is not None:
            return
        store = ClassWordStore(self.library.folder / "class_words.txt")
        self.voice = VoiceVocabulary(
            store,
            lambda: [entry.word for entry in self.library.all_entries()],
            self._knows,
            set_vocabulary_words,
            library_categories=lambda: self.library.categories(),
            apply_categories=set_vocabulary_categories,
        )

    def _ensure(self):
        """Crea todo la primera vez. Devuelve False si no se pudo."""
        if self.panel is not None:
            return True
        if not self._ensure_library(show_errors=True):
            return False
        self._ensure_voice()

        self.display = VocabularyDisplay()
        saved = self._settings.get("vocabulary_widget")
        if saved:
            self.display.set_ambient_position(saved["cx"], saved["top"])
        self.display.on_ambient_moved = self._remember_position
        self.display.set_presenting(self._presenting)

        # Las claves viven en archivos del computador (o en variables de
        # entorno): nunca en el código ni en Git
        pixabay_keys = KeyStore()
        gemini_keys = KeyStore(gemini_key_path(), env_name=GEMINI_ENV_NAME)
        pixabay = PixabayProvider(pixabay_keys.get, self.library.folder / "api_cache")
        gemini = GeminiProvider(gemini_keys.get)

        # Las imágenes de palabras que todavía no se guardan viven aquí
        self._pending_folder = self.library.folder / "pending"
        clear_pending(self._pending_folder)  # restos de una ejecución anterior

        def search_previews(word, meaning):
            return search_with_previews(pixabay, word, meaning)

        self.flow = AutoWordFlow(
            self.library,
            self.display,
            pixabay.search,
            gemini.define,
            fetch_image,
            self._pending_folder,
            run_in_background,
            _schedule,
            on_status=self._report,
        )
        self.summary = VocabularySummary(
            self._settings,
            lambda: list(self.display.session.entries),
            self._report,
            lambda: self.get_group(),
        )
        self.panel = VocabularyPanel(
            self.library,
            self.display,
            pixabay_keys,
            search_previews,
            fetch_image,
            flow=self.flow,
            gemini_key_store=gemini_keys,
            voice=self.voice,
            confirmation=(self._get_confirmation, self._set_confirmation),
            summary=self.summary,
        )
        return True

    # ---------- voz ----------

    def attach_voice(self, voice_widget):
        """Se llama una vez al armar la ventana principal: deja listas las
        palabras que se pueden pedir por voz (aún sin saber cuáles conoce el
        modelo, que carga en segundo plano)."""
        self._voice_widget = voice_widget
        self._prepare_voice()

    def _prepare_voice(self):
        try:
            if self._ensure_library(show_errors=False):
                self._ensure_voice()
                self.voice.refresh()
        except Exception:
            # Nada del vocabulario puede afectar al timer ni a la voz
            log.exception("No se pudo preparar el vocabulario por voz")

    def on_voice_model_ready(self):
        """El modelo de voz terminó de cargar: se revisa cuáles palabras se
        pueden decir."""
        try:
            if self.panel is not None:
                self.panel.refresh_voice()
            elif self.voice is not None:
                self.voice.refresh()
        except Exception:
            log.exception("No se pudo revisar las palabras del vocabulario")

    def _say(self, text):
        if self.panel is not None:
            self.panel.report(text)
        return text

    def _report(self, text, error=False):
        """Avisos de lo que termina más tarde (una palabra armada, el guardado,
        un error de internet): van al panel y a la línea de estado de la ventana
        principal, para verlos sin abrir el panel."""
        if self.panel is not None:
            self.panel.report(text, error)
        if self._voice_widget is not None:
            self._voice_widget.set_status(text, error=error)

    def handle_command(self, command):
        """Ejecuta un comando de voz del vocabulario. Siempre devuelve un texto
        (si no, la ventana diría que el comando no está disponible)."""
        action = command.action

        if action == "vocabulary.choose":
            return self._choose(command.target)
        if action == "vocabulary.cancel_choice":
            return self._cancel_choice()

        if action == "vocabulary.show":
            if not self._ensure():
                return NO_LIBRARY
            text = command.text
            category = command.category or self._category_of(text)
            # Las frases de varias palabras salen de tu lista: no se confunden
            # con otras palabras, así que no piden confirmación
            pairs = phrase_choices(command, self._category_of, self._options_for)
            if pairs:
                return self._open_choice(
                    [phrase for phrase, _ in pairs], dict(pairs)
                )
            self._close_choice()  # una palabra nueva reemplaza a las opciones
            return self._say(self.flow.show_word(text, "", category))

        # Los demás comandos actúan sobre lo que ya está en la clase
        if self.display is None or not self.display.session.words():
            return NO_WORDS

        if action == "vocabulary.change_image":
            return self._say(self.flow.change_image())
        if action == "vocabulary.remove":
            return self._say(self.flow.remove_word())

        display = self.display
        if action == "vocabulary.list_show":
            return f"Lista de palabras de hoy ({display.show_word_list()})"
        if action == "vocabulary.list_hide":
            display.hide_word_list()
            return "Lista de palabras oculta"
        if action == "vocabulary.next":
            display.next()
            return "Siguiente palabra"
        if action == "vocabulary.previous":
            display.previous()
            return "Palabra anterior"
        if action == "vocabulary.pause":
            display.pause()
            return "Vocabulario en pausa"
        if action == "vocabulary.resume":
            display.resume()
            return "Vocabulario reanudado"
        if action == "vocabulary.compact":
            display.set_compact(True)
            return "Definiciones ocultas"
        if action == "vocabulary.full":
            display.set_compact(False)
            return "Definiciones visibles"
        if action == "vocabulary.repeat":
            display.repeat()
            return "Repitiendo la palabra"
        return UNKNOWN_COMMAND

    # ---------- palabras parecidas ----------

    def _category_of(self, word):
        """El tipo de una palabra de la lista o de la biblioteca ('' si no tiene)."""
        return self.voice.category_of(word) if self.voice is not None else ""

    def _get_confirmation(self):
        return valid_sensitivity(self._settings.get("vocabulary_confirmation"))

    def _set_confirmation(self, value):
        self._settings.set("vocabulary_confirmation", valid_sensitivity(value))
        self._settings.save()

    def _known_words(self):
        """Las palabras que la app ya sabe definir (biblioteca y lista de voz)."""
        words = []
        if self.library is not None:
            words += [entry.word for entry in self.library.all_entries()]
        if self.voice is not None:
            words += list(self.voice.usable) + list(self.voice.unknown)
        return list(dict.fromkeys(words))

    def _options_for(self, word, heard=""):
        """Las opciones para confirmar la palabra pedida, o [] si no hace falta.
        Un fallo aquí nunca debe impedir mostrar la palabra."""
        try:
            return plan_choices(
                word, self._known_words(), self._get_confirmation(), heard
            )
        except Exception:
            log.exception("No se pudieron calcular las palabras parecidas")
            return []

    def _open_choice(self, options, categories=None):
        self._close_choice()
        self._choice_categories = dict(categories or {})
        self._choice = ChoiceState(tuple(options))
        set_choice_count(len(options))
        if self.display is not None:
            self.display.show_choices(options)
        self._choice_timer = _schedule(
            int(EXPIRE_SECONDS * 1000), self._expire_choice
        )
        return self._say(
            f"¿Cuál palabra? {describe(options)}. Di «option one», «option two»… "
            "o «cancel options»."
        )

    def _close_choice(self):
        if self._choice_timer is not None:
            self._choice_timer.stop()
            self._choice_timer = None
        self._choice = None
        self._choice_categories = {}
        set_choice_count(0)
        if self.display is not None:
            self.display.hide_choices()

    def _expire_choice(self):
        self._choice_timer = None
        if self._choice is not None:
            self._close_choice()
            self._report("Las opciones se cerraron sin respuesta.")

    def _choose(self, number):
        state = self._choice
        if state is None:
            return "No hay opciones para elegir."
        word = state.pick(number)
        if not word:
            return "Esa opción no existe."
        category = self._choice_categories.get(word) or self._category_of(word)
        self._close_choice()
        return self._say(self.flow.show_word(word, "", category))

    def _cancel_choice(self):
        if self._choice is None:
            return "No hay opciones para cancelar."
        self._close_choice()
        return self._say("Opciones canceladas.")

    # ---------- ventana ----------

    def new_class(self):
        """Empieza una clase nueva (Class Flow): la lista de palabras de hoy
        parte de cero. Lo guardado en la biblioteca no cambia."""
        if self.display is not None:
            self.display.new_session()

    def class_completed(self):
        """Una clase termino completa: se crea el PDF de las palabras de hoy
        (si ya se uso el vocabulario y el docente lo tiene activado)."""
        if self.summary is None or self.display is None:
            return
        if not self.display.session.entries:
            return
        try:
            self.summary.class_completed()
        except Exception:
            log.exception("No se pudo crear el resumen de la clase")

    def reset_position(self):
        """Devuelve el widget pequeño a su sitio de siempre (arriba a la derecha
        de la pantalla del aula) y lo recuerda, aunque todavía no se haya creado."""
        cx, top = default_ambient_position()
        if self.display is not None:
            self.display.place_ambient(cx, top)
        self._remember_position(cx, top)

    def _remember_position(self, cx, top):
        self._settings.set("vocabulary_widget", {"cx": cx, "top": top})
        self._settings.save()

    def set_presenting(self, presenting):
        """Muestra u oculta el vocabulario en la pantalla de los estudiantes."""
        self._presenting = bool(presenting)
        if self.display is not None:
            self.display.set_presenting(presenting)

    def ensure_panel(self):
        """El panel privado (se crea la primera vez). None si no se pudo."""
        return self.panel if self._ensure() else None

    def open_panel(self):
        """Abre el panel privado del vocabulario."""
        if self._ensure():
            self.panel.show_panel()

    def close(self):
        self._close_choice()
        if self.flow is not None:
            self.flow.close()
        if self.panel is not None:
            self.panel.close()
        if self.display is not None:
            self.display.shutdown()
        if self._pending_folder is not None:
            clear_pending(self._pending_folder)
        if self.library is not None:
            self.library.close()
        self.flow = None
        self.panel = None
        self.display = None
        self.voice = None
        self.library = None
        self._voice_widget = None
        self._pending_folder = None
