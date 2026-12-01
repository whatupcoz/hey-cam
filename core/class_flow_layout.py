"""Geometria de la barra de Class Flow, sin Qt.

Pieza pura: calcula donde va cada cosa (icono, segmentos, texto, botones),
el tamano y la posicion de la barra, y que toco un clic. La ventana solo
convierte estos `Rect` a QRectF y dibuja.
"""

from dataclasses import dataclass

# --- medidas de diseno (pixeles) ---
BAR_HEIGHT = 64
PAD = 14
ICON = 40
BUTTON = 40
BUTTON_GAP = 8
TEXT_WIDTH = 250
GAP_AROUND = 14
SEGMENT_HEIGHT = 12
SEGMENT_GAP = 4
HIT_SLOP = 4

MIN_WIDTH = 700
MAX_WIDTH = 1100
WIDTH_RATIO = 0.7
SCREEN_MARGIN = 20
BOTTOM_MARGIN = 28

PAUSE = "pause"
SKIP = "skip"


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def left(self):
        return self.x

    @property
    def top(self):
        return self.y

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h

    def contains(self, px, py):
        return self.left <= px <= self.right and self.top <= py <= self.bottom

    def grown(self, amount):
        return Rect(self.x - amount, self.y - amount,
                    self.w + 2 * amount, self.h + 2 * amount)


@dataclass(frozen=True)
class BarLayout:
    bar: Rect
    icon: Rect
    segments: Rect
    text: Rect
    pause: Rect
    skip: Rect


def bar_size(area_width):
    """(ancho, alto) de la barra para una pantalla de ese ancho."""
    width = min(max(area_width * WIDTH_RATIO, MIN_WIDTH), MAX_WIDTH)
    width = min(width, area_width - 2 * SCREEN_MARGIN)
    return int(max(width, 1)), BAR_HEIGHT


def bar_position(area_x, area_y, area_w, area_h, size):
    """Esquina de arriba a la izquierda: centrada abajo en la pantalla."""
    width, height = size
    x = area_x + (area_w - width) // 2
    y = area_y + area_h - height - BOTTOM_MARGIN
    return int(x), int(y)


def compute_layout(width):
    """Donde va cada cosa dentro de una barra de ese ancho."""
    height = BAR_HEIGHT
    button_y = (height - BUTTON) / 2
    skip = Rect(width - PAD - BUTTON, button_y, BUTTON, BUTTON)
    pause = Rect(skip.x - BUTTON_GAP - BUTTON, button_y, BUTTON, BUTTON)
    text = Rect(pause.x - GAP_AROUND - TEXT_WIDTH, 0, TEXT_WIDTH, height)
    icon = Rect(PAD, (height - ICON) / 2, ICON, ICON)
    seg_x = icon.right + GAP_AROUND
    seg_w = max(0.0, text.x - GAP_AROUND - seg_x)
    segments = Rect(seg_x, (height - SEGMENT_HEIGHT) / 2, seg_w,
                    SEGMENT_HEIGHT)
    return BarLayout(Rect(0, 0, width, height), icon, segments, text,
                     pause, skip)


def segment_rects(area, weights):
    """Un Rect por etapa, de ancho proporcional a su peso."""
    count = len(weights)
    if count == 0:
        return []
    clean = [max(0, w) for w in weights]
    if sum(clean) <= 0:
        clean = [1] * count
    usable = max(0.0, area.w - SEGMENT_GAP * (count - 1))
    total = sum(clean)
    rects = []
    left = area.x
    for i, weight in enumerate(clean):
        if i == count - 1:
            width = max(0.0, area.right - left)
        else:
            width = usable * weight / total
        rects.append(Rect(left, area.y, width, area.h))
        left += width + SEGMENT_GAP
    return rects


def fill_rect(rect, fill):
    """La parte llena de un segmento (fill de 0.0 a 1.0)."""
    fill = max(0.0, min(1.0, fill))
    return Rect(rect.x, rect.y, rect.w * fill, rect.h)


def hit_test(layout, x, y):
    """'pause', 'skip' o '' segun donde se hizo clic."""
    if layout.pause.grown(HIT_SLOP).contains(x, y):
        return PAUSE
    if layout.skip.grown(HIT_SLOP).contains(x, y):
        return SKIP
    return ""