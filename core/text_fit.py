"""Tamaño de letra de las cajas de los grupos (sin Qt, para poder probarlo).

La ventana mide el texto con la letra real y pasa aquí su función de medida;
este módulo solo decide el tamaño más grande con el que todo cabe.
"""

TITLE_SCALE = 1.15  # el título va un 15 % más grande que los nombres


def title_size(size):
    """Tamaño (en píxeles) del título cuando los nombres miden 'size'."""
    return int(size * TITLE_SCALE)


def line_spacing(size):
    """Espacio entre líneas cuando los nombres miden 'size'."""
    return max(2, size // 5)


def card_fits(title, names, size, inner_width, inner_height, measure):
    """True si una caja (título en negrita + nombres) cabe con este tamaño.

    measure(texto, tamaño_en_píxeles, negrita) devuelve (ancho, alto).
    """
    title_width, title_height = measure(title, title_size(size), True)
    if title_width > inner_width:
        return False
    total = title_height
    for name in names:
        width, height = measure(name, size, False)
        if width > inner_width:
            return False
        total += height + line_spacing(size)
    return total <= inner_height


def fit_text_size(cards, inner_width, inner_height, measure, limit, floor):
    """El tamaño de letra más grande (de 'limit' hacia 'floor') con el que
    TODAS las cajas caben.

    cards: lista de (título, lista de nombres). Si ni el tamaño más pequeño
    cabe, devuelve 'floor': el dibujo recorta con "…" como último recurso.
    """
    for size in range(limit, floor - 1, -1):
        if all(
            card_fits(title, names, size, inner_width, inner_height, measure)
            for title, names in cards
        ):
            return size
    return floor
