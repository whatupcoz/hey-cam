"""Zonas compartidas de la pantalla del aula (sin Qt, para poder probarlo).

Todo se mide contra el área útil de la pantalla del aula, dada como
(izquierda, arriba, ancho, alto), igual que core/placement.py.

La pantalla tiene una BANDA DE ARRIBA con lo que siempre debe verse: la
insignia y el timer a la izquierda, la franja de tickets al centro y el widget
de vocabulario a la derecha. Las ventanas grandes (leaderboard, grupos, opciones
de palabras) empiezan DEBAJO de esa banda, así que no tapan nada, y si la
pantalla es baja se achican en lugar de salirse.
"""

from core.placement import SCREEN_MARGIN, top_center, top_right

# Medidas de lo que vive en la banda de arriba. Los valores reales están en
# interface/hey_cam_badge.py (CARD_W) y interface/vocabulary_display.py
# (AMBIENT_SIZE); tests/test_layout.py comprueba que sigan siendo iguales.
BADGE_WIDTH = 214
AMBIENT_WIDTH = 560      # widget de vocabulario con definición y ejemplo
AMBIENT_HEIGHT = 150

GAP = 12                 # espacio mínimo entre dos cosas de la banda
BAND_GAP = 10            # espacio entre la banda y las ventanas grandes
TOP_BAND = SCREEN_MARGIN + AMBIENT_HEIGHT + BAND_GAP   # 172 px
BOTTOM_RESERVE = 24      # espacio libre abajo


def top_band(scale=1.0):
    """Alto de la banda de arriba (px) a la escala dada (1.0 = 1920x1080)."""
    return round(SCREEN_MARGIN + AMBIENT_HEIGHT * scale + BAND_GAP)


def main_area(area, scale=1.0):
    """El área que queda debajo de la banda de arriba y encima del margen de
    abajo, como (izquierda, arriba, ancho, alto)."""
    left, top, width, height = area
    band = top_band(scale)
    return left, top + band, width, max(0, height - band - BOTTOM_RESERVE)


def fit_in_main(area, width, height, top_aligned=False, scale=1.0):
    """(x, y, ancho, alto) de una ventana de tamaño deseado `width` x `height`,
    centrada en horizontal y ENTERA debajo de la banda de arriba (que depende de
    `scale`). Si no cabe, se achica. Por defecto se centra en vertical (sin subir
    de la banda); con top_aligned=True se pega justo debajo de la banda."""
    left, top, area_width, area_height = area
    main_top = top + top_band(scale)
    bottom = top + area_height - BOTTOM_RESERVE
    width = max(1, min(width, area_width - 2 * SCREEN_MARGIN))
    height = max(1, min(height, bottom - main_top))
    x = left + (area_width - width) // 2
    if top_aligned:
        y = main_top
    else:
        y = max(top + (area_height - height) // 2, main_top)
    y = min(y, bottom - height)
    return x, y, width, height


def strip_position(area, strip_width, scale=1.0):
    """(x, y) de la franja de tickets: arriba al centro, pero si en una pantalla
    angosta chocaría con el widget de vocabulario se corre hacia la izquierda
    hasta dejarle espacio, sin pasar sobre la insignia. `scale` es la escala de
    la pantalla (core/scale.py): con ella la insignia, la franja y el widget de
    vocabulario se achican y en pantallas pequeñas caben los tres."""
    left = area[0]
    x, y = top_center(area, strip_width)
    vocab_left, _ = top_right(area, round(AMBIENT_WIDTH * scale))
    clear = vocab_left - GAP - strip_width
    if x > clear:
        x = max(clear, left + SCREEN_MARGIN + round(BADGE_WIDTH * scale) + GAP)
    return x, y


# Lo que el sistema le agrega a una ventana normal por fuera de su contenido:
# la barra de título (arriba) y los bordes. Una ventana de 660 de alto ocupa en
# realidad unos 700 en la pantalla.
PANEL_FRAME_W = 16
PANEL_FRAME_H = 48
PANEL_CLEARANCE = 24     # espacio libre mínimo debajo del panel
STRIP_HEIGHT = 48        # alto de la franja de tickets (interface/tracker_window.py)


def strip_band(scale=1.0):
    """Alto (px) que ocupa arriba la franja de tickets, con su margen."""
    return round(SCREEN_MARGIN + STRIP_HEIGHT * scale + BAND_GAP)


def panel_rect(area, size, top_reserve=0):
    """(x, y, ancho, alto) del panel del profesor: del tamaño `size` si cabe en
    el área útil de la pantalla (sin barra de tareas) o más chico si no, siempre
    ENTERO dentro de ella (contando la barra de título y los bordes) y centrado.
    (x, y) es la esquina de la ventana con su marco, como lo usa move()."""
    left, top, area_width, area_height = area
    # top_reserve: espacio de arriba que el panel no debe tapar (la franja)
    top += top_reserve
    area_height = max(0, area_height - top_reserve)
    width = max(1, min(size[0], area_width - PANEL_FRAME_W - 2 * SCREEN_MARGIN))
    height = max(1, min(size[1], area_height - PANEL_FRAME_H - PANEL_CLEARANCE))
    x = left + max(0, (area_width - (width + PANEL_FRAME_W)) // 2)
    y = top + max(0, (area_height - (height + PANEL_FRAME_H)) // 2)
    return x, y, width, height
