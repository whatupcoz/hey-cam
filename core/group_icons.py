"""Medidas de los iconos de las cajas de los grupos (sin Qt, para poder probarlas).

Los iconos son de Lucide (assets/icons): "user" junto a cada nombre y "users"
(un grupo) en las cajas vacías. Aquí solo están los tamaños.
"""

NAME_ICON_SCALE = 0.85   # tamaño del icono, relativo al tamaño de la letra
NAME_ICON_GAP = 0.35     # espacio entre el icono y el nombre, relativo a la letra
MIN_ICON = 8             # el icono más pequeño permitido (píxeles)


def name_icon_size(font_px):
    """Lado (en píxeles) del icono de persona junto a un nombre."""
    return max(MIN_ICON, round(font_px * NAME_ICON_SCALE))


def name_indent(font_px):
    """Cuánto se corre el nombre a la derecha para dejar lugar al icono."""
    return name_icon_size(font_px) + max(4, round(font_px * NAME_ICON_GAP))


def group_icon_size(available_width, available_height):
    """Lado del icono de grupo que cabe en el espacio libre de una caja vacía.
    0 si no hay espacio suficiente."""
    size = min(available_width * 0.5, available_height * 0.75)
    return int(size) if size >= 3 * MIN_ICON else 0
