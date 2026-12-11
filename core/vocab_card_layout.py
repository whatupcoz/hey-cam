"""Donde va cada parte de la tarjeta grande de vocabulario (sin Qt).

Lienzo de diseno: 1000 x 790. Con dos filas (Definition y Example) la imagen es
grande; con tres (se agrega Title) la imagen se achica un poco para que todo
quepa sin apretar la tarjeta.
"""

from dataclasses import dataclass

CARD_W, CARD_H = 1000.0, 790.0
MARGIN = 24.0          # borde de la tarjeta a la imagen y a las filas
BOTTOM_MARGIN = 28.0   # lo que se deja libre abajo


@dataclass(frozen=True)
class CardLayout:
    image_height: float
    word_top: float
    word_height: float
    rows_top: float
    row_height: float
    row_step: float


def card_layout(rows):
    """El reparto para 0 a 3 filas de texto."""
    rows = max(0, min(3, int(rows)))
    if rows <= 2:
        return CardLayout(450.0, 478.0, 88.0, 576.0, 88.0, 98.0)
    return CardLayout(352.0, 380.0, 80.0, 468.0, 82.0, 92.0)


def last_row_bottom(layout, rows):
    """Donde termina la ultima fila."""
    rows = max(0, min(3, int(rows)))
    if rows == 0:
        return layout.word_top + layout.word_height
    return layout.rows_top + (rows - 1) * layout.row_step + layout.row_height
