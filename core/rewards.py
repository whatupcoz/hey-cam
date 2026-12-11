"""Los premios del Reward time: nombre, precio en tickets e imagen.

Logica pura, sin pantalla. La lista de premios vive en la base del
seguimiento (TrackerStore); las imagenes se copian a una carpeta propia de
Hey Cam (junto a settings.json) para que sigan ahi aunque el docente mueva o
borre el archivo original.
"""

import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from core.settings import default_settings_path

MIN_PRICE = 1
MAX_PRICE = 999
MAX_NAME_LENGTH = 40
MIN_QUANTITY = 0
MAX_QUANTITY = 999
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
MAX_IMAGE_BYTES = 8 * 1024 * 1024   # una foto normal cabe de sobra


class RewardError(Exception):
    """Un premio o una imagen que no se pueden guardar (texto para el docente)."""


@dataclass(frozen=True)
class Reward:
    id: int
    name: str
    price: int      # en tickets
    image: str      # nombre del archivo en la carpeta de imagenes; "" si no tiene
    quantity: int | None = None   # cuantos quedan; None = sin limite (premios no fisicos)


def clean_name(text):
    return " ".join(str(text).split())[:MAX_NAME_LENGTH]


def clean_price(value):
    """El precio como entero entre 1 y 999. Lanza RewardError si no sirve."""
    try:
        price = int(value)
    except (TypeError, ValueError):
        raise RewardError("El precio debe ser un número de tickets.") from None
    if not MIN_PRICE <= price <= MAX_PRICE:
        raise RewardError(
            f"El precio debe estar entre {MIN_PRICE} y {MAX_PRICE} tickets."
        )
    return price


def clean_quantity(value):
    """La cantidad disponible: None (sin limite) o un entero de 0 a 999."""
    if value is None:
        return None
    try:
        quantity = int(value)
    except (TypeError, ValueError):
        raise RewardError("La cantidad debe ser un número.") from None
    if not MIN_QUANTITY <= quantity <= MAX_QUANTITY:
        raise RewardError(
            f"La cantidad debe estar entre {MIN_QUANTITY} y {MAX_QUANTITY}."
        )
    return quantity


def quantity_text(quantity):
    """Texto corto de lo que queda de un premio (para la tarjeta)."""
    if quantity is None:
        return "Unlimited"
    if quantity == 0:
        return "Out of stock"
    return f"{quantity} left"


def price_text(price):
    return f"{price} ticket" if price == 1 else f"{price} tickets"


def default_images_folder():
    return default_settings_path().parent / "rewards"


def image_path(folder, name):
    """La ruta de la imagen de un premio, o None si no tiene o ya no existe."""
    if not name:
        return None
    path = Path(folder) / name
    return path if path.is_file() else None


def import_image(source, folder):
    """Copia la imagen elegida a la carpeta de premios y devuelve su nombre nuevo."""
    source = Path(source)
    extension = source.suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        raise RewardError("Elige una imagen PNG, JPG, WEBP, BMP o GIF.")
    try:
        size = source.stat().st_size
    except OSError:
        raise RewardError("No se pudo abrir esa imagen.") from None
    if size > MAX_IMAGE_BYTES:
        raise RewardError("La imagen pesa demasiado (máximo 8 MB).")
    name = f"reward_{uuid.uuid4().hex[:10]}{extension}"
    try:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, folder / name)
    except OSError as error:
        raise RewardError(f"No se pudo copiar la imagen: {error}") from error
    return name


def remove_image(folder, name):
    """Borra el archivo de una imagen que ya no se usa (si no esta, no pasa nada)."""
    if not name:
        return
    try:
        (Path(folder) / name).unlink()
    except OSError:
        pass
