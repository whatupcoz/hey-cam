import re
from functools import lru_cache

from core.paths import app_dir

# Los iconos son archivos .svg de Lucide en assets/icons. Aquí solo se lee y
# se tiñe el texto del SVG: no depende de Qt, así que se puede probar sola.
NAME_PATTERN = re.compile(r"^[a-z0-9-]+$")
COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")


class IconError(Exception):
    """No se pudo encontrar o leer un icono."""


def icon_path(name):
    """Ruta del archivo .svg de un icono (funciona también empaquetada)."""
    if not NAME_PATTERN.match(name):
        raise ValueError(f"Nombre de icono no válido: {name!r}")
    return app_dir() / "assets" / "icons" / f"{name}.svg"


@lru_cache(maxsize=None)
def load_svg(name):
    """Lee el texto de un icono. Se lee una sola vez y queda en memoria."""
    path = icon_path(name)
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise IconError(f"No se pudo leer el icono '{name}': {error}") from error


def tint_svg(svg_text, color):
    """Cambia el color del icono. 'color' debe ser un hexadecimal como #1F8A8A."""
    if not COLOR_PATTERN.match(color):
        raise ValueError(f"Color no válido: {color!r}")
    return svg_text.replace("currentColor", color)


def colored_svg(name, color):
    """Texto del icono ya teñido con el color pedido."""
    return tint_svg(load_svg(name), color)