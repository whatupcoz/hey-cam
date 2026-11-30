from dataclasses import replace

from modules.vocabulary.auto_lookup import (
    AutoLookupError,
    build_card,
    next_image,
    save_card,
    to_session_entry,
    write_pending,
)
from modules.vocabulary.vocabulary_library import LibraryError
from modules.vocabulary.vocabulary_manager import normalize

COMMIT_SECONDS = 11.0   # un poco más que la tarjeta grande, que dura 10 s
BUSY_TEXT = "Espera: todavía estoy preparando otra palabra."
NO_ALTERNATIVES = "No hay otras imágenes para esta palabra."
GENERIC_ERROR = "Ocurrió un error inesperado."


def _label(word, meaning):
    return word if not meaning else f"{word} — {meaning}"


def _key(card):
    return (normalize(card.word), normalize(card.meaning))


def _error_text(error):
    """El mensaje de un error. De los errores conocidos se usa su texto (ya es
    claro y no tiene claves); de cualquier otro no se muestra ningún detalle."""
    return str(error) if isinstance(error, AutoLookupError) else GENERIC_ERROR


class AutoWordFlow:
    """Lo que pasa cuando el profesor pide una palabra: si ya está en la
    biblioteca se muestra; si no, se arma sola con imagen, definición y
    ejemplo, y se guarda en la biblioteca a menos que el profesor la quite.

    No tiene ventanas: todo lo externo se recibe de fuera, así se puede probar.
        search(palabra, sentido) -> lista de ImageCandidate
        define(palabra, sentido) -> Definition
        fetch(candidato) -> (bytes, extensión)
        run(función, callback): ejecuta 'función' en otro hilo y llama a
            callback(resultado, error) en el hilo de la interfaz
        schedule(milisegundos, función) -> algo con .stop()
        on_status(texto, error): avisa lo que pasa cuando algo termina más tarde
    """

    def __init__(
        self,
        library,
        display,
        search,
        define,
        fetch,
        pending_folder,
        run,
        schedule,
        on_status=None,
        commit_seconds=COMMIT_SECONDS,
    ):
        self.library = library
        self.display = display
        self._search = search
        self._define = define
        self._fetch = fetch
        self._pending_folder = pending_folder
        self._run = run
        self._schedule = schedule
        self._on_status = on_status
        self._commit_seconds = commit_seconds
        self._card = None       # la última tarjeta armada
        self._busy = False
        self._token = 0         # para ignorar resultados que llegan tarde
        self._timer = None
        self._auto_saved = {}   # (palabra, sentido) -> id en la biblioteca

    @property
    def busy(self):
        return self._busy

    def _status(self, text, error=False):
        if self._on_status is not None:
            self._on_status(text, error)

    def _begin(self):
        self._busy = True
        self._token += 1
        return self._token

    # ---------- pedir una palabra ----------

    def _from_library(self, word, meaning):
        if meaning:
            return self.library.get(word, meaning)
        exact = self.library.get(word, "")
        if exact is not None:
            return exact
        found = self.library.find(word)
        return found[0] if found else None

    def show_word(self, word, meaning=""):
        """Muestra una palabra. Devuelve el texto para el profesor; si la
        palabra es nueva, lo demás ocurre en segundo plano y se avisa con
        on_status."""
        word = " ".join(str(word).split())
        meaning = " ".join(str(meaning).split())
        if not word:
            return "Escribe una palabra."
        if self._busy:
            return BUSY_TEXT

        entry = self._from_library(word, meaning)
        if entry is not None:
            self.display.add(self.library.to_session_entry(entry))
            return f"Mostrando: {_label(entry.word, entry.meaning)}"

        token = self._begin()
        self._run(
            lambda: build_card(word, meaning, self._search, self._define, self._fetch),
            lambda card, error: self._on_card(token, card, error),
        )
        return f"Buscando «{word}»..."

    def _on_card(self, token, card, error):
        if token != self._token:
            return  # se cerró o se empezó otra cosa
        self._busy = False
        if error is not None:
            self._status(_error_text(error), True)
            return
        self._show_card(card)

    def _show_card(self, card):
        try:
            path = write_pending(card, self._pending_folder)
        except AutoLookupError as error:
            path = ""
            card = replace(card, notes=card.notes + (str(error),))
        self._card = card
        self.display.update(to_session_entry(card, path))
        self._schedule_commit()
        text = f"Mostrando: {_label(card.word, card.meaning)}"
        if card.notes:
            text += ". " + " ".join(card.notes)
        self._status(text, bool(card.notes))

    # ---------- guardar sola ----------

    def _schedule_commit(self):
        self._cancel_commit()
        self._timer = self._schedule(int(self._commit_seconds * 1000), self._commit)

    def _cancel_commit(self):
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _commit(self):
        self._timer = None
        card = self._card
        if card is None:
            return
        label = _label(card.word, card.meaning)
        if not (card.has_image and card.definition):
            self._status(
                f"No se guardó «{label}»: faltó la imagen o la definición. "
                "Se intentará de nuevo la próxima vez.",
                True,
            )
            return
        try:
            saved = save_card(card, self.library)
        except LibraryError as error:
            self._status(str(error), True)
            return
        self._auto_saved[_key(card)] = saved.id
        self._status(f"Guardada en la biblioteca: {label}")

    # ---------- cambiar la imagen ----------

    def change_image(self):
        """Cambia a la siguiente imagen de la palabra que se está viendo."""
        if self._busy:
            return BUSY_TEXT
        card = self._card
        current = self.display.session.current()
        if card is None or current is None or current.key != _key(card):
            return NO_ALTERNATIVES
        if len(card.candidates) < 2:
            return NO_ALTERNATIVES
        self._cancel_commit()
        token = self._begin()
        self._run(
            lambda: next_image(card, self._fetch),
            lambda new, error: self._on_image(token, card, new, error),
        )
        return "Buscando otra imagen..."

    def _on_image(self, token, old_card, new_card, error):
        if token != self._token:
            return
        self._busy = False
        if self._card is not old_card:
            return  # la palabra se quitó mientras se descargaba la imagen
        if error is not None:
            self._status(_error_text(error), True)
            if _key(old_card) not in self._auto_saved:
                self._schedule_commit()  # que la palabra no se quede sin guardar
            return
        self._show_card(new_card)

    # ---------- quitar la palabra ----------

    def remove_word(self):
        """Quita de la clase la palabra que se está viendo. Si se guardó sola en
        esta clase, también se borra de la biblioteca; las palabras guardadas
        de antes nunca se borran por aquí."""
        current = self.display.session.current()
        if current is None:
            return "No hay ninguna palabra que quitar."
        key = current.key
        card = self._card
        if card is not None and key == _key(card):
            self._cancel_commit()
            self._card = None
        self.display.remove()
        label = _label(current.word, current.meaning)
        library_id = self._auto_saved.pop(key, None)
        if library_id is not None:
            self.library.delete(library_id)
            return f"Quité «{label}» y la borré de la biblioteca."
        return f"Quité «{label}»."

    # ---------- cierre ----------

    def close(self):
        self._token += 1
        self._busy = False
        self._cancel_commit()
        self._card = None