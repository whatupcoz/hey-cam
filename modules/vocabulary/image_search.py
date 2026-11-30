from dataclasses import dataclass

from modules.vocabulary.image_download import (
    MAX_PREVIEW_BYTES,
    DownloadError,
    download_image,
)
from modules.vocabulary.pixabay_provider import ImageSearchError

LICENSE_TEXT = "Pixabay Content License"


@dataclass(frozen=True)
class Preview:
    """Un candidato con su miniatura ya descargada."""

    candidate: object  # ImageCandidate
    data: bytes        # la miniatura (bytes de una imagen)


def search_with_previews(provider, word, meaning="", downloader=download_image):
    """Busca candidatos y descarga la miniatura de cada uno. Es una llamada
    lenta: la interfaz debe hacerla en un hilo aparte.

    Si una miniatura no se puede descargar, ese candidato se salta. Si no se
    pudo descargar ninguna, lanza ImageSearchError. Si la búsqueda no tiene
    resultados, devuelve una lista vacía.
    """
    candidates = provider.search(word, meaning)
    previews = []
    for candidate in candidates:
        try:
            data, _extension = downloader(
                candidate.preview_url, max_bytes=MAX_PREVIEW_BYTES
            )
        except DownloadError:
            continue
        previews.append(Preview(candidate, data))
    if candidates and not previews:
        raise ImageSearchError(
            "No se pudieron cargar las imágenes. Revisa tu conexión."
        )
    return previews


def fetch_image(candidate, downloader=download_image):
    """Descarga la imagen grande de un candidato. Devuelve (bytes, extensión).
    Lanza DownloadError si no se pudo."""
    return downloader(candidate.image_url)


def library_fields(candidate):
    """Los datos de la fuente de la imagen, listos para guardarlos en la
    biblioteca junto con la palabra."""
    return {
        "provider": candidate.provider,
        "image_ref": candidate.image_id,
        "author": candidate.author,
        "license_info": LICENSE_TEXT,
        "source_url": candidate.page_url,
    }