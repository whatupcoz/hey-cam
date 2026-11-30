import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

API_URL = "https://pixabay.com/api/"
CREDIT_TEXT = "Images from Pixabay"   # Pixabay pide mostrar de dónde vienen los resultados
CACHE_SECONDS = 24 * 60 * 60          # Pixabay exige guardar las respuestas 24 horas
RESULTS = 6                           # candidatos por búsqueda (Pixabay acepta de 3 a 200)
TIMEOUT_SECONDS = 10
MAX_QUERY_LENGTH = 100                # límite de Pixabay para el texto de búsqueda
MAX_RESPONSE_BYTES = 2_000_000


class ImageSearchError(Exception):
    """Error al buscar imágenes, con un mensaje legible para el profesor.

    Los mensajes nunca incluyen la dirección de la búsqueda, porque ahí va la
    clave.
    """


@dataclass(frozen=True)
class ImageCandidate:
    """Una imagen que se puede elegir para una palabra."""

    provider: str
    image_id: str
    preview_url: str   # miniatura pequeña, solo para mostrar los resultados
    image_url: str     # imagen grande (hasta 1280 px), para descargarla
    page_url: str      # página de la imagen en el proveedor
    author: str
    tags: str
    width: int
    height: int


def clean_query(word, meaning=""):
    """El texto de búsqueda: la palabra y, si hay, su sentido."""
    text = " ".join(f"{word} {meaning}".lower().split())
    return text[:MAX_QUERY_LENGTH].strip()


def build_url(key, query, results=RESULTS):
    params = {
        "key": key,
        "q": query,
        "image_type": "photo",
        "orientation": "horizontal",
        "safesearch": "true",   # solo imágenes aptas para todas las edades
        "lang": "en",
        "per_page": max(3, results),
    }
    return API_URL + "?" + urllib.parse.urlencode(params)


def _text(value):
    return str(value).strip() if value is not None else ""


def _number(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def parse_hits(data):
    """Los candidatos de una respuesta de Pixabay. Se saltan los resultados
    incompletos."""
    hits = data.get("hits") if isinstance(data, dict) else None
    if not isinstance(hits, list):
        raise ImageSearchError("Pixabay respondió algo inesperado.")
    candidates = []
    for hit in hits:
        if not isinstance(hit, dict):
            continue
        image_id = _text(hit.get("id"))
        preview = _text(hit.get("previewURL"))
        image = _text(hit.get("largeImageURL")) or _text(hit.get("webformatURL"))
        if not (image_id and preview and image):
            continue
        candidates.append(
            ImageCandidate(
                provider="pixabay",
                image_id=image_id,
                preview_url=preview,
                image_url=image,
                page_url=_text(hit.get("pageURL")),
                author=_text(hit.get("user")),
                tags=_text(hit.get("tags")),
                width=_number(hit.get("imageWidth")),
                height=_number(hit.get("imageHeight")),
            )
        )
    return candidates


def _http_message(code):
    if code == 429:
        return (
            "Pixabay pide esperar: se hicieron demasiadas búsquedas. "
            "Intenta de nuevo en un minuto."
        )
    if code in (400, 401, 403):
        return "Pixabay no aceptó la búsqueda. Revisa que la clave sea correcta."
    return f"Pixabay respondió con un error ({code})."


class PixabayProvider:
    """Busca imágenes en Pixabay. Cada respuesta se guarda 24 horas, como
    exigen sus reglas, así que repetir una búsqueda no hace otra petición.

    key_provider: función que devuelve la clave (así un cambio de clave se usa
    sin reiniciar). opener y clock se reciben de fuera para poder probarlo.
    """

    def __init__(
        self,
        key_provider,
        cache_folder,
        opener=None,
        clock=time.time,
        results=RESULTS,
    ):
        self._key_provider = key_provider
        self._cache_folder = Path(cache_folder)
        self._opener = opener if opener is not None else urllib.request.urlopen
        self._clock = clock
        self._results = results

    def search(self, word, meaning=""):
        """Devuelve la lista de candidatos (puede estar vacía) o lanza
        ImageSearchError. Es una llamada lenta: la interfaz debe hacerla en un
        hilo aparte."""
        query = clean_query(word, meaning)
        if not query:
            raise ImageSearchError("Escribe una palabra para buscar.")

        cached = self._read_cache(query)
        if cached is not None:
            return parse_hits(cached)

        key = (self._key_provider() or "").strip()
        if not key:
            raise ImageSearchError(
                "Falta la clave de Pixabay. Pégala en el panel de vocabulario."
            )
        data = self._fetch(build_url(key, query, self._results))
        candidates = parse_hits(data)  # se valida antes de guardar la respuesta
        self._write_cache(query, data)
        return candidates

    def _fetch(self, url):
        request = urllib.request.Request(url, headers={"User-Agent": "HeyCam/1.0"})
        try:
            with self._opener(request, timeout=TIMEOUT_SECONDS) as response:
                body = response.read(MAX_RESPONSE_BYTES)
        except urllib.error.HTTPError as error:
            raise ImageSearchError(_http_message(error.code)) from None
        except (urllib.error.URLError, OSError, TimeoutError):
            raise ImageSearchError("No hay conexión con Pixabay.") from None
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ImageSearchError("Pixabay respondió algo inesperado.") from None

    # ---------- respuestas guardadas ----------

    def _cache_path(self, query):
        digest = hashlib.sha1(query.encode("utf-8")).hexdigest()[:24]
        return self._cache_folder / f"{digest}.json"

    def _read_cache(self, query):
        try:
            saved = json.loads(self._cache_path(query).read_text(encoding="utf-8"))
            age = self._clock() - float(saved["saved_at"])
            if 0 <= age < CACHE_SECONDS:
                return saved["data"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _write_cache(self, query, data):
        try:
            self._cache_folder.mkdir(parents=True, exist_ok=True)
            payload = {"saved_at": self._clock(), "data": data}
            self._cache_path(query).write_text(
                json.dumps(payload), encoding="utf-8"
            )
        except OSError:
            pass  # sin caché la búsqueda funciona igual, solo hace otra petición