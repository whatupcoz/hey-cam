"""Borde neón suave que comparten la insignia de Hey Cam y la tarjeta de ayuda
rápida: mientras la ayuda aparece, los dos brillan igual; después vuelven a su
borde normal (el teal fino de los demás avisos)."""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from interface import theme

NEON = QColor("#19D3E3")      # el cian de la ayuda
CORE = QColor("#A6F6FB")      # filo claro en el centro del trazo
GLOW_LAYERS = ((14, 8), (11, 13), (8, 20), (5, 30))   # (ancho, opacidad)
CORE_ALPHA = 150
MAX_OUTSIDE = 7               # lo que sobresale el resplandor (cabe en el margen)


def _mix(a, b, t):
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
    )


def border_color(level):
    """Del teal normal (nivel 0) al cian neón (nivel 1)."""
    return _mix(theme.color(theme.TEAL), NEON, max(0.0, min(1.0, level)))


def paint_neon(painter, rect, radius, level, width=2.0):
    """Dibuja el borde sobre el panel ya pintado. `rect` es el recorrido del
    trazo; `level` va de 0 (borde normal, sin brillo) a 1 (neón)."""
    level = max(0.0, min(1.0, level))
    painter.save()
    painter.setBrush(Qt.NoBrush)
    if level > 0:
        for layer_width, alpha in GLOW_LAYERS:
            color = QColor(NEON)
            color.setAlpha(round(alpha * level))
            painter.setPen(QPen(color, layer_width))
            painter.drawRoundedRect(rect, radius, radius)
    painter.setPen(QPen(border_color(level), width + 0.6 * level))
    painter.drawRoundedRect(rect, radius, radius)
    if level > 0:
        core = QColor(CORE)
        core.setAlpha(round(CORE_ALPHA * level))
        painter.setPen(QPen(core, 1.1))
        painter.drawRoundedRect(rect, radius, radius)
    painter.restore()


class NeonHalo(QWidget):
    """Marco transparente que se dibuja encima del borde de un widget que no
    tiene margen para el resplandor (la franja del leaderboard). Deja pasar los
    clics. Se ve solo mientras el neón está encendido."""

    PAD = 10   # espacio alrededor del widget, a tamaño de diseño

    def __init__(self):
        super().__init__()
        self._level = 0.0
        self._scale = 1.0
        self._box = (0.0, 0.0)
        self._radius = None   # None: píldora (la mitad del alto)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Neon")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )

    def set_neon(self, level, rect=None, scale=1.0, radius=None):
        """`rect` es el (x, y, ancho, alto) del widget en pantalla y `scale` el
        tamaño de la pantalla del aula (1.0 = diseño)."""
        if level <= 0 or rect is None:
            self._level = 0.0
            self.hide()
            return
        x, y, w, h = rect
        pad = round(self.PAD * scale)
        self._level = level
        self._scale = scale
        self._box = (w / scale, h / scale)
        self._radius = radius
        self.setGeometry(x - pad, y - pad, w + 2 * pad, h + 2 * pad)
        if not self.isVisible():
            self.show()
            self.raise_()
        self.update()

    def paintEvent(self, event):
        if self._level <= 0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(self._scale, self._scale)
        w, h = self._box
        half = theme.BORDER_WIDTH / 2
        box = QRectF(self.PAD + half, self.PAD + half, w - 2 * half, h - 2 * half)
        radius = h / 2 if self._radius is None else self._radius
        paint_neon(painter, box, radius, self._level, theme.BORDER_WIDTH)
