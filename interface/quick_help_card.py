"""Tarjeta de ayuda rápida en la pantalla del aula ("timer help", ...).

Aparece en el centro de la pantalla y se cierra sola a los 10 s, con la voz
("close help") o con un clic en su botón X. Las frases salen de
core/quick_help.py.
"""

import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core.layout import fit_in_main, main_area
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
    card_size,
    close_button_rect,
    fit_scale,
    hit_close,
    quoted,
    remaining,
    topic_height,
    window_design_size,
)
from interface.lightbulb_art import paint_lightbulb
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
TICK_MS = 50


def paint_bulb(painter, cx, cy):
    """Bombilla sencilla, solo por si el vector no se pudiera dibujar."""
    painter.setPen(Qt.NoPen)
    painter.setBrush(GOLD)
    painter.drawEllipse(QPointF(cx, cy - 2), 24, 24)
    painter.drawRoundedRect(QRectF(cx - 12, cy + 18, 24, 10), 3, 3)


def paint_glow(painter, rect, radius):
    """Resplandor suave del borde: varios trazos anchos y casi transparentes."""
    for width, alpha in ((18, 14), (12, 26), (7, 46)):
        color = QColor(CYAN)
        color.setAlpha(alpha)
        painter.setPen(QPen(color, width))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(rect, radius, radius)


def paint_help(painter, key, left, size):
    """Dibuja la tarjeta `key` a tamaño de diseño; `left` es la fracción (1 a 0)
    del tiempo que le queda. `size` es el de la ventana (con el resplandor)."""
    topic = TOPICS[key]
    card = QRectF(GLOW, GLOW, DESIGN_WIDTH, topic_height(key))
    paint_glow(painter, card, 30)
    painter.setPen(QPen(CYAN, 4))
    painter.setBrush(NAVY)
    painter.drawRoundedRect(card, 30, 30)

    # bombilla y título
    if not paint_lightbulb(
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
    """Ventana de la ayuda rápida: una tarjeta a la vez, en el centro."""

    def __init__(self, clock=time.monotonic):
        super().__init__()
        self._clock = clock
        self._key = None
        self._opened = 0.0
        self._scale = 1.0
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
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)

    @property
    def is_open(self):
        return self._key is not None

    def show_topic(self, key):
        """Muestra la tarjeta `key` (reemplaza a la que hubiera). Devuelve su
        título, o None si no existe."""
        if key not in TOPICS:
            return None
        self._key = key
        self._opened = self._clock()
        screen_scale = classroom_scale()
        area = classroom_area()
        _, _, main_width, main_height = main_area(area, screen_scale)
        self._scale = fit_scale(screen_scale, key, main_width, main_height)
        width, height = card_size(key, self._scale)
        # Centrada en la pantalla del aula (sin subir sobre la banda de arriba)
        x, y, width, height = fit_in_main(
            area, width, height, top_aligned=False, scale=screen_scale
        )
        self.setGeometry(x, y, width, height)
        self.show()
        self.raise_()
        self.update()
        self._timer.start()
        return TOPICS[key].title

    def close_card(self):
        """Cierra la tarjeta. Devuelve el mensaje de confirmación."""
        if self._key is None:
            return "No hay ayuda abierta"
        self._hide()
        return "Ayuda cerrada"

    def _hide(self):
        self._key = None
        self._timer.stop()
        self.hide()

    def _tick(self):
        if self._key is None:
            return
        if self._clock() - self._opened >= HELP_SECONDS:
            self._hide()
        else:
            self.update()

    def mousePressEvent(self, event):
        if self._key is None:
            return
        point = event.position()
        if hit_close(point.x() / self._scale, point.y() / self._scale):
            self._hide()

    def paintEvent(self, event):
        if self._key is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.scale(self._scale, self._scale)
        paint_help(
            painter,
            self._key,
            remaining(self._clock() - self._opened),
            window_design_size(self._key),
        )
