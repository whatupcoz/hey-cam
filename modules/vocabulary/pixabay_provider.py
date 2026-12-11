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
RESULTS = 24                          # imágenes que se piden a Pixabay (acepta de 3 a 200)
KEEP_RESULTS = 8                      # las mejores, ya ordenadas, que se entregan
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


# Palabras que no ayudan a decidir si una imagen es del tema
_FILLER = frozenset({"a", "an", "the", "of", "in", "on", "at", "to", "and", "or", "for"})


def _stem(word):
    """La palabra sin su plural sencillo («nurses» -> «nurse»)."""
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def relevance(candidate, query):
    """Cuánto se parece una imagen a lo que se buscó, mirando sus etiquetas.

    Pixabay ordena sus resultados por popularidad, no por parecido, y la
    primera imagen puede ser muy popular pero de otro tema. Las etiquetas de
    cada imagen vienen de la mas a la menos importante: una palabra de la
    busqueda que sale entre las primeras etiquetas indica que la foto trata
    de eso. Cada palabra que aparece suma 1 mas un extra que baja con la
    posicion de la etiqueta; si falta alguna, la imagen no suma por ella."""
    tokens = [_stem(t) for t in query.lower().split() if t not in _FILLER]
    tags = [t.strip().lower() for t in candidate.tags.split(",") if t.strip()]
    if not tokens or not tags:
        return 0.0
    tag_words = [[_stem(w) for w in tag.split()] for tag in tags]
    score = 0.0
    for token in tokens:
        best = None
        for position, words in enumerate(tag_words):
            if token in words:
                best = position
                break
        if best is not None:
            score += 1.0 + 1.0 / (1 + best)
    phrase = " ".join(tokens)
    if len(tokens) > 1 and any(" ".join(words) == phrase for words in tag_words):
        score += 1.0
    return score


def rank_candidates(candidates, query):
    """Las imagenes de la mas a la menos parecida a la busqueda. Con igual
    parecido se conserva el orden de Pixabay (la mas popular primero)."""
    scored = [(-relevance(c, query), i, c) for i, c in enumerate(candidates)]
    scored.sort(key=lambda item: (item[0], item[1]))
    return [c for _, _, c in scored]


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
        keep=KEEP_RESULTS,
    ):
        self._key_provider = key_provider
        self._cache_folder = Path(cache_folder)
        self._opener = opener if opener is not None else urllib.request.urlopen
        self._clock = clock
        self._results = results
        self._keep = keep

    def search(self, word, meaning=""):
        """Devuelve la lista de candidatos (puede estar vacía) o lanza
        ImageSearchError. Es una llamada lenta: la interfaz debe hacerla en un
        hilo aparte."""
        query = clean_query(word, meaning)
        if not query:
            raise ImageSearchError("Escribe una palabra para buscar.")

        cached = self._read_cache(query)
        if cached is not None:
            return self._best(parse_hits(cached), query)

        key = (self._key_provider() or "").strip()
        if not key:
            raise ImageSearchError(
                "Falta la clave de Pixabay. Pégala en el panel de vocabulario."
            )
        data = self._fetch(build_url(key, query, self._results))
        candidates = parse_hits(data)  # se valida antes de guardar la respuesta
        self._write_cache(query, data)
        return self._best(candidates, query)

    def _best(self, candidates, query):
        return rank_candidates(candidates, query)[: self._keep]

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
        # la cantidad pedida forma parte de la clave: una respuesta guardada de
        # 6 imágenes no sirve para una búsqueda de 24
        digest = hashlib.sha1(
            f"{query}|{self._results}".encode("utf-8")
        ).hexdigest()[:24]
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