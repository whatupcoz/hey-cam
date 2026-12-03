"""Iconos SVG de Hey Cam (Lucide, en assets/icons).

Dos formas de usarlos:
- paint_icon(painter, rect, nombre, color): para las ventanas pintadas a mano.
- icon(nombre, color, size): un QIcon para los botones normales.

El color es un hexadecimal como theme.CREAM. Si el icono no existe, no se
dibuja nada y la ventana sigue funcionando.
"""

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from core.icon_source import IconError, colored_svg

_renderers = {}  # (nombre, color) -> QSvgRenderer o None
_pixmaps = {}    # (nombre, tamaño, color, escala) -> QPixmap


def _renderer(name, color):
    key = (name, color)
    if key not in _renderers:
        renderer = None
        try:
            svg = colored_svg(name, color)
        except (IconError, ValueError):
            svg = None
        if svg is not None:
            candidate = QSvgRenderer(QByteArray(svg.encode("utf-8")))
            if candidate.isValid():
                renderer = candidate
        _renderers[key] = renderer
    return _renderers[key]


def paint_icon(painter, rect, name, color):
    """Dibuja el icono dentro de 'rect'. Devuelve False si no se pudo."""
    renderer = _renderer(name, color)
    if renderer is None:
        return False
    renderer.render(painter, QRectF(rect))
    return True


def _device_ratio():
    screen = QGuiApplication.primaryScreen()
    return screen.devicePixelRatio() if screen is not None else 1.0


def pixmap(name, size, color):
    """Imagen cuadrada del icono, nítida también en pantallas de alta densidad."""
    ratio = _device_ratio()
    key = (name, size, color, ratio)
    cached = _pixmaps.get(key)
    if cached is not None:
        return cached
    side = max(1, round(size * ratio))
    image = QPixmap(side, side)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    paint_icon(painter, QRectF(0, 0, side, side), name, color)
    painter.end()
    image.setDevicePixelRatio(ratio)
    _pixmaps[key] = image
    return image


def icon(name, color, size=24):
    """QIcon para un botón (setIcon / setIconSize)."""
    return QIcon(pixmap(name, size, color))