"""Tarjeta de ayuda rápida en la pantalla del aula ("timer help", ...).

Mientras está abierta, el fondo se oscurece y se difumina (interface/backdrop.py)
y la tarjeta se desliza de izquierda a derecha justo debajo de la insignia de
Hey Cam, alineada con su borde izquierdo. Se cierra sola a los 10 s
(desvaneciéndose), con la voz ("close help") o con un clic en su botón X. Las
frases salen de core/quick_help.py y el movimiento de core/help_motion.py: todas
las tarjetas se comportan igual.
"""

import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QApplication, QWidget

from core.help_motion import (
    dim_factor,
    DIM_LEVEL,
    dimmed_opacity,
    HelpAnchor,
    finished,
    float_offset,
    help_geometry,
    is_animating,
    neon_level,
    slide_offset,
    slide_progress,
    window_opacity,
    fade_out_factor,
)
from core.placement import SCREEN_MARGIN
from core.lightbulb_svg import ASPECT
from core.quick_help import (
    DESIGN_WIDTH,
    GLOW,
    HEADER_H,
    HELP_SECONDS,
    PILL_W,
    PILL_X,
    ROW_H,
    TOPICS,
    close_button_rect,
    hit_close,
    quoted,
    remaining,
    topic_height,
    window_design_size,
)
from interface.backdrop import Backdrop
from interface.hey_cam_badge import CARD_H as BADGE_H, CARD_W as BADGE_W
from interface.lightbulb_art import paint_lightbulb
from interface.neon import paint_neon
from interface.screens import classroom_area, classroom_scale
from interface.vocabulary_display import (
    CREAM,
    NAVY,
    SINGLE_LINE_LEFT,
    draw_text,
    elide,
    fitted_font,
    make_font,
)

CYAN = QColor("#19D3E3")          # marco, píldoras y barra: un solo color vivo
PILL_FILL = QColor("#0D1E30")
CAPSULE = QColor("#183A5C")       # fondo de la explicación, a la derecha
X_FILL = QColor("#1F4E70")
TRACK = QColor("#2A4A68")
NOTE = QColor("#DCE8F5")
GOLD = QColor("#F5B82E")
TICK_MS = 50          # cuenta atrás tranquila
FRAME_MS = 16         # mientras se desliza o se desvanece


def paint_bulb(painter, cx, cy):
    """Bombilla sencilla, solo por si el vector no se pudiera dibujar."""
    painter.setPen(Qt.NoPen)
    painter.setBrush(GOLD)
    painter.drawEllipse(QPointF(cx, cy - 2), 24, 24)
    painter.drawRoundedRect(QRectF(cx - 12, cy + 18, 24, 10), 3, 3)


def paint_help(painter, key, left, size, neon=0.0):
    """Dibuja la tarjeta `key` a tamaño de diseño; `left` es la fracción (1 a 0)
    del tiempo que le queda. `size` es el de la ventana (con el resplandor)."""
    topic = TOPICS[key]
    card = QRectF(GLOW, GLOW, DESIGN_WIDTH, topic_height(key))
    painter.setPen(Qt.NoPen)
    painter.setBrush(NAVY)
    painter.drawRoundedRect(card, 30, 30)
    # el borde: neón mientras aparece y, al asentarse, el borde normal de los
    # demás avisos (interface/neon.py, el mismo efecto que la insignia)
    paint_neon(painter, card, 30, neon)

    # bombilla y título
    if key == "hands_up":
        # Hands Up: el personaje en gris, apagado, en lugar de la bombilla
        from interface.hands_up_art import renderer

        renderer("idle").render(
            painter, QRectF(card.x() + 22, card.y() + 5, 78 * 100 / 120, 80)
        )
    elif not paint_lightbulb(
        painter, QRectF(card.x() + 14, card.y() + 6, 78 * ASPECT, 78)
    ):
        paint_bulb(painter, card.x() + 50, card.y() + 44)
    title = QRectF(card.x() + 112, card.y() + 8, card.width() - 240, 72)
    draw_text(
        painter, topic.title, title, SINGLE_LINE_LEFT,
        make_font(40, bold=True), CREAM,
    )

    # botón X (cierra con un clic)
    x, y, w, h = close_button_rect()
    button = QRectF(x, y, w, h)
    painter.setPen(Qt.NoPen)
    painter.setBrush(X_FILL)
    painter.drawRoundedRect(button, 14, 14)
    painter.setPen(QPen(CREAM, 4, Qt.SolidLine, Qt.RoundCap))
    pad = 16
    painter.drawLine(
        QPointF(x + pad, y + pad), QPointF(x + w - pad, y + h - pad)
    )
    painter.drawLine(
        QPointF(x + w - pad, y + pad), QPointF(x + pad, y + h - pad)
    )

    # filas: la frase en una píldora y su explicación en una cápsula
    for index, row in enumerate(topic.rows):
        top = card.y() + HEADER_H + index * ROW_H
        pill = QRectF(card.x() + PILL_X, top + 6, PILL_W, ROW_H - 12)
        painter.setPen(QPen(CYAN, 3))
        painter.setBrush(PILL_FILL)
        painter.drawRoundedRect(pill, pill.height() / 2, pill.height() / 2)
        text_rect = QRectF(pill.x() + 24, pill.y(), pill.width() - 48, pill.height())
        text = quoted(row)
        font = fitted_font(text, text_rect, SINGLE_LINE_LEFT, 26, 14, bold=True)
        draw_text(
            painter, elide(text, font, text_rect.width()), text_rect,
            SINGLE_LINE_LEFT, font, CREAM,
        )
        capsule_x = pill.right() + 14
        capsule = QRectF(
            capsule_x, pill.y(), card.right() - PILL_X - capsule_x, pill.height()
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(CAPSULE)
        painter.drawRoundedRect(capsule, pill.height() / 2, pill.height() / 2)
        note_rect = QRectF(capsule.x() + 22, capsule.y(), capsule.width() - 44, capsule.height())
        font = fitted_font(row.note, note_rect, SINGLE_LINE_LEFT, 22, 13)
        draw_text(
            painter, elide(row.note, font, note_rect.width()), note_rect,
            SINGLE_LINE_LEFT, font, NOTE,
        )

    # cuenta atrás: barra gruesa con un brillo, que se va vaciando
    bar = QRectF(card.x() + PILL_X, card.bottom() - 36, card.width() - 2 * PILL_X, 14)
    painter.setPen(Qt.NoPen)
    painter.setBrush(TRACK)
    painter.drawRoundedRect(bar, 7, 7)
    if left > 0:
        fill = QRectF(bar.x(), bar.y(), bar.width() * left, bar.height())
        halo = QColor(CYAN)
        halo.setAlpha(60)
        painter.setBrush(halo)
        painter.drawRoundedRect(fill.adjusted(-3, -4, 3, 4), 10, 10)
        painter.setBrush(CYAN)
        painter.drawRoundedRect(fill, 7, 7)


class HelpCard(QWidget):
    """Ventana de la ayuda rápida: una tarjeta a la vez, debajo de la insignia."""

    def __init__(self, clock=time.monotonic):
        super().__init__()
        self._clock = clock
        self._key = None
        self._opened = 0.0
        self._closing = None      # cuándo se pidió cerrar (para desvanecerla)
        self._scale = 1.0
        self._dx = 0              # corrimiento del dibujo dentro de la ventana
        self._dy = 0
        self._mode = "side"       # "side" (desliza a la derecha) o "drop" (baja)
        self._pixmap = None       # la tarjeta ya dibujada, para deslizarla
        self.anchor = None        # función(tema) -> HelpAnchor del widget de donde cuelga
        self._sharp = ()          # ventanas que NO se apagan (el widget ancla)
        self._hidden = ()         # ventanas que desaparecen del todo
        self._neon_fn = None      # función(nivel): enciende el neón del ancla
        self._release = None      # función(): se llama al cerrarse la ayuda
        self._backdrop = Backdrop(click_through=True)
        self._dimmed = []         # [(ventana, opacidad original)] de los demás avisos
        self._dim_last = None
        self._neon_last = None
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Help")
        # Recibe el clic del botón X, pero nunca toma el teclado ni el foco
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._tick)

    @property
    def is_open(self):
        return self._key is not None and self._closing is None

    def _resolve_anchor(self, key, area, scale):
        """El widget del que cuelga la tarjeta `key` (la insignia, o la franja
        del leaderboard para su ayuda). Si no se sabe, el sitio de siempre de
        la insignia, arriba a la izquierda."""
        if self.anchor is not None:
            try:
                found = self.anchor(key)
            except Exception:
                found = None
            if found:
                return found
        rect = (
            area[0] + SCREEN_MARGIN,
            area[1] + SCREEN_MARGIN,
            round(BADGE_W * scale),
            round(BADGE_H * scale),
        )
        return HelpAnchor(rect, "side", (), None)

    def show_topic(self, key):
        """Muestra la tarjeta `key` (reemplaza a la que hubiera). Devuelve su
        título, o None si no existe."""
        if key not in TOPICS:
            return None
        self._send_neon(0.0)      # si había otra ayuda abierta, apaga su neón
        self._run_release()
        self._key = key
        self._opened = self._clock()
        self._closing = None
        self._pixmap = None
        screen_scale = classroom_scale()
        area = classroom_area()
        anchor = self._resolve_anchor(key, area, screen_scale)
        self._mode = anchor.mode
        self._sharp = tuple(anchor.sharp)
        self._hidden = tuple(anchor.hide)
        self._neon_fn = anchor.neon
        self._release = anchor.release
        place = help_geometry(area, anchor.rect, key, screen_scale, anchor.mode)
        self._scale = place.scale
        self._dx = place.dx
        self._dy = place.dy
        self.setGeometry(place.x, place.y, place.width, place.height)
        self.setWindowOpacity(0.0)
        # El fondo se oscurece y se difumina (si se pudo tomar la foto); la
        # insignia queda nítida por encima y la tarjeta, sobre todo.
        was_dim = self._backdrop.isVisible()
        self._backdrop.show_over(exclude=(self,))
        self._collect_dimmed()
        self._neon_last = None
        self._send_neon(neon_level(0.0))
        if was_dim:
            self._backdrop.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self.update()
        self._timer.setInterval(FRAME_MS)
        self._timer.start()
        return TOPICS[key].title

    def close_card(self):
        """Cierra la tarjeta (desvaneciéndola). Devuelve el mensaje de
        confirmación."""
        if self._key is None or self._closing is not None:
            return "No hay ayuda abierta"
        self._closing = self._clock()
        self._timer.setInterval(FRAME_MS)
        return "Ayuda cerrada"

    def _collect_dimmed(self):
        """Los demás avisos de la pantalla del aula (menos la insignia y esta
        tarjeta) se apagan junto con el fondo; aquí se guardan para devolverlos."""
        self._restore_dimmed()
        area = self._backdrop.geometry()
        sharp = self._sharp
        for widget in QApplication.topLevelWidgets():
            if widget is self or widget is self._backdrop:
                continue
            if any(widget is other for other in sharp):
                continue
            if not widget.isVisible():
                continue
            if not (widget.windowFlags() & Qt.WindowStaysOnTopHint):
                continue
            if not area.intersects(widget.frameGeometry()):
                continue
            level = 0.0 if any(widget is h for h in self._hidden) else DIM_LEVEL
            self._dimmed.append((widget, widget.windowOpacity(), level))
        self._dim_last = None

    def _apply_dim(self, factor):
        if self._dim_last is not None and abs(factor - self._dim_last) < 0.005:
            return
        self._dim_last = factor
        for widget, original, level in self._dimmed:
            widget.setWindowOpacity(dimmed_opacity(original, factor, level))

    def dim_multiplier(self, widget):
        """Cuánto de su opacidad normal le toca ahora a `widget` (1.0 si la
        ayuda no lo está apagando). La insignia y el timer, que reajustan su
        propia opacidad cada 100 ms, lo usan para no deshacer el apagado."""
        for other, _original, level in self._dimmed:
            if other is widget:
                return dimmed_opacity(1.0, self._dim_last or 0.0, level)
        return 1.0

    def _send_neon(self, level, force=False):
        """Le pasa al widget ancla el mismo nivel de neón que lleva la tarjeta."""
        level = round(level, 3)
        if self._neon_fn is None or (level == self._neon_last and not force):
            return
        self._neon_last = level
        self._neon_fn(level)

    def _restore_dimmed(self):
        for widget, original, _level in self._dimmed:
            widget.setWindowOpacity(original)
        self._dimmed = []
        self._dim_last = None

    def _run_release(self):
        release, self._release = self._release, None
        if release is not None:
            try:
                release()
            except Exception:
                pass

    def _hide(self):
        self._send_neon(0.0, force=True)
        self._run_release()
        self._restore_dimmed()
        self._key = None
        self._closing = None
        self._pixmap = None
        self._timer.stop()
        self.hide()
        self._backdrop.hide()
        self._backdrop.setWindowOpacity(1.0)

    def hideEvent(self, event):
        self._restore_dimmed()
        self._backdrop.hide()
        super().hideEvent(event)

    def _times(self):
        """(segundos abierta, segundos desde que se pidió cerrar o None)."""
        now = self._clock()
        closing = None if self._closing is None else now - self._closing
        return now - self._opened, closing

    def _tick(self):
        if self._key is None:
            return
        elapsed, closing = self._times()
        if finished(elapsed, closing):
            self._hide()
            return
        self.setWindowOpacity(window_opacity(elapsed, closing))
        self._apply_dim(dim_factor(elapsed, closing))
        self._send_neon(neon_level(elapsed, closing))
        out = fade_out_factor(elapsed, closing)
        if out < 1.0:
            self._backdrop.setWindowOpacity(out)   # el fondo vuelve a la vez
        interval = FRAME_MS if is_animating(elapsed, closing) else TICK_MS
        if self._timer.interval() != interval:
            self._timer.setInterval(interval)
        self.update()

    def mousePressEvent(self, event):
        if self._key is None or self._closing is not None:
            return
        elapsed, _ = self._times()
        if slide_progress(elapsed) < 1.0:
            return    # todavía entrando: el botón aún no está en su sitio
        point = event.position()
        x = (point.x() - self._dx) / self._scale
        y = (point.y() - self._dy) / self._scale
        if hit_close(x, y):
            self.close_card()

    def _paint_card(self, painter, left, neon):
        painter.translate(self._dx, self._dy)
        painter.scale(self._scale, self._scale)
        paint_help(
            painter, self._key, left, window_design_size(self._key), neon
        )

    def _static_card(self):
        """La tarjeta ya dibujada (con la barra llena): deslizarla es solo
        pegar esta imagen en otro sitio, sin redibujar todo en cada cuadro."""
        if self._pixmap is None:
            ratio = self.devicePixelRatioF()
            pixmap = QPixmap(
                max(1, round(self.width() * ratio)),
                max(1, round(self.height() * ratio)),
            )
            pixmap.setDevicePixelRatio(ratio)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setRenderHint(QPainter.TextAntialiasing)
            self._paint_card(painter, 1.0, 1.0)   # deslizándose: con neón
            painter.end()
            self._pixmap = pixmap
        return self._pixmap

    def paintEvent(self, event):
        if self._key is None:
            return
        elapsed, closing = self._times()
        progress = slide_progress(elapsed)
        painter = QPainter(self)
        if progress < 1.0:
            if self._mode == "drop":
                offset = (0, slide_offset(progress, self.height()))
            elif self._mode == "rise":
                offset = (0, -slide_offset(progress, self.height()))
            elif self._mode == "float":
                offset = (0, float_offset(progress, self._scale))
            elif self._mode == "left":
                offset = (-slide_offset(progress, self.width()), 0)
            else:
                offset = (slide_offset(progress, self.width()), 0)
            painter.drawPixmap(offset[0], offset[1], self._static_card())
            return
        self._pixmap = None   # ya no hace falta: se libera
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        self._paint_card(painter, remaining(elapsed), neon_level(elapsed, closing))
