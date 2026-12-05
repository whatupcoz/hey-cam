import math
import random

from PySide6.QtCore import QElapsedTimer, QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from core.celebration import build_celebration
from interface import celebration_art as art
from interface.backdrop import Backdrop
from interface.screens import classroom_screen

POPUP_MS = 2500        # lo que dura la tarjeta
FRAME_MS = 16          # unos 60 cuadros por segundo
FADE_IN = 0.08         # fracciones de POPUP_MS
FADE_OUT_FROM = 0.80
CONFETTI_COUNT = 12

_OUT_BACK = QEasingCurve(QEasingCurve.OutBack)
_OUT_CUBIC = QEasingCurve(QEasingCurve.OutCubic)


def _clamp(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def _confetti(seed):
    """Confeti fijo para esta tarjeta: (ángulo, distancia, giro, color, ancho, alto)."""
    rng = random.Random(seed)
    pieces = []
    for i in range(CONFETTI_COUNT):
        angle = (360.0 / CONFETTI_COUNT) * i + rng.uniform(-12, 12)
        distance = rng.uniform(300, 430)
        pieces.append((
            angle,
            distance,
            rng.uniform(0, 360),
            art.CONFETTI_COLORS[i % len(art.CONFETTI_COLORS)],
            rng.uniform(16, 24),
            rng.uniform(8, 11),
        ))
    return pieces


class CelebrationPopup(QWidget):
    """La tarjeta grande en el centro cuando se da o se quita un ticket o un
    Spanish freeze: pastilla con el mensaje, número, nombre e insignia, con un
    dibujo grande arriba y la pantalla difuminada detrás.

    No se puede hacer clic en ella ni le quita el teclado a la presentación.
    Las capas fijas se dibujan una sola vez; en cada cuadro solo se mueve y se
    desvanece lo ya dibujado. Una tarjeta nueva reemplaza a la anterior.

    rank_of: función opcional (número del estudiante -> lugar en el marcador)
    para saber si lleva corona.
    """

    def __init__(self):
        super().__init__()
        self.rank_of = None
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self._backdrop = Backdrop(click_through=True)
        self._clock = QElapsedTimer()
        self._tick = QTimer(self)
        self._tick.setTimerType(Qt.PreciseTimer)   # sin saltos de 15 ms de Windows
        self._tick.setInterval(FRAME_MS)
        self._tick.timeout.connect(self._step)

        self._t = 0.0
        self._started = False
        self._scale = 1.0
        self._spec = None
        self._card_layer = None
        self._hero_layer = None
        self._confetti = []

    # ---------- mostrar ----------

    def show_result(self, result, undone=False):
        rank = None
        if self.rank_of is not None:
            try:
                rank = self.rank_of(result.number)
            except Exception:
                rank = None
        spec = build_celebration(result, undone, rank)

        screen = classroom_screen()
        area = screen.availableGeometry()
        scale = _clamp(area.height() / 1080.0, 0.7, 1.5)
        width = int(round(art.DESIGN_W * scale))
        height = int(round(art.DESIGN_H * scale))
        self._spec = spec
        self._scale = scale
        self._render_layers(spec, scale, width, height, screen.devicePixelRatio())
        self._confetti = _confetti(result.number * 31 + result.total) if spec.confetti else []

        self.setFixedSize(QSize(width, height))
        self.move(
            area.center().x() - width // 2,
            area.center().y() - height // 2,
        )

        if self._backdrop.isVisible():
            self._backdrop.setWindowOpacity(1.0)   # otra tarjeta seguida: se queda la misma foto
        if not self._other_backdrop_visible():
            self._backdrop.show_over(exclude=(self,))

        self._t = 0.0
        self._started = False   # el reloj arranca al dibujar el primer cuadro
        self.show()
        self.raise_()
        self._tick.start()
        self.update()

    def _other_backdrop_visible(self):
        """True si los grupos o el marcador ya tienen su propia foto difuminada."""
        for widget in QApplication.topLevelWidgets():
            if isinstance(widget, Backdrop) and widget is not self._backdrop and widget.isVisible():
                return True
        return False

    def _layer(self, width, height, dpr):
        pixmap = QPixmap(int(width * dpr), int(height * dpr))
        pixmap.setDevicePixelRatio(dpr)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        return pixmap, painter

    def _render_layers(self, spec, scale, width, height, dpr):
        palette = art.PALETTES[spec.style]

        card, painter = self._layer(width, height, dpr)
        painter.scale(scale, scale)
        art.draw_card_layer(painter, spec)
        painter.end()
        self._card_layer = card

        box_w, box_h = art.HERO_BOX
        hero, painter = self._layer(box_w * scale, box_h * scale, dpr)
        painter.scale(scale, scale)
        painter.translate(box_w / 2, box_h / 2)
        art.draw_hero(painter, spec, palette)
        painter.end()
        self._hero_layer = hero

    # ---------- animación ----------

    def _step(self):
        if not self._started:
            self.update()
            return
        t = self._clock.elapsed() / float(POPUP_MS)
        if t >= 1.0:
            self.hide()
            return
        self._t = t
        if t > FADE_OUT_FROM:
            self._backdrop.setWindowOpacity(_clamp((1.0 - t) / (1.0 - FADE_OUT_FROM)))
        self.update()

    def _opacity(self):
        t = self._t
        fade_in = _clamp(t / FADE_IN)
        fade_out = 1.0 if t < FADE_OUT_FROM else _clamp((1.0 - t) / (1.0 - FADE_OUT_FROM))
        return fade_in * fade_out

    def paintEvent(self, event):
        if self._card_layer is None or self._hero_layer is None:
            return
        if not self._started:
            self._started = True
            self._clock.restart()
            self._t = 0.0
        t, s = self._t, self._scale
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setOpacity(self._opacity())

        # confeti detrás de todo
        self._paint_confetti(painter, t, s)

        # la tarjeta: crece un poco al entrar
        card_progress = _clamp(t / 0.14)
        card_scale = 1.0 if card_progress >= 1.0 else 0.82 + 0.18 * _OUT_BACK.valueForProgress(card_progress)
        center = art.CARD.center()
        painter.save()
        if card_scale != 1.0:
            painter.translate(center.x() * s, center.y() * s)
            painter.scale(card_scale, card_scale)
            painter.translate(-center.x() * s, -center.y() * s)
        painter.drawPixmap(0, 0, self._card_layer)
        painter.restore()

        # el dibujo grande, encima de la pastilla: entra con rebote
        hero_progress = _clamp((t - 0.05) / 0.20)
        hero_scale = 1.0 if hero_progress >= 1.0 else 0.3 + 0.7 * _OUT_BACK.valueForProgress(hero_progress)
        size = self._hero_layer.deviceIndependentSize()
        painter.save()
        painter.translate(round(art.HERO_CENTER[0] * s), round(art.HERO_CENTER[1] * s))
        if hero_scale != 1.0:
            painter.scale(hero_scale, hero_scale)
        painter.drawPixmap(
            QPointF(round(-size.width() / 2), round(-size.height() / 2)), self._hero_layer
        )
        painter.restore()
        painter.end()

    def _paint_confetti(self, painter, t, s):
        if not self._confetti:
            return
        progress = _clamp((t - 0.08) / 0.60)
        if progress <= 0.0 or progress >= 1.0:
            return
        eased = _OUT_CUBIC.valueForProgress(progress)
        cx, cy = art.CARD.center().x(), art.CARD.center().y()
        painter.save()
        painter.setPen(Qt.NoPen)
        for angle, distance, spin, color, w, h in self._confetti:
            a = math.radians(angle)
            reach = 0.55 + 0.45 * eased
            x = cx + math.cos(a) * distance * 0.9 * reach
            y = cy + math.sin(a) * distance * 0.45 * reach + 60.0 * progress * progress
            fill = QColor(color)
            fill.setAlphaF(_clamp(1.0 - progress * progress))
            painter.setBrush(fill)
            painter.save()
            painter.translate(x * s, y * s)
            painter.rotate(spin + 220.0 * progress)
            painter.drawRoundedRect(QRectF(-w * s / 2, -h * s / 2, w * s, h * s), 3 * s, 3 * s)
            painter.restore()
        painter.restore()

    # ---------- cerrar ----------

    def hideEvent(self, event):
        self._tick.stop()
        self._backdrop.hide()
        self._card_layer = None   # libera lo dibujado
        self._hero_layer = None
        super().hideEvent(event)

    def closeEvent(self, event):
        self._tick.stop()
        self._backdrop.hide()
        super().closeEvent(event)
