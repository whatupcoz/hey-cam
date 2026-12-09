"""Insignia de Hey Cam para la pantalla de los estudiantes: la identidad
(nombre) y el estado de la voz (Listening / Not listening).

Es lo único permanente que ven los estudiantes arriba a la izquierda.
Sin marco, siempre encima y sin tomar nunca el teclado, como las otras
ventanas pintadas de Hey Cam. Un clic avisa con `on_click`; se puede
arrastrar. Solo dibuja: no contiene lógica de la voz.
"""

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QWidget

from core.placement import SCREEN_MARGIN
from interface import icons, theme
from interface.neon import paint_neon
from interface.screens import classroom_scale, classroom_screen

CARD_W = 214
CARD_H = 56
MARGIN = 8             # espacio alrededor, para que la sombra no se corte
PAD = 14
ICON_PX = 24
ICON_GAP = 12
DRAG_PX = 6
TITLE_PX = 17
STATUS_PX = 13

LEFT_FLAGS = (
    Qt.AlignLeft.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
)


def _font(pixel_size, bold=False):
    font = QFont(theme.FONT_FAMILY)
    font.setPixelSize(int(pixel_size))
    font.setBold(bold)
    return font


class HeyCamBadge(QWidget):
    def __init__(self):
        super().__init__()
        self.on_click = None   # funcion(): se llama al hacer clic
        self._listening = False
        self._hover = False
        self._press = None     # posicion global al apretar
        self._neon = 0.0       # brillo neón mientras aparece la ayuda (0 a 1)

        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Badge")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self._scale = 1.0
        self._apply_scale(1.0)

    # ---------- uso desde afuera ----------

    def set_listening(self, listening):
        if listening != self._listening:
            self._listening = listening
            self.update()

    def _apply_scale(self, scale):
        """Tamaño según la pantalla del aula (1.0 = 1920x1080): se dibuja a
        tamaño de diseño y se agranda o se encoge con la escala."""
        self._scale = scale
        self.resize(
            round((CARD_W + 2 * MARGIN) * scale),
            round((CARD_H + 2 * MARGIN) * scale),
        )

    def _design_point(self, event):
        """Posición del mouse en medidas de diseño (sin la escala)."""
        point = event.position()
        return QPointF(point.x() / self._scale, point.y() / self._scale)

    def reposition(self):
        """Arriba a la izquierda de la pantalla del aula, al tamaño que le toca."""
        self._apply_scale(classroom_scale())
        area = classroom_screen().availableGeometry()
        shadow = round(MARGIN * self._scale)
        self.move(
            area.x() + SCREEN_MARGIN - shadow,
            area.y() + SCREEN_MARGIN - shadow,
        )

    # ---------- mouse ----------

    def _card(self):
        return QRectF(MARGIN, MARGIN, CARD_W, CARD_H)

    def enterEvent(self, event):
        self.setCursor(Qt.PointingHandCursor)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._hover:
            self._hover = False
            self.update()
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = event.globalPosition()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is not None and event.buttons() & Qt.LeftButton:
            moved = event.globalPosition() - self._press
            if abs(moved.x()) > DRAG_PX or abs(moved.y()) > DRAG_PX:
                self._press = None  # ya no es un clic: es un arrastre
                self.windowHandle().startSystemMove()
            return
        hover = self._card().contains(self._design_point(event))
        if hover != self._hover:
            self._hover = hover
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press is not None:
            self._press = None
            if self._card().contains(self._design_point(event)):
                if self.on_click is not None:
                    self.on_click()
        super().mouseReleaseEvent(event)

    def set_neon(self, level):
        """Brillo neón (0 a 1) que comparte con la tarjeta de ayuda rápida."""
        level = max(0.0, min(1.0, level))
        if level != self._neon:
            self._neon = level
            self.update()

    # ---------- dibujo ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.scale(self._scale, self._scale)  # se dibuja a tamaño de diseño

        box = self._card()
        theme.paint_card(
            painter, box, radius=theme.RADIUS_CARD,
            fill=theme.NAVY_HOVER if self._hover else theme.NAVY, alpha=0.96,
        )

        if self._neon > 0:
            half = theme.BORDER_WIDTH / 2
            paint_neon(
                painter, box.adjusted(half, half, -half, -half),
                theme.RADIUS_CARD, self._neon, theme.BORDER_WIDTH,
            )

        icon_color = theme.GREEN if self._listening else theme.MUTED
        icon_box = QRectF(
            box.x() + PAD, box.center().y() - ICON_PX / 2, ICON_PX, ICON_PX
        )
        icons.paint_icon(painter, icon_box, "audio-lines", icon_color)

        left = icon_box.right() + ICON_GAP
        width = box.right() - left - PAD
        half = box.height() / 2
        title_box = QRectF(left, box.y() + 6, width, half - 4)
        status_box = QRectF(left, box.y() + half - 2, width, half - 4)

        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(_font(TITLE_PX, bold=True))
        painter.drawText(title_box, LEFT_FLAGS, "Hey Cam")

        painter.setPen(theme.color(icon_color))
        painter.setFont(_font(STATUS_PX))
        status = "Listening" if self._listening else "Not listening"
        painter.drawText(status_box, LEFT_FLAGS, status)
