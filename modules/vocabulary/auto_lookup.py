import concurrent.futures
import re
from dataclasses import dataclass, replace
from pathlib import Path

from modules.vocabulary.gemini_provider import DefinitionError
from modules.vocabulary.image_download import DownloadError
from modules.vocabulary.image_search import library_fields
from modules.vocabulary.pixabay_provider import ImageSearchError
from modules.vocabulary.vocabulary_manager import VocabEntry

MAX_DOWNLOAD_ATTEMPTS = 3   # cuántas imágenes se intentan antes de rendirse
PENDING_PREFIX = "pending-"
KNOWN_ERRORS = (ImageSearchError, DefinitionError, DownloadError)
GENERIC_ERROR = "Ocurrió un error inesperado."


class AutoLookupError(Exception):
    """No se pudo armar la tarjeta de una palabra; el mensaje es para el
    profesor y nunca contiene claves."""


@dataclass(frozen=True)
class AutoCard:
    """Una palabra nueva con su definición, su ejemplo y su imagen, todavía sin
    guardar en la biblioteca."""

    word: str
    meaning: str = ""
    definition: str = ""
    example: str = ""
    candidates: tuple = ()   # ImageCandidate, en el orden de Pixabay
    index: int = -1          # candidato cuya imagen se ve (-1 = ninguna)
    image_data: bytes = b""
    image_ext: str = ""
    notes: tuple = ()        # avisos para el profesor: qué faltó
    saved_before: bool = False  # la palabra ya estaba en la biblioteca antes
    category: str = ""       # tipo de palabra (phrasal verb, noun...); vacío = ninguno

    @property
    def has_image(self):
        return self.index >= 0 and bool(self.image_data)


def _message(error):
    """El mensaje de un error. De los errores conocidos se usa su texto (ya es
    claro y no tiene claves); de cualquier otro no se muestra ningún detalle."""
    return str(error) if isinstance(error, KNOWN_ERRORS) else GENERIC_ERROR


def _outcome(job):
    try:
        return job.result(), None
    except Exception as error:  # cualquier fallo se convierte en un aviso
        return None, error


def _download_from(candidates, start, fetch):
    """Descarga la primera imagen que funcione, empezando por 'start'. Devuelve
    (posición, bytes, extensión), o (-1, b"", "") si ninguna funcionó."""
    total = len(candidates)
    for step in range(min(total, MAX_DOWNLOAD_ATTEMPTS)):
        position = (start + step) % total
        try:
            data, extension = fetch(candidates[position])
        except DownloadError:
            continue
        return position, data, extension
    return -1, b"", ""

def _better_candidates(word, meaning, text, search):
    """Si la palabra tiene varios sentidos, la primera búsqueda (solo con la
    palabra) pudo traer fotos de otro sentido. Gemini dice con qué texto buscar
    la foto del sentido que usó en la definición: si es distinto de la palabra,
    se hace una segunda búsqueda. Si algo falla, se queda la primera. Devuelve
    los candidatos nuevos o None."""
    if text is None or meaning:
        return None
    query = " ".join(text.image_query.lower().split())
    if not query or query == " ".join(word.lower().split()):
        return None
    try:
        better = search(text.image_query, "")
    except Exception:  # la primera búsqueda ya sirve
        return None
    return tuple(better) or None

def build_card(word, meaning, search, define, fetch, category=""):
    """Arma la tarjeta de una palabra nueva. Es una llamada lenta: la interfaz
    debe hacerla en un hilo aparte.

    search(word, meaning) -> lista de ImageCandidate
    define(word, meaning) -> Definition
    fetch(candidate) -> (bytes, extensión)
    """
    # La búsqueda de imágenes y la definición no dependen una de otra: se piden
    # a la vez para esperar menos
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        image_job = pool.submit(search, word, meaning)
        if category:  # el tipo ayuda a definir bien (phrasal verb, adjective...)
            text_job = pool.submit(define, word, meaning, category)
        else:
            text_job = pool.submit(define, word, meaning)
        candidates, image_error = _outcome(image_job)
        text, text_error = _outcome(text_job)

    notes = []
    candidates = tuple(candidates or ())
    if image_error is None:
        candidates = _better_candidates(word, meaning, text, search) or candidates
    if image_error is not None:
        notes.append(_message(image_error))
    elif not candidates:
        notes.append("No se encontraron imágenes.")
    if text_error is not None:
        notes.append(_message(text_error))

    index, data, extension = -1, b"", ""
    if candidates:
        index, data, extension = _download_from(candidates, 0, fetch)
        if index < 0:
            notes.append("No se pudo descargar la imagen.")

    definition = text.definition if text is not None else ""
    example = text.example if text is not None else ""
    if index < 0 and not definition:
        raise AutoLookupError(" ".join(notes))

    return AutoCard(
        word=word,
        meaning=meaning,
        definition=definition,
        example=example,
        candidates=candidates,
        index=index,
        image_data=data,
        image_ext=extension,
        notes=tuple(notes),
        category=category,
    )


def next_image(card, fetch):
    """La misma tarjeta con la siguiente imagen. Se salta las que no se pueden
    descargar. Es una llamada lenta: la interfaz debe hacerla en un hilo
    aparte."""
    total = len(card.candidates)
    if total < 2:
        raise AutoLookupError("No hay otras imágenes para elegir.")
    start = card.index + 1  # sin imagen (-1) empieza por la primera
    tried = 0
    for step in range(total):
        position = (start + step) % total
        if position == card.index:
            continue
        if tried >= MAX_DOWNLOAD_ATTEMPTS:
            break
        tried += 1
        try:
            data, extension = fetch(card.candidates[position])
        except DownloadError:
            continue
        return replace(card, index=position, image_data=data, image_ext=extension)
    raise AutoLookupError("No se pudo descargar otra imagen.")


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:30] or "x"


def write_pending(card, folder):
    """Guarda la imagen de la tarjeta en una carpeta temporal para poder
    mostrarla. Cada imagen tiene su propio nombre, así la pantalla no muestra
    una imagen vieja al cambiar. Devuelve la ruta, o '' si no hay imagen."""
    if not card.has_image:
        return ""
    candidate = card.candidates[card.index]
    name = (
        f"{PENDING_PREFIX}{_slug(card.word)}-{_slug(candidate.image_id)}"
        f"{card.image_ext}"
    )
    folder = Path(folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        path.write_bytes(card.image_data)
    except OSError as error:
        raise AutoLookupError(f"No se pudo preparar la imagen: {error}") from None
    return str(path)


def clear_pending(folder):
    """Borra las imágenes temporales. Si alguna no se puede borrar, no pasa
    nada: solo queda un archivo suelto."""
    for path in Path(folder).glob(f"{PENDING_PREFIX}*"):
        try:
            path.unlink()
        except OSError:
            pass


def to_session_entry(card, image_path):
    """La tarjeta, lista para mostrarse en la clase."""
    return VocabEntry(
        word=card.word,
        definition=card.definition,
        example=card.example,
        image_path=image_path,
        meaning=card.meaning,
        category=card.category,
    )


def save_card(card, library):
    """Guarda la palabra en la biblioteca, con su imagen y los datos de su
    fuente. Devuelve la entrada guardada."""
    image_file, fields = "", {}
    if card.has_image:
        image_file = library.import_image_data(
            card.image_data, card.image_ext, card.word
        )
        fields = library_fields(card.candidates[card.index])
    return library.save(
        card.word,
        card.meaning,
        card.definition,
        card.example,
        image_file=image_file,
        category=card.category or None,
        **fields,
    )
