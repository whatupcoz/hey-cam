"""Barra de Class Flow pintada sobre la pantalla del aula.

Sin marco, siempre encima y sin tomar nunca el teclado (como las otras
ventanas pintadas de Hey Cam). Tiene botones de pausa y saltar, por eso
SI recibe clics, a diferencia de la tarjeta grande de vocabulario.
Se atenua cuando no se usa y vuelve al pasar el mouse o al cambiar de
etapa. Toda la geometria viene de core.class_flow_layout y los datos de
core.class_flow_view: aqui solo se dibuja.
"""

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QFont,
    QFontMetrics,
    QPainter,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

from core import class_flow_layout as lay
from interface import theme
from interface.screens import classroom_screen

IDLE_MS = 8000        # sin actividad, la barra se atenua
FADE_MS = 30          # paso de la animacion de atenuado
FADE_STEP = 0.1       # cuanto cambia la opacidad en cada paso
CORNER_RADIUS = 18
SEGMENT_RADIUS = 6
TEXT_PX = 22

TEXT_FLAGS = (
    Qt.AlignRight.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
)


def _font(pixel_size, bold=False):
    font = QFont(theme.FONT_FAMILY)
    font.setPixelSize(int(pixel_size))
    font.setBold(bold)
    return font


def _q(rect):
    """Un Rect de core.class_flow_layout como QRectF."""
    return QRectF(rect.x, rect.y, rect.w, rect.h)


class ClassFlowBar(QWidget):
    def __init__(self):
        super().__init__()
        self.on_pause = None   # funcion() al pulsar pausa o reanudar
        self.on_skip = None    # funcion() al pulsar saltar
        self._view = None
        self._layout = lay.compute_layout(lay.MIN_WIDTH)
        self._opacity = theme.OPACITY_ACTIVE
        self._target = theme.OPACITY_ACTIVE
        self._hover = ""       # "pause", "skip" o ""
        self._inside = False   # el mouse esta sobre la barra
        self._pinned = False   # la ayuda rapida la mantiene visible y sin atenuar
        self._preview = False  # lo que se ve es una barra de muestra

        self._idle_timer = QTimer(self)
        self._idle_timer.setSingleShot(True)
        self._idle_timer.setInterval(IDLE_MS)
        self._idle_timer.timeout.connect(self._go_idle)

        self._fade_timer = QTimer(self)
        self._fade_timer.setInterval(FADE_MS)
        self._fade_timer.timeout.connect(self._fade_tick)

        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Class Flow")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )

    # ---------- uso desde afuera ----------

    def set_view(self, view):
        """Muestra una BarView; None oculta la barra. Si es igual a la
        anterior no se repinta, asi que se puede llamar a cada rato."""
        if self._pinned:
            if view is None:
                return  # la ayuda la mantiene a la vista hasta que se cierre
            self._preview = False
        if view is None:
            self._idle_timer.stop()
            self._fade_timer.stop()
            self._view = None
            self.hide()
            return
        if view == self._view:
            return
        old = self._view
        self._view = view
        if not self.isVisible():
            self.reposition()
            self.show()
            self.raise_()
            self.wake()
        elif old is None or self._important_change(old, view):
            self.wake()
        self.update()

    def pin(self, sample):
        """La ayuda rápida de Class Flow la muestra, completa y sin atenuar,
        aunque no haya clase o esté oculta para los estudiantes. Si no hay una
        barra real que mostrar, se ve la de muestra `sample`."""
        self._pinned = True
        if self._view is None or not self.isVisible():
            if self._view is None:
                self._view = sample
                self._preview = True
            self.reposition()
            self.show()
            self.raise_()
        self.wake()
        self.update()

    def unpin(self):
        """Se cerró la ayuda: la barra vuelve a lo de siempre. Una barra de
        muestra se va; una real la oculta o deja el controlador."""
        self._pinned = False
        if self._preview:
            self._preview = False
            self.set_view(None)
        else:
            self._idle_timer.start()

    def wake(self):
        """Vuelve a mostrar la barra completa y reinicia la cuenta para
        atenuarla (voz, F8, mouse o cambio de etapa)."""
        self._target = theme.OPACITY_ACTIVE
        self._fade_timer.start()
        self._idle_timer.start()

    def reposition(self):
        """Abajo y al centro de la pantalla del aula."""
        area = classroom_screen().geometry()  # pantalla completa: la presentación cubre la barra de tareas
        size = lay.bar_size(area.width())
        x, y = lay.bar_position(
            area.x(), area.y(), area.width(), area.height(), size
        )
        self.setGeometry(x, y, size[0], size[1])

    # ---------- atenuado ----------

    @staticmethod
    def _important_change(old, new):
        return (
            old.title != new.title
            or old.paused != new.paused
            or old.finished != new.finished
            or old.state != new.state
        )

    def _go_idle(self):
        if self._inside or self._pinned:
            self._idle_timer.start()  # con el mouse encima no se atenua
            return
        self._target = theme.OPACITY_IDLE
        self._fade_timer.start()

    def _fade_tick(self):
        if abs(self._opacity - self._target) <= FADE_STEP:
            self._opacity = self._target
            self._fade_timer.stop()
        elif self._opacity < self._target:
            self._opacity += FADE_STEP
        else:
            self._opacity -= FADE_STEP
        self.update()

    # ---------- eventos ----------

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout = lay.compute_layout(self.width())

    def _buttons_active(self):
        return self._view is not None and not self._view.finished

    def enterEvent(self, event):
        self._inside = True
        self.wake()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._inside = False
        if self._hover:
            self._hover = ""
            self.update()
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        hit = ""
        if self._buttons_active():
            point = event.position()
            hit = lay.hit_test(self._layout, point.x(), point.y())
        if hit != self._hover:
            self._hover = hit
            self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._buttons_active():
            point = event.position()
            hit = lay.hit_test(self._layout, point.x(), point.y())
            if hit == lay.PAUSE and self.on_pause is not None:
                self.on_pause()
            elif hit == lay.SKIP and self.on_skip is not None:
                self.on_skip()
        super().mouseReleaseEvent(event)

    # ---------- dibujo ----------

    def paintEvent(self, event):
        view = self._view
        if view is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setOpacity(self._opacity)

        theme.paint_card(
            painter, QRectF(self.rect()), radius=CORNER_RADIUS, alpha=0.96
        )
        self._paint_icon(painter)
        self._paint_segments(painter, view)
        self._paint_text(painter, view)
        if not view.finished:
            self._paint_button(
                painter, self._layout.pause,
                "play" if view.paused else "pause",
                self._hover == lay.PAUSE,
            )
            self._paint_button(
                painter, self._layout.skip, "skip", self._hover == lay.SKIP
            )

    def _paint_icon(self, painter):
        box = _q(self._layout.icon)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color(theme.TEAL))
        painter.drawEllipse(box)
        center = box.center()
        pen = QPen(theme.color(theme.CREAM), 2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, 11, 11)
        painter.drawLine(center, QPointF(center.x(), center.y() - 7))
        painter.drawLine(center, QPointF(center.x() + 5, center.y() + 2))

    def _paint_segments(self, painter, view):
        rects = lay.segment_rects(
            self._layout.segments, [s.weight for s in view.segments]
        )
        for segment, rect in zip(view.segments, rects):
            box = _q(rect)
            if segment.status == "skipped":
                pen = QPen(theme.color(theme.MUTED, 0.6), 1, Qt.DashLine)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(box, SEGMENT_RADIUS, SEGMENT_RADIUS)
                continue
            painter.setPen(Qt.NoPen)
            painter.setBrush(theme.color(theme.PENDING))
            painter.drawRoundedRect(box, SEGMENT_RADIUS, SEGMENT_RADIUS)
            filled = lay.fill_rect(rect, segment.fill)
            if filled.w > 0:
                color = theme.GREEN if segment.status == "done" else theme.TEAL_BRIGHT
                painter.setBrush(theme.color(color))
                radius = min(SEGMENT_RADIUS, filled.w / 2)
                painter.drawRoundedRect(_q(filled), radius, radius)

    def _paint_text(self, painter, view):
        if view.finished:
            label, color = view.title, theme.CREAM
        elif view.paused:
            label, color = f"{view.title} \u00b7 Paused", theme.MUTED
        else:
            label = f"{view.title} \u00b7 {view.clock}"
            color = theme.GOLD if view.over else theme.CREAM
        font = _font(TEXT_PX, bold=True)
        rect = _q(self._layout.text)
        label = QFontMetrics(font).elidedText(
            label, Qt.ElideRight, int(rect.width())
        )
        painter.setFont(font)
        painter.setPen(theme.color(color))
        painter.drawText(rect, TEXT_FLAGS, label)

    def _paint_button(self, painter, rect, kind, hover):
        box = _q(rect)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color(theme.TEAL if hover else theme.NAVY_HOVER))
        painter.drawEllipse(box)
        c = box.center()
        painter.setBrush(theme.color(theme.CREAM))
        if kind == "pause":
            painter.drawRoundedRect(QRectF(c.x() - 8, c.y() - 9, 5, 18), 2, 2)
            painter.drawRoundedRect(QRectF(c.x() + 3, c.y() - 9, 5, 18), 2, 2)
        elif kind == "play":
            painter.drawPolygon(QPolygonF([
                QPointF(c.x() - 6, c.y() - 10),
                QPointF(c.x() - 6, c.y() + 10),
                QPointF(c.x() + 10, c.y()),
            ]))
        else:  # skip: triangulo y barra
            painter.drawPolygon(QPolygonF([
                QPointF(c.x() - 9, c.y() - 9),
                QPointF(c.x() - 9, c.y() + 9),
                QPointF(c.x() + 5, c.y()),
            ]))
            painter.drawRoundedRect(QRectF(c.x() + 6, c.y() - 9, 4, 18), 2, 2)
