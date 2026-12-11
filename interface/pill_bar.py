"""Barra de pildoras pintada: temporizador, tickets, grupos, vocabulario
y ajustes.

Sin marco, siempre encima y sin tomar nunca el teclado, como las otras
ventanas pintadas de Hey Cam. La pildora del temporizador es pequena
hasta que hay un tiempo puesto; entonces se agranda y las demas se
corren a la derecha (la logica esta en core/pill_bar.py). Aqui solo se
dibuja y se avisa de los clics.
"""

import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core import pill_bar as pb
from core.placement import SCREEN_MARGIN
from interface import icons, theme
from interface.screens import classroom_scale, classroom_screen

FRAME_MS = 16          # paso de la animacion de agrandar y encoger
BLINK_MS = 250         # repinta el parpadeo del final
DRAG_PX = 6            # cuanto hay que mover el mouse para arrastrar
LABEL_PX = 18
ICON_PX = 22           # tamaño de los iconos SVG
VOICE_SMALL_PX = 22    # icono de voz en la pildora pequena (donde va el reloj)
VOICE_LARGE_PX = 18    # icono de voz en la esquina de la pildora grande
PAD = 18               # margen dentro de cada pildora
ICON_GAP = 8
CLOCK_X = 28           # donde va el reloj de la pildora pequena
CLOCK_INSET = 36       # lo que se corre el texto para dejarle sitio
TEXT_SMALL_PX = 26
TEXT_LARGE_PX = 62
MAX_RADIUS = 28

# (nombre, icono de assets/icons, texto). El texto de tickets lo pone set_tickets().
PILLS = (
    ("tickets", "trophy", ""),
    ("groups", "users", ""),
    ("vocabulary", "book-open", ""),
    ("settings", "settings", ""),
)

CENTER_FLAGS = (
    Qt.AlignCenter.value | Qt.TextSingleLine.value
)
LEFT_FLAGS = (
    Qt.AlignLeft.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
)


def _font(pixel_size, bold=False, family=None):
    font = QFont(family or theme.FONT_FAMILY)  # la letra se elige al arrancar
    font.setPixelSize(int(pixel_size))
    font.setBold(bold)
    return font


def _q(rect):
    """Un Rect de core.pill_bar como QRectF."""
    return QRectF(rect.x, rect.y, rect.w, rect.h)


class PillBar(QWidget):
    def __init__(self):
        super().__init__()
        self.on_click = None   # funcion(nombre): "timer", "tickets", ...
        self._text = "05:00"
        self._state = "idle"   # idle, running, paused o finished
        self._low = False      # poco tiempo: el numero se pone dorado
        self._mode = pb.SMALL
        self._listening = False  # la activación por voz está encendida
        self._tools_visible = True  # False: solo la píldora del timer
        self._progress = 0.0   # 0 pequena, 1 grande
        self._labels = {}
        self._widths = []
        self._scale = 1.0      # escala de la pantalla del aula (core/scale.py)
        self._layout = None
        self._hover = ""
        self._press = None     # (posicion global, nombre) al apretar
        self._last = time.monotonic()

        self._anim = QTimer(self)
        self._anim.setInterval(FRAME_MS)
        self._anim.timeout.connect(self._tick)

        self._blink = QTimer(self)
        self._blink.setInterval(BLINK_MS)
        self._blink.timeout.connect(self.update)

        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Bar")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self._measure()
        self._relayout()

    # ---------- uso desde afuera ----------

    def set_timer(self, text, mode, state="idle", low=False):
        """Muestra el tiempo. `mode` es pb.SMALL o pb.LARGE; `state` el del
        CountdownTimer. Se puede llamar muchas veces por segundo."""
        changed = (text, state, low) != (self._text, self._state, self._low)
        self._text, self._state, self._low = text, state, low

        if mode != self._mode:
            self._mode = mode
            self._last = time.monotonic()
            self._anim.start()

        if state == "finished":
            if not self._blink.isActive():
                self._blink.start()
        elif self._blink.isActive():
            self._blink.stop()

        if changed:
            self.update()

    def set_listening(self, listening):
        """Icono de voz (audio-lines, verde) en la píldora del tiempo mientras la voz está activa."""
        if listening != self._listening:
            self._listening = listening
            self.update()

    def set_tools_visible(self, visible):
        """Muestra u oculta las píldoras de herramientas (trofeo, grupos,
        vocabulario y ajustes). Ocultas, queda solo la del timer."""
        if visible != self._tools_visible:
            self._tools_visible = visible
            self._measure()
            self._relayout()
            self.update()

    def collapse_now(self):
        """Vuelve a la píldora pequeña sin animar (cuando ya no se ve)."""
        self._anim.stop()
        self._progress = 0.0
        self._mode = pb.SMALL
        self._relayout()
        self.update()

    def is_collapsed(self):
        """True si la píldora del timer ya está pequeña y quieta."""
        return self._mode == pb.SMALL and self._progress <= 0.0

    def set_tickets(self, text):
        """Texto junto al trofeo (por ejemplo el total). Vacio: solo el icono."""
        if self._labels.get("tickets", "") == text:
            return
        self._labels["tickets"] = text
        self._measure()
        self._relayout()
        self.update()

    def reposition(self, top_offset=0):
        """Arriba a la izquierda de la pantalla del aula, al tamaño que le toca;
        `top_offset` la baja (para dejar sitio a la insignia)."""
        scale = classroom_scale()
        if scale != self._scale:
            self._scale = scale
            self._relayout()
        area = classroom_screen().availableGeometry()
        shadow = round(pb.MARGIN * self._scale)
        self.move(
            area.x() + SCREEN_MARGIN - shadow,
            area.y() + SCREEN_MARGIN - shadow + top_offset,
        )

    # ---------- medidas ----------

    def _label_of(self, name, default):
        return self._labels.get(name, default)

    def _measure(self):
        if not self._tools_visible:
            self._widths = []
            return
        label_metrics = QFontMetrics(_font(LABEL_PX, bold=True))
        widths = []
        for name, _icon, default in PILLS:
            label = self._label_of(name, default)
            if label:
                content = (
                    ICON_PX
                    + ICON_GAP
                    + label_metrics.horizontalAdvance(label)
                )
                widths.append(max(pb.PILL_HEIGHT, 2 * PAD + content))
            else:
                widths.append(pb.PILL_HEIGHT)  # solo icono: un círculo
        self._widths = widths

    def _relayout(self):
        # El diseño se calcula a tamaño de diseño; la ventana es `scale` veces más grande
        self._layout = pb.compute_layout(self._progress, self._widths)
        width = round(self._layout[2][0] * self._scale)
        height = round(self._layout[2][1] * self._scale)
        if (width, height) != (self.width(), self.height()):
            self.resize(width, height)

    def _tick(self):
        now = time.monotonic()
        dt = now - self._last
        self._last = now
        self._progress = pb.advance(self._progress, self._mode, dt)
        self._relayout()
        self.update()
        target = 1.0 if self._mode == pb.LARGE else 0.0
        if self._progress == target:
            self._anim.stop()

    # ---------- mouse ----------

    def _hit(self, point):
        point = QPointF(point.x() / self._scale, point.y() / self._scale)
        timer, others, _ = self._layout
        names = ["timer"] + [name for name, _, _ in PILLS]
        for name, rect in zip(names, [timer] + others):
            if _q(rect).contains(point):
                return name
        return ""

    def leaveEvent(self, event):
        if self._hover:
            self._hover = ""
            self.update()
        self.setCursor(Qt.ArrowCursor)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._press = (event.globalPosition(), self._hit(event.position()))
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is not None and event.buttons() & Qt.LeftButton:
            start = self._press[0]
            moved = event.globalPosition() - start
            if abs(moved.x()) > DRAG_PX or abs(moved.y()) > DRAG_PX:
                self._press = None  # ya no es un clic: es un arrastre
                self.windowHandle().startSystemMove()
            return
        hit = self._hit(event.position())
        if hit != self._hover:
            self._hover = hit
            self.setCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor)
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._press is not None:
            pressed = self._press[1]
            self._press = None
            if pressed and pressed == self._hit(event.position()):
                if self.on_click is not None:
                    self.on_click(pressed)
        super().mouseReleaseEvent(event)

    # ---------- dibujo ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.scale(self._scale, self._scale)  # se dibuja a tamaño de diseño
        timer, others, _ = self._layout
        self._paint_timer(painter, timer)
        for (name, icon_name, default), rect in zip(PILLS, others):
            self._paint_pill(
                painter, name, icon_name, self._label_of(name, default), rect
            )

    def _paint_shell(self, painter, box, hover):
        radius = min(box.height() / 2, MAX_RADIUS)
        theme.paint_card(
            painter, box, radius=radius,
            fill=theme.NAVY_HOVER if hover else theme.NAVY, alpha=0.96,
        )

    def _timer_color(self):
        if self._state == "finished":
            blink_on = int(time.monotonic() * 2) % 2 == 0
            return theme.CORAL if blink_on else theme.CREAM
        if self._state == "paused":
            return theme.MUTED
        if self._low:
            return theme.GOLD
        return theme.CREAM

    def _paint_timer(self, painter, rect):
        box = _q(rect)
        self._paint_shell(painter, box, self._hover == "timer")
        t = pb.ease(self._progress)

        if t < 1.0:  # el reloj se desvanece al agrandarse
            painter.save()
            painter.setOpacity(1.0 - t)
            center = QPointF(box.x() + CLOCK_X, box.center().y())
            if self._listening:  # la voz está activa: ondas en vez del reloj
                self._paint_voice(painter, center, VOICE_SMALL_PX)
            else:
                self._paint_clock(painter, center)
            painter.restore()

        if self._listening and t > 0.0:  # pildora grande: ondas en la esquina
            painter.save()
            painter.setOpacity(t)
            corner = QPointF(box.x() + 22, box.y() + 22)
            self._paint_voice(painter, corner, VOICE_LARGE_PX)
            painter.restore()

        size = TEXT_SMALL_PX + (TEXT_LARGE_PX - TEXT_SMALL_PX) * t
        text_box = box.adjusted(CLOCK_INSET * (1.0 - t), 0, 0, 0)
        painter.setFont(_font(size, bold=True))
        painter.setPen(theme.color(self._timer_color()))
        painter.drawText(text_box, CENTER_FLAGS, self._text)

    def _paint_voice(self, painter, center, size):
        box = QRectF(center.x() - size / 2, center.y() - size / 2, size, size)
        icons.paint_icon(painter, box, "audio-lines", theme.GREEN)

    def _paint_clock(self, painter, center):
        pen = QPen(theme.color(theme.CREAM), 2)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(center, 11, 11)
        painter.drawLine(center, QPointF(center.x(), center.y() - 7))
        painter.drawLine(center, QPointF(center.x() + 5, center.y() + 2))

    def _paint_pill(self, painter, name, icon_name, label, rect):
        box = _q(rect)
        self._paint_shell(painter, box, self._hover == name)
        top = box.center().y() - ICON_PX / 2
        if not label:  # solo icono: centrado en el círculo
            left = box.center().x() - ICON_PX / 2
            icon_box = QRectF(left, top, ICON_PX, ICON_PX)
            icons.paint_icon(painter, icon_box, icon_name, theme.CREAM)
            return
        icon_box = QRectF(box.x() + PAD, top, ICON_PX, ICON_PX)
        icons.paint_icon(painter, icon_box, icon_name, theme.CREAM)
        text_box = QRectF(
            icon_box.right() + ICON_GAP, box.y(),
            box.right() - icon_box.right() - ICON_GAP - PAD + 4, box.height(),
        )
        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(_font(LABEL_PX, bold=True))
        painter.drawText(text_box, LEFT_FLAGS, label)
