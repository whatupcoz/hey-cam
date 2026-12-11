"""Estilo visual comun de Hey Cam.

Un solo lugar para colores, tipografia, radios y pequenos ayudantes de
dibujo. Las ventanas nuevas (pildora, barra de Class Flow, temporizador
central) lo usan para verse como una sola familia.

Los colores base vienen de la paleta del dashboard. Los acentos
(dorado, verde, teal brillante) se usan solo sobre fondo navy.
"""

from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QFont, QPainter, QPen

# --- Paleta base (igual que dashboard.py) ---
CREAM = "#FAF6EC"
NAVY = "#12263A"
NAVY_HOVER = "#2A4A66"
TEAL = "#1F8A8A"
TEAL_HOVER = "#187272"
BEIGE = "#E4DDCB"
BEIGE_HOVER = "#D6CDB6"
RED = "#C0392B"
CORAL = "#FF6B5E"
TEAL_DISABLED = "#8FB9B9"
GRAY_DISABLED = "#9A9484"
WARNING_TEXT = "#7A3E00"
WARNING_BG = "#FFE9C7"

# --- Acentos para ventanas sobre fondo navy ---
TEAL_BRIGHT = "#1FC8B4"   # progreso actual (7.3:1 sobre navy)
GOLD = "#F5B82E"          # advertencias y tiempo bajo (8.6:1)
GREEN = "#19C39B"         # etapa completada (6.8:1)
MUTED = "#B8C4D0"         # texto secundario (8.7:1)
PENDING = "#5B6B7A"       # SOLO segmentos pendientes, nunca texto (2.8:1)

# --- Tarjetas oscuras del panel del profesor (sobre el navy de la pagina) ---
PANEL_CARD = "#17304A"    # la tarjeta, un poco mas clara que la pagina
PANEL_LINE = "#2A4A66"    # bordes y fondo de los botones secundarios
PANEL_FIELD = "#0F2133"   # campos donde se escribe
OFF_TEXT = "#9AAAB8"     # freeze en 0 (legible sin competir con los activos)
PANEL_OFF = "#7F90A0"     # iconos apagados

# --- Forma y tamano ---
RADIUS_CARD = 18
RADIUS_PILL = 16
RADIUS_BAR = 12
BORDER_WIDTH = 2

# --- Atenuado cuando no se usa ---
OPACITY_ACTIVE = 1.0
OPACITY_IDLE = 0.35

# --- Tipografia ---
FONT_FAMILY = "Segoe UI"


def color(value, alpha=1.0):
    """QColor desde un hex, con opacidad de 0.0 a 1.0."""
    c = QColor(value)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def font(point_size, bold=False):
    """Fuente comun de Hey Cam."""
    f = QFont(FONT_FAMILY, point_size)
    f.setBold(bold)
    return f


def paint_card(painter, rect, radius=RADIUS_CARD, fill=NAVY,
               border=TEAL, alpha=1.0):
    """Dibuja un panel navy redondeado con borde teal.

    `rect` es un QRectF o QRect. Es la base de la tarjeta de
    vocabulario, el temporizador central y la barra de Class Flow.
    """
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    half = BORDER_WIDTH / 2
    box = QRectF(rect).adjusted(half, half, -half, -half)
    painter.setBrush(color(fill, alpha))
    painter.setPen(QPen(color(border, alpha), BORDER_WIDTH))
    painter.drawRoundedRect(box, radius, radius)
    painter.restore()


def paint_dot(painter, center, radius, fill, alpha=1.0):
    """Circulo pequeno (punto de estado de voz, marcador)."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(color(fill, alpha))
    painter.setPen(QPen(color(fill, 0.0), 0))
    painter.drawEllipse(center, radius, radius)
    painter.restore()