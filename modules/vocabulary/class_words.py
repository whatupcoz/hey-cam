import re
from pathlib import Path

from core.command_processor import MAX_VOCABULARY_WORDS, clean_vocabulary_word
from core.word_categories import split_entry

MAX_TEXT_LENGTH = 20_000  # tope del texto de la lista
SEPARATORS = re.compile(r"[\n\r,;]+")


class ClassWordsError(Exception):
    """No se pudo guardar la lista de la clase; el mensaje es para el profesor."""


def parse_class_entries(text):
    """Las entradas de un texto pegado: una por línea (también se aceptan comas
    y punto y coma), cada una con un tipo opcional delante: «phrasal verb: pick
    up». Devuelve (entradas, rechazadas): entradas es una lista de (palabra,
    tipo) limpias, sin repetir y en orden (como mucho MAX_VOCABULARY_WORDS; el
    tipo es '' si no lo tiene), y rechazadas las que no sirven: con números,
    con acentos o con un tipo desconocido."""
    entries, rejected = [], []
    for piece in SEPARATORS.split(str(text)[:MAX_TEXT_LENGTH]):
        piece = " ".join(piece.split())
        if not piece:
            continue
        category, rest = split_entry(piece)
        cleaned = clean_vocabulary_word(rest) if category is not None else ""
        if not cleaned:
            if piece not in rejected:
                rejected.append(piece)
            continue
        position = next(
            (i for i, (word, _) in enumerate(entries) if word == cleaned), None
        )
        if position is None:
            entries.append((cleaned, category or ""))
        elif category and not entries[position][1]:
            entries[position] = (cleaned, category)  # la repetida aporta el tipo
    return entries[:MAX_VOCABULARY_WORDS], rejected


def parse_class_words(text):
    """Las palabras de un texto pegado (sin sus tipos). Devuelve (palabras,
    rechazadas); ver parse_class_entries."""
    entries, rejected = parse_class_entries(text)
    return [word for word, _ in entries], rejected


def voice_words(class_words, library_words, knows=None):
    """Las palabras que se pueden pedir por voz: primero las de la lista de la
    clase y luego las de la biblioteca.

    knows(palabra) -> True si el modelo de voz conoce esa palabra; si es None,
    no se filtra nada. En frases de varias palabras se comprueba cada una.

    Devuelve (usables, desconocidas): las desconocidas son las que el modelo de
    voz no conoce, así que no se podrían decir."""
    usable, unknown = [], []
    for word in list(class_words) + list(library_words):
        cleaned = clean_vocabulary_word(word)
        if not cleaned or cleaned in usable or cleaned in unknown:
            continue
        if knows is None or all(knows(part) for part in cleaned.split()):
            usable.append(cleaned)
        else:
            unknown.append(cleaned)
    return usable[:MAX_VOCABULARY_WORDS], unknown


class ClassWordStore:
    """Guarda en un archivo el texto de la lista de la clase, tal como lo
    escribió el profesor, para que pueda corregirlo después."""

    def __init__(self, path):
        self.path = Path(path)

    def load(self):
        try:
            return self.path.read_text(encoding="utf-8")[:MAX_TEXT_LENGTH]
        except (OSError, UnicodeDecodeError):
            return ""

    def words(self):
        return parse_class_words(self.load())[0]

    def entries(self):
        """Las entradas (palabra, tipo) de la lista guardada."""
        return parse_class_entries(self.load())[0]

    def save(self, text):
        text = str(text)[:MAX_TEXT_LENGTH]
        temporary = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(text, encoding="utf-8")
            temporary.replace(self.path)  # reemplazo de una sola vez
        except OSError as error:
            try:
                temporary.unlink()
            except OSError:
                pass
            raise ClassWordsError(f"No se pudo guardar la lista: {error}") from None
