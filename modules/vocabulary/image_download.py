import urllib.error
import urllib.parse
import urllib.request

ALLOWED_HOST = "pixabay.com"
MAX_IMAGE_BYTES = 12_000_000     # una imagen de 1280 px pesa mucho menos
MAX_PREVIEW_BYTES = 1_000_000    # las miniaturas son diminutas
TIMEOUT_SECONDS = 15


class DownloadError(Exception):
    """No se pudo descargar la imagen; el mensaje es para el profesor."""


def is_allowed_url(url):
    """Solo se descargan imágenes de Pixabay, y por https."""
    try:
        parsed = urllib.parse.urlparse(str(url))
        host = (parsed.hostname or "").lower()
    except ValueError:
        return False
    if parsed.scheme != "https":
        return False
    return host == ALLOWED_HOST or host.endswith("." + ALLOWED_HOST)


def detect_extension(data):
    """El tipo de imagen según sus primeros bytes, o None si no es una imagen
    conocida."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def download_image(
    url, opener=None, max_bytes=MAX_IMAGE_BYTES, timeout=TIMEOUT_SECONDS
):
    """Descarga una imagen y devuelve (bytes, extensión). Es una llamada
    lenta: la interfaz debe hacerla en un hilo aparte."""
    if not is_allowed_url(url):
        raise DownloadError("La dirección de la imagen no es de Pixabay.")
    opener = opener if opener is not None else urllib.request.urlopen
    request = urllib.request.Request(url, headers={"User-Agent": "HeyCam/1.0"})
    try:
        with opener(request, timeout=timeout) as response:
            final_url = response.geturl() if hasattr(response, "geturl") else url
            if not is_allowed_url(final_url):
                raise DownloadError(
                    "La imagen se movió a otro sitio y no se descargó."
                )
            data = response.read(max_bytes + 1)
    except DownloadError:
        raise
    except urllib.error.HTTPError as error:
        raise DownloadError(f"Pixabay no entregó la imagen ({error.code}).") from None
    except (urllib.error.URLError, OSError, TimeoutError):
        raise DownloadError("No hay conexión con Pixabay.") from None

    if len(data) > max_bytes:
        raise DownloadError("La imagen es demasiado grande.")
    extension = detect_extension(data)
    if extension is None:
        raise DownloadError("Lo que se descargó no es una imagen válida.")
    return data, extension