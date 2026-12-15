"""Texto que se achica solo para caber en su espacio (nombres de grupo largos).

Primero baja el tamano de letra hasta un minimo y, si aun asi no cabe, corta
con "..." (el texto completo queda en el globo de ayuda).
"""

from PySide6.QtGui import QFont, QFontMetrics
from PySide6.QtWidgets import QLabel, QSizePolicy


def fit_text(font, text, width, max_px, min_px, bold=False):
    """(tamano en pixeles, texto) para que `text` quepa en `width`."""
    probe = QFont(font)
    probe.setBold(bold)
    size = max_px
    while size >= min_px:
        probe.setPixelSize(size)
        if QFontMetrics(probe).horizontalAdvance(text) <= width:
            return size, text
        size -= 1
    probe.setPixelSize(min_px)
    elided = QFontMetrics(probe).elidedText(text, 3, width)  # 3 = ElideRight
    return min_px, elided


class FitLabel(QLabel):
    def __init__(self, text="", max_px=16, min_px=11, bold=True):
        super().__init__()
        self._full = ""
        self._max = max_px
        self._min = min_px
        self._bold = bold
        # El ancho lo pone el diseno, no el texto: asi puede achicarse
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self.set_full_text(text)

    def set_full_text(self, text):
        self._full = text
        self._refit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refit()

    def _refit(self):
        width = max(self.width() - 2, 0)
        if width <= 8:                      # aun sin tamano: se ajusta al mostrarse
            super().setText(self._full)
            return
        size, shown = fit_text(self.font(), self._full, width, self._max, self._min, self._bold)
        self.setStyleSheet(f"font-size: {size}px;")
        super().setText(shown)
        self.setToolTip(self._full if shown != self._full else "")
