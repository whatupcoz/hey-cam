"""Dibuja la bombilla vectorial de la ayuda rápida (core/lightbulb_svg.py)."""

from PySide6.QtCore import QByteArray
from PySide6.QtSvg import QSvgRenderer

from core.lightbulb_svg import SVG

_renderer = None


def _get_renderer():
    global _renderer
    if _renderer is None:
        _renderer = QSvgRenderer(QByteArray(SVG.encode("utf-8")))
    return _renderer


def paint_lightbulb(painter, rect):
    """Dibuja la bombilla dentro de `rect`. Devuelve False si no se pudo (el
    que llama dibuja entonces la bombilla sencilla)."""
    renderer = _get_renderer()
    if not renderer.isValid():
        return False
    renderer.render(painter, rect)
    return True
