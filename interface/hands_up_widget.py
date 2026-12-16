"""Hands Up pintado sobre la pantalla del aula (abajo a la izquierda).

Vista compacta (la normal): hasta 3 personajes, uno por estudiante que
levanto la mano, cada uno con su nombre en una etiqueta; si hay mas, un "+N".
Los personajes aparecen con un saltito y se van al ser atendidos. Vista
completa (por voz: "show hands up"): una lista con todos, en orden.

Sin marco, siempre encima, sin tomar nunca el teclado y SIN recibir clics
(como las otras ventanas pintadas de Hey Cam): no estorba lo que haya debajo.
El movimiento viene de core/hands_up_motion.py; aqui solo se dibuja.
"""

import math
import time

from PySide6.QtCore import QByteArray, QRectF, Qt, QTimer
from PySide6.QtGui import QFont, QFontMetrics, QGuiApplication, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget

from core import hands_up_motion as motion
from core import class_flow_layout as lay
from core.placement import SCREEN_MARGIN, bottom_left
from core.raise_queue import COMPACT_LIMIT
from interface import icons, theme
from interface.hands_up_art import PALETTES, palette_for, renderer
from interface.fit_label import fit_text
from interface.screens import classroom_scale, classroom_screen

FRAME_MS = 16
IDLE_TEXT = "No hands yet"
CAMERA_TEXT = "Camera on"
WAVE_MS = 1800        # cuanto saluda la manita al aparecer
ACCENTS = {"gold": theme.GOLD, "teal": theme.TEAL_BRIGHT, "green": theme.GREEN}
BADGE = 24            # el circulo de la manita junto al personaje
CAMERA_ROW = 20       # sitio arriba para el aviso de camara
SLOT_W = 122          # ancho de cada personaje con su etiqueta (a 1920x1080)
CHAR_W, CHAR_H = 66, 79
TAG_H = 34
TAG_OVERLAP = 10      # la etiqueta se sube un poco sobre el personaje
GAP = 0
BASE_PAD = 3          # el suelo: el borde de abajo de las etiquetas
SIZE = 0.8            # tamano general (mas chico que 1.0 = pantalla de 1920x1080)
MIN_FIT = 0.55        # lo minimo a lo que se achica para no tocar Class Flow
PAD = 12              # margen interior (deja sitio al rebote)
CHIP = 38             # el circulo del "+N" (pequeno)
LIST_W = 360
ROW_H = 44
LIST_HEAD = 56
LIST_MAX_ROWS = 8
NAME_MAX_PX, NAME_MIN_PX = 22, 12

def _font(pixel_size, bold=False):
    font = QFont(theme.FONT_FAMILY)
    font.setPixelSize(max(1, int(pixel_size)))
    font.setBold(bold)
    return font


class _Item:
    """Un personaje en pantalla y su movimiento."""

    def __init__(self, number, name, x):
        self.number = number
        self.name = name
        self.x = x                 # posicion actual (se acerca a la meta)
        self.born = time.monotonic()
        self.leaving = None        # momento en que empezo a irse, o None


class HandsUpWidget(QWidget):
    def __init__(self):
        super().__init__()
        self._entries = []         # [(numero, nombre)] en orden de cola
        self._items = {}           # numero -> _Item (los que se ven o se van)
        self._extra = 0
        self._full = False
        self._presenting = True
        self._armed = False        # ya se uso: con la cola vacia sale el personaje en reposo
        self._camera = False       # la camara esta encendida: se avisa a la clase
        self._help = False         # "hands up help" esta abierta: el personaje en reposo se ve
        self._hands = {}           # manitas ya pintadas, una por color
        self._pixmaps = {}         # (paleta, ancho, alto, escala de pantalla) -> QPixmap
        self._last_tick = time.monotonic()

        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._tick)

        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setWindowTitle("Hey Cam - Hands Up")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )

    # ---------- uso desde afuera ----------

    def set_entries(self, entries):
        """La cola completa, como [(numero, nombre)] en orden de llegada."""
        self._entries = list(entries)
        if self._entries:
            self._armed = True
        shown = self._entries[:COMPACT_LIMIT]
        self._extra = max(0, len(self._entries) - len(shown))
        now = time.monotonic()
        names = dict(shown)
        for index, (number, name) in enumerate(shown):
            item = self._items.get(number)
            if item is None or item.leaving is not None:
                # nuevo (o volvio a levantar la mano mientras se iba)
                self._items[number] = _Item(number, name, self._slot_x(index))
            else:
                item.name = name
        for number, item in self._items.items():
            if number not in names and item.leaving is None:
                item.leaving = now
        self._resize()
        self._refresh()

    def show_idle(self):
        """Deja a la vista el personaje en reposo (nadie ha levantado la mano)."""
        self._armed = True
        self._refresh()

    def set_help(self, on):
        """Mientras la tarjeta de ayuda cuelga de este widget, se deja ver (con
        el personaje en reposo si no hay nadie en la cola)."""
        self._help = bool(on)
        self._resize()
        self._refresh()

    def anchor_rect(self):
        """(x, y, ancho, alto) en pantalla, para colgar la ayuda de aqui."""
        geo = self.geometry()
        return (geo.x(), geo.y(), geo.width(), geo.height())

    def set_camera(self, on):
        """Con la camara encendida los estudiantes ven un aviso pequeno."""
        self._camera = bool(on)
        self._resize()
        self._refresh()

    def set_full(self, full):
        """True: la lista completa; False: los personajes."""
        full = bool(full)
        if full == self._full:
            return
        self._full = full
        self._resize()
        self._refresh()

    def is_full(self):
        return self._full

    def set_presenting(self, presenting):
        """False con la pantalla despejada o apagado en Display: se oculta.
        Con la camara encendida queda solo el aviso "Camera on": los
        estudiantes siempre deben poder saber que esta prendida."""
        self._presenting = bool(presenting)
        self._refresh()
        if self.isVisible():
            self._resize()

    def _full_view(self):
        """True si se dibujan los personajes (o la lista); False = solo el aviso."""
        return self._presenting or self._help

    def reposition(self):
        """Abajo a la izquierda de la pantalla del aula."""
        screen = classroom_screen().geometry()
        x, y = bottom_left(
            (screen.x(), screen.y(), screen.width(), screen.height()),
            self.height(),
            lay.BOTTOM_MARGIN,   # al ras de abajo, igual que la barra de Class Flow
        )
        self.move(x, y)

    # ---------- tamano y posicion ----------

    def _s(self):
        """Escala real: la de la pantalla del aula, mas chico, y achicado si
        hace falta para no pisar la barra de Class Flow."""
        return classroom_scale() * SIZE * self._fit()

    @staticmethod
    def _bar_left():
        """Donde empieza la barra de Class Flow (se mira siempre, este o no
        visible, para que el tamano no cambie al empezar la clase)."""
        area = classroom_screen().geometry()
        size = lay.bar_size(area.width())
        x, _y = lay.bar_position(area.x(), area.y(), area.width(), area.height(), size)
        return x

    def _fit(self):
        """1.0, o menos si los personajes no caben a la izquierda de la barra."""
        area = classroom_screen().geometry()
        base = classroom_scale() * SIZE
        needed = (PAD * 2 + COMPACT_LIMIT * (SLOT_W + GAP) + CHIP + 6) * base
        free = self._bar_left() - area.x() - 2 * SCREEN_MARGIN
        if needed <= 0 or free >= needed:
            return 1.0
        return max(MIN_FIT, free / needed)

    def _slot_x(self, index):
        return (PAD + index * (SLOT_W + GAP)) * self._s()

    def _resize(self):
        s = self._s()
        if not self._full_view():
            # solo el aviso "Camera on"
            metrics = QFontMetrics(_font(11 * s, True))
            width = metrics.horizontalAdvance(CAMERA_TEXT) + 26 * s + 2 * PAD * s
            self.resize(int(width), int(24 * s))
            self.reposition()
            return
        if self._full:
            rows = min(max(1, len(self._entries)), LIST_MAX_ROWS + 1)
            width = LIST_W * s
            height = (LIST_HEAD + rows * ROW_H + PAD) * s
        else:
            width = (PAD * 2 + COMPACT_LIMIT * (SLOT_W + GAP) + CHIP + 6) * s
            height = (CHAR_H + TAG_H - TAG_OVERLAP + PAD + BASE_PAD + 8 + CAMERA_ROW) * s
        self.resize(int(width), int(height))
        self.reposition()

    def _refresh(self):
        busy = any(
            item.leaving is not None or self._is_appearing(item)
            for item in self._items.values()
        )
        full = self._full_view() and (
            bool(self._entries) or busy or self._full or self._armed
            or self._camera or self._help
        )
        wanted = full or (self._camera and not self._full_view())
        if wanted and not self.isVisible():
            self._resize()
            self.show()
            self.raise_()
        elif not wanted and self.isVisible():
            self.hide()
        if full and (busy or self._needs_motion()):
            if not self._timer.isActive():
                self._last_tick = time.monotonic()
                self._timer.start()
        elif self._timer.isActive():
            self._timer.stop()
        self.update()

    def _is_appearing(self, item):
        return (time.monotonic() - item.born) * 1000 < WAVE_MS

    def _needs_motion(self):
        """Algun personaje todavia no llego a su sitio."""
        for index, (number, _name) in enumerate(self._entries[:COMPACT_LIMIT]):
            item = self._items.get(number)
            if item is not None and abs(item.x - self._slot_x(index)) >= 0.5:
                return True
        return False

    # ---------- movimiento ----------

    def _tick(self):
        now = time.monotonic()
        dt = now - self._last_tick
        self._last_tick = now
        for index, (number, _name) in enumerate(self._entries[:COMPACT_LIMIT]):
            item = self._items.get(number)
            if item is not None and item.leaving is None:
                item.x = motion.approach(item.x, self._slot_x(index), dt)
        for number in [
            n for n, item in self._items.items()
            if item.leaving is not None
            and motion.is_finished((now - item.leaving) * 1000, motion.LEAVE_MS)
        ]:
            del self._items[number]
        self._refresh()

    # ---------- dibujo ----------

    def _character(self, palette, width, height):
        ratio = self.devicePixelRatioF()
        key = (palette, width, height, ratio)
        pixmap = self._pixmaps.get(key)
        if pixmap is None:
            art = renderer(palette)
            pixmap = QPixmap(max(1, int(width * ratio)), max(1, int(height * ratio)))
            if pixmap.isNull():
                return pixmap
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            art.render(painter, QRectF(0, 0, width * ratio, height * ratio))
            painter.end()
            pixmap.setDevicePixelRatio(ratio)
            self._pixmaps[key] = pixmap
        return pixmap

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        if not self._full_view():
            if self._camera:
                self._paint_camera_pill(painter, self._s())
            return
        if self._full:
            self._paint_list(painter)
        else:
            self._paint_characters(painter)

    def _paint_characters(self, painter):
        s = self._s()
        now = time.monotonic()
        positions = {number: index + 1 for index, (number, _n) in enumerate(self._entries)}
        # los que se van, debajo de los que llegan
        ordered = sorted(self._items.values(), key=lambda i: i.leaving is None)
        for item in ordered:
            if item.leaving is not None:
                scale, opacity, drop = motion.leave((now - item.leaving) * 1000)
                position = 1
            else:
                scale, opacity = motion.appear((now - item.born) * 1000)
                drop = 0.0
                position = positions.get(item.number, 2)
            self._paint_one(painter, item, position, scale, opacity, drop, s)
        if self._extra > 0:
            self._paint_chip(painter, s)
        if not self._entries and not self._items and (
            self._armed or self._camera or self._help
        ):
            self._paint_idle(painter, s)
        if self._camera:
            self._paint_camera_pill(painter, s)

    def _paint_one(self, painter, item, position, scale, opacity, drop, s):
        if opacity <= 0.0:
            return
        palette = palette_for(position)
        accent = ACCENTS.get(palette, theme.TEAL_BRIGHT)   # el color del personaje
        char_w, char_h = CHAR_W * s, CHAR_H * s
        tag_h = TAG_H * s
        slot_w = SLOT_W * s
        base_y = self.height() - BASE_PAD * s     # el suelo del personaje
        painter.save()
        painter.setOpacity(opacity)
        # el pivote es el centro de abajo del personaje con su etiqueta
        center_x = item.x + slot_w / 2
        painter.translate(center_x, base_y + drop * 18 * s)
        painter.scale(scale, scale)
        total_h = char_h + tag_h - TAG_OVERLAP * s
        top = -total_h
        pixmap = self._character(palette, int(char_w), int(char_h))
        painter.drawPixmap(int(-char_w / 2), int(top), pixmap)
        if item.leaving is None:
            self._paint_hand(painter, s, char_w, top, (time.monotonic() - item.born) * 1000, accent)

        # etiqueta con el nombre, que se achica para caber
        name_font = _font(NAME_MAX_PX * s, True)
        inner = slot_w - 26 * s
        size, text = fit_text(name_font, item.name, int(inner), int(NAME_MAX_PX * s), int(NAME_MIN_PX * s), True)
        font = _font(size, True)
        metrics = QFontMetrics(font)
        tag_w = min(slot_w, max(70 * s, metrics.horizontalAdvance(text) + 28 * s))
        tag = QRectF(-tag_w / 2, top + char_h - TAG_OVERLAP * s, tag_w, tag_h)
        border = accent
        painter.setBrush(theme.color(theme.NAVY, 0.94))
        painter.setPen(QPen(theme.color(border), 2 * s))
        painter.drawRoundedRect(tag, tag_h / 2, tag_h / 2)
        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(font)
        painter.drawText(tag, Qt.AlignCenter, text)
        painter.restore()

    def _hand_pixmap(self, color):
        found = self._hands.get(color)
        if found is None:
            found = self._hands[color] = icons.icon("hand", color, 64).pixmap(64, 64)
        return found

    def _paint_hand(self, painter, s, char_w, top, age, color):
        """La manita (en un circulo) junto a la cabeza: saluda un momento al
        aparecer y luego queda quieta."""
        size = BADGE * s
        cx = char_w * 0.40 + size * 0.05
        cy = top + size * 0.15
        wave = 0.0
        if age < WAVE_MS:
            fade = 1.0 - age / WAVE_MS
            wave = math.sin(age / 1000.0 * 2 * math.pi * 2.5) * 16 * fade
        painter.save()
        painter.translate(cx, cy + size / 2)           # pivote: abajo del circulo
        painter.rotate(wave)
        circle = QRectF(-size / 2, -size, size, size)
        painter.setBrush(theme.color(theme.NAVY, 0.96))
        painter.setPen(QPen(theme.color(color), 1.6 * s))
        painter.drawEllipse(circle)
        inner = circle.adjusted(size * 0.2, size * 0.2, -size * 0.2, -size * 0.2)
        painter.drawPixmap(inner, self._hand_pixmap(color), QRectF(0, 0, 64, 64))
        painter.restore()

    def _paint_camera_pill(self, painter, s):
        """Aviso pequeno: la camara esta encendida (no se guarda nada)."""
        font = _font(11 * s, True)
        metrics = QFontMetrics(font)
        height = 17 * s
        width = metrics.horizontalAdvance(CAMERA_TEXT) + 26 * s
        box = QRectF(PAD * s, 2 * s, width, height)
        painter.save()
        painter.setBrush(theme.color(theme.NAVY, 0.9))
        painter.setPen(QPen(theme.color(theme.MUTED), 1 * s))
        painter.drawRoundedRect(box, height / 2, height / 2)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color(theme.CORAL))
        painter.drawEllipse(QRectF(box.left() + 7 * s, box.center().y() - 3 * s, 6 * s, 6 * s))
        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(font)
        painter.drawText(
            QRectF(box.left() + 17 * s, box.top(), width - 20 * s, height),
            Qt.AlignVCenter | Qt.AlignLeft, CAMERA_TEXT,
        )
        painter.restore()

    def _paint_idle(self, painter, s):
        """Cola vacia (despues de usarla): un personaje gris y quieto."""
        char_w, char_h = CHAR_W * s, CHAR_H * s
        tag_h = TAG_H * s
        base_y = self.height() - BASE_PAD * s
        center_x = self._slot_x(0) + SLOT_W * s / 2
        top = -(char_h + tag_h - TAG_OVERLAP * s)
        painter.save()
        painter.setOpacity(0.85)
        painter.translate(center_x, base_y)
        painter.drawPixmap(int(-char_w / 2), int(top), self._character("idle", int(char_w), int(char_h)))
        font = _font(16 * s, True)
        tag_w = QFontMetrics(font).horizontalAdvance(IDLE_TEXT) + 28 * s
        tag = QRectF(-tag_w / 2, top + char_h - TAG_OVERLAP * s, tag_w, tag_h)
        painter.setBrush(theme.color(theme.NAVY, 0.94))
        painter.setPen(QPen(theme.color(theme.MUTED), 2 * s))
        painter.drawRoundedRect(tag, tag_h / 2, tag_h / 2)
        painter.setPen(theme.color(theme.MUTED))
        painter.setFont(font)
        painter.drawText(tag, Qt.AlignCenter, IDLE_TEXT)
        painter.restore()

    def _paint_chip(self, painter, s):
        x = self._slot_x(COMPACT_LIMIT) + 6 * s
        base_y = self.height() - BASE_PAD * s
        box = QRectF(x, base_y - CHIP * s - 12 * s, CHIP * s, CHIP * s)
        painter.save()
        painter.setBrush(theme.color(theme.NAVY, 0.94))
        painter.setPen(QPen(theme.color(theme.GOLD), 2 * s))
        painter.drawEllipse(box)
        painter.setPen(theme.color(theme.GOLD))
        painter.setFont(_font(15 * s, True))
        painter.drawText(box, Qt.AlignCenter, f"+{self._extra}")
        painter.restore()

    def _paint_list(self, painter):
        s = self._s()
        painter.save()
        theme.paint_card(painter, QRectF(self.rect()), alpha=0.96)
        painter.setPen(theme.color(theme.CREAM))
        painter.setFont(_font(22 * s, True))
        title = QRectF(22 * s, 8 * s, self.width() - 44 * s, LIST_HEAD * s - 12 * s)
        painter.drawText(title, Qt.AlignVCenter | Qt.AlignLeft, "Hands Up")
        count = f"{len(self._entries)}" if self._entries else ""
        painter.setPen(theme.color(theme.MUTED))
        painter.setFont(_font(16 * s))
        painter.drawText(title, Qt.AlignVCenter | Qt.AlignRight, count)

        if not self._entries:
            painter.setFont(_font(17 * s))
            body = QRectF(22 * s, LIST_HEAD * s, self.width() - 44 * s, ROW_H * s)
            painter.drawText(body, Qt.AlignVCenter | Qt.AlignLeft, "No one has raised a hand")
            painter.restore()
            return

        shown = self._entries[:LIST_MAX_ROWS]
        for index, (number, name) in enumerate(shown):
            top = (LIST_HEAD + index * ROW_H) * s
            row = QRectF(10 * s, top, self.width() - 20 * s, (ROW_H - 6) * s)
            first = index == 0
            painter.setPen(Qt.NoPen)
            painter.setBrush(theme.color(theme.GOLD if first else theme.PANEL_LINE, 1.0 if first else 0.55))
            painter.drawRoundedRect(row, 12 * s, 12 * s)
            ink = theme.NAVY if first else theme.CREAM
            # numero de lugar
            badge = QRectF(row.left() + 8 * s, row.top() + 6 * s, 26 * s, 26 * s)
            painter.setBrush(theme.color(theme.NAVY if first else theme.NAVY_HOVER))
            painter.drawEllipse(badge)
            painter.setPen(theme.color(theme.CREAM))
            painter.setFont(_font(15 * s, True))
            painter.drawText(badge, Qt.AlignCenter, str(index + 1))
            # numero de estudiante (a la derecha)
            tag = f"#{number:02d}"
            painter.setPen(theme.color(ink, 0.85))
            painter.setFont(_font(15 * s, True))
            tag_rect = QRectF(row.right() - 62 * s, row.top(), 54 * s, row.height())
            painter.drawText(tag_rect, Qt.AlignVCenter | Qt.AlignRight, tag)
            # nombre, que se achica
            name_w = row.width() - 8 * s - 34 * s - 12 * s - 62 * s
            size, text = fit_text(
                _font(20 * s, True), name, int(name_w), int(20 * s), int(12 * s), True
            )
            painter.setPen(theme.color(ink))
            painter.setFont(_font(size, True))
            name_rect = QRectF(badge.right() + 12 * s, row.top(), name_w, row.height())
            painter.drawText(name_rect, Qt.AlignVCenter | Qt.AlignLeft, text)
        if len(self._entries) > LIST_MAX_ROWS:
            more = len(self._entries) - LIST_MAX_ROWS
            top = (LIST_HEAD + LIST_MAX_ROWS * ROW_H) * s
            painter.setPen(theme.color(theme.MUTED))
            painter.setFont(_font(16 * s))
            painter.drawText(
                QRectF(22 * s, top, self.width() - 44 * s, ROW_H * s - 8 * s),
                Qt.AlignVCenter | Qt.AlignLeft, f"+{more} more",
            )
        painter.restore()
