"""Insignia de Hey Cam para la pantalla de los estudiantes: la identidad
(nombre) y el estado de la voz (Listening / Not listening).

Es lo único permanente que ven los estudiantes arriba a la izquierda.
Sin marco, siempre encima y sin tomar nunca el teclado, como las otras
ventanas pintadas de Hey Cam. Un clic avisa con `on_click`; se puede
arrastrar. Solo dibuja: no contiene lógica de la voz.
"""

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QPainter
from PySide6.QtWidgets import QWidget

from interface import icons, theme
from interface.screens import classroom_screen

CARD_W = 214
CARD_H = 56
MARGIN = 8             # espacio alrededor, para que la sombra no se corte
EDGE_MARGIN = 8        # pegada a la esquina de la pantalla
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
        self.resize(CARD_W + 2 * MARGIN, CARD_H + 2 * MARGIN)

    # ---------- uso desde afuera ----------

    def set_listening(self, listening):
        if listening != self._listening:
            self._listening = listening
            self.update()

    def reposition(self):
        """Arriba a la izquierda de la pantalla del aula."""
        area = classroom_screen().availableGeometry()
        self.move(
            area.x() + EDGE_MARGIN - MARGIN,
            area.y() + EDGE_MARGIN - MARGIN,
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
        hover = self._card().contains(event.position())
        if hover != self._hover:
            self._hover = hover
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press is not None:
            self._press = None
            if self._card().contains(event.position()):
                if self.on_click is not None:
                    self.on_click()
        super().mouseReleaseEvent(event)

    # ---------- dibujo ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        box = self._card()
        theme.paint_card(
            painter, box, radius=theme.RADIUS_CARD,
            fill=theme.NAVY_HOVER if self._hover else theme.NAVY, alpha=0.96,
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