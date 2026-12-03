import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QWidget

from interface.screens import classroom_screen
from modules.vocabulary.vocabulary_manager import IDLE, SPOTLIGHT, VocabularySession
from modules.vocabulary.vocabulary_timeline import (
    SLIDE_SECONDS,
    slide_frame,
    slide_progress,
    spotlight_frame,
)

FAST_MS = 16    # unos 60 cuadros por segundo mientras algo se anima
SLOW_MS = 100   # el resto del tiempo basta con mirar de vez en cuando
MAX_CARD_PIXMAPS = 10  # tarjetas grandes ya dibujadas que se guardan en memoria

# ---- colores (los mismos de Hey Cam) ----
NAVY = QColor("#12263A")
TEAL = QColor("#1F8A8A")
CREAM = QColor("#FAF6EC")
SOFT = QColor("#B8C7D6")
PLACEHOLDER = QColor("#1B3652")

# ---- medidas ----
CARD_W, CARD_H = 1000.0, 790.0      # tamaño de diseño de la tarjeta grande
CARD_RENDER_SCALE = 1.5             # se dibuja a más resolución y luego se reduce
AMBIENT_SIZE = (560, 150)           # widget pequeño con definición y ejemplo
COMPACT_SIZE = (360, 100)           # widget pequeño sin definición ni ejemplo
AMBIENT_TOP_MARGIN = 24             # separación del borde de arriba por defecto

BASE_FAMILY = "Segoe UI"

# Banderas de texto (se combinan como números enteros)
SINGLE_LINE_CENTER = Qt.AlignCenter.value | Qt.TextSingleLine.value
SINGLE_LINE_LEFT = Qt.AlignLeft.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
SINGLE_LINE_RIGHT = Qt.AlignRight.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
WRAP_CENTER = Qt.AlignHCenter.value | Qt.AlignTop.value | Qt.TextWordWrap.value
WRAP_LEFT = Qt.AlignLeft.value | Qt.AlignTop.value | Qt.TextWordWrap.value


# ---------- utilidades de dibujo ----------


def make_font(pixel_size, bold=False, italic=False):
    font = QFont(BASE_FAMILY)
    font.setPixelSize(int(pixel_size))
    font.setBold(bold)
    font.setItalic(italic)
    return font


def fitted_font(text, rect, flags, max_px, min_px, bold=False, italic=False):
    """La letra más grande (entre max_px y min_px) con la que el texto cabe."""
    target = rect.toRect()
    size = int(max_px)
    while True:
        font = make_font(size, bold, italic)
        box = QFontMetrics(font).boundingRect(target, flags, text)
        fits = box.height() <= target.height() and box.width() <= target.width()
        if fits or size <= min_px:
            return font
        size -= 2


def elide(text, font, width):
    return QFontMetrics(font).elidedText(text, Qt.ElideRight, int(width))


def draw_text(painter, text, rect, flags, font, color):
    painter.setFont(font)
    painter.setPen(color)
    painter.drawText(rect, flags, text)


def draw_cover(painter, image, rect, radius):
    """Dibuja la imagen llenando el rectángulo (recortada), con esquinas
    redondeadas. Sin imagen, deja un fondo liso."""
    painter.save()
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.setClipPath(path)
    if image is None:
        painter.fillRect(rect, PLACEHOLDER)
    else:
        scale = max(rect.width() / image.width(), rect.height() / image.height())
        width, height = image.width() * scale, image.height() * scale
        target = QRectF(
            rect.center().x() - width / 2,
            rect.center().y() - height / 2,
            width,
            height,
        )
        painter.drawImage(target, image)
    painter.restore()

def draw_contain(painter, image, rect, radius):
    """Dibuja la imagen COMPLETA dentro del rectángulo (sin recortar), centrada
    y con esquinas redondeadas. Lo que sobra a los lados o arriba queda con el
    fondo liso. Sin imagen, deja solo el fondo."""
    painter.save()
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    painter.setClipPath(path)
    painter.fillRect(rect, PLACEHOLDER)
    if image is not None and image.width() > 0 and image.height() > 0:
        scale = min(rect.width() / image.width(), rect.height() / image.height())
        width, height = image.width() * scale, image.height() * scale
        target = QRectF(
            rect.center().x() - width / 2,
            rect.center().y() - height / 2,
            width,
            height,
        )
        painter.drawImage(target, image)
    painter.restore()

class ImageCache:
    """Imágenes ya cargadas del disco, para no leerlas en cada cuadro."""

    def __init__(self):
        self._images = {}

    def get(self, path):
        if not path:
            return None
        if path not in self._images:
            image = QImage(path)
            self._images[path] = None if image.isNull() else image
        return self._images[path]


# ---------- la tarjeta grande (Spotlight) ----------


def paint_card(painter, entry, images):
    """Dibuja la tarjeta grande en un lienzo de 1000 x 790."""
    card = QRectF(0, 0, CARD_W, CARD_H)
    painter.setPen(QPen(TEAL, 4))
    painter.setBrush(NAVY)
    painter.drawRoundedRect(card.adjusted(2, 2, -2, -2), 36, 36)

    # La imagen se ve COMPLETA, sin recortar: puede traer texto que importa
    draw_contain(painter, images.get(entry.image_path), QRectF(24, 24, 952, 480), 24)

    word = entry.word.upper()
    rect = QRectF(40, 516, 920, 100)
    font = fitted_font(word, rect, SINGLE_LINE_CENTER, 84, 36, bold=True)
    draw_text(painter, word, rect, SINGLE_LINE_CENTER, font, CREAM)

    if entry.example:
        text = f"\u201c{entry.example}\u201d"
        rect = QRectF(60, 620, 880, 78)
        font = fitted_font(text, rect, WRAP_CENTER, 36, 20, italic=True)
        draw_text(painter, text, rect, WRAP_CENTER, font, CREAM)

    if entry.definition:
        rect = QRectF(60, 702, 880, 70)
        font = fitted_font(entry.definition, rect, WRAP_CENTER, 30, 18)
        draw_text(painter, entry.definition, rect, WRAP_CENTER, font, SOFT)


def render_card(entry, images):
    """La tarjeta grande ya dibujada. Se hace una sola vez por palabra y luego
    solo se escala, así la animación es ligera."""
    pixmap = QPixmap(int(CARD_W * CARD_RENDER_SCALE), int(CARD_H * CARD_RENDER_SCALE))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.scale(CARD_RENDER_SCALE, CARD_RENDER_SCALE)
    paint_card(painter, entry, images)
    painter.end()
    return pixmap


class SpotlightCard(QWidget):
    """Ventana de la tarjeta grande. No se puede hacer clic en ella ni le quita
    el teclado a la presentación. La posición y el tamaño los pone quien la usa."""

    def __init__(self):
        super().__init__()
        self._pixmap = None
        self._alpha = 0.0
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Vocabulary card")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )

    def set_state(self, pixmap, alpha):
        self._pixmap = pixmap
        self._alpha = alpha
        self.update()

    def paintEvent(self, event):
        if self._pixmap is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.setOpacity(self._alpha)
        painter.drawPixmap(
            QRectF(self.rect()), self._pixmap, QRectF(self._pixmap.rect())
        )


# ---------- el widget pequeño (Ambient y Compact) ----------


def paint_ambient_content(painter, size, entry, compact, images):
    """Imagen y textos de una palabra dentro del widget pequeño."""
    width, _height = size
    if compact:
        draw_cover(painter, images.get(entry.image_path), QRectF(10, 10, 80, 80), 14)
        rect = QRectF(104, 12, width - 104 - 14, 46)
        font = fitted_font(entry.word, rect, SINGLE_LINE_LEFT, 28, 16, bold=True)
        text = elide(entry.word, font, rect.width())
        draw_text(painter, text, rect, SINGLE_LINE_LEFT, font, CREAM)
        return

    draw_cover(painter, images.get(entry.image_path), QRectF(12, 12, 126, 126), 18)
    text_x = 154
    text_width = width - text_x - 16

    rect = QRectF(text_x, 12, text_width - 80, 46)
    font = fitted_font(entry.word, rect, SINGLE_LINE_LEFT, 30, 16, bold=True)
    text = elide(entry.word, font, rect.width())
    draw_text(painter, text, rect, SINGLE_LINE_LEFT, font, CREAM)

    if entry.definition:
        rect = QRectF(text_x, 60, text_width, 44)
        font = fitted_font(entry.definition, rect, WRAP_LEFT, 17, 11)
        draw_text(painter, entry.definition, rect, WRAP_LEFT, font, SOFT)

    if entry.example:
        text = f"\u201c{entry.example}\u201d"
        rect = QRectF(text_x, 106, text_width, 32)
        font = fitted_font(text, rect, WRAP_LEFT, 15, 11, italic=True)
        draw_text(painter, text, rect, WRAP_LEFT, font, CREAM)


class AmbientWidget(QWidget):
    """Widget pequeño con la palabra actual. Se puede arrastrar y avisa
    cuando se suelta en otro lugar (on_moved), para recordar la posición."""

    def __init__(self, images):
        super().__init__()
        self._images = images
        self._compact = False
        self._alpha = 1.0
        self._entry = None
        self._old_entry = None
        self._slide = None
        self._progress = (0, 0)
        self._cx = 0.0        # centro horizontal
        self._top = 0.0       # borde de arriba
        self._placing = False
        self.on_moved = None  # función(cx, top)
        self._last_saved = (0.0, 0.0)  # última posición puesta o avisada

        self._moved_timer = QTimer(self)
        self._moved_timer.setSingleShot(True)
        self._moved_timer.setInterval(500)
        self._moved_timer.timeout.connect(self._notify_moved)

        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Vocabulary")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.resize(*AMBIENT_SIZE)

    # ---------- posición ----------

    def place(self, cx, top):
        self._cx, self._top = float(cx), float(top)
        self._last_saved = (self._cx, self._top)
        self._apply_geometry()

    def _apply_geometry(self):
        width, height = COMPACT_SIZE if self._compact else AMBIENT_SIZE
        self._placing = True
        right = self._cx + AMBIENT_SIZE[0] / 2  # borde derecho fijo
        self.setGeometry(int(right - width), int(self._top), width, height)
        self._placing = False

    def center_point(self):
        right = self._cx + AMBIENT_SIZE[0] / 2
        return QPointF(right - self.width() / 2, self._top + self.height() / 2)
    
    def set_compact(self, compact):
        if compact != self._compact:
            self._compact = compact
            self._apply_geometry()  # conserva el centro y el borde de arriba

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._placing:
            return
        self._cx = self.x() + self.width() - AMBIENT_SIZE[0] / 2
        self._top = float(self.y())
        self._moved_timer.start()  # avisa medio segundo después de dejar de moverlo

    def _notify_moved(self):
        # Solo cuenta si de verdad se movió (no al mostrarse por primera vez)
        if (
            abs(self._cx - self._last_saved[0]) < 2
            and abs(self._top - self._last_saved[1]) < 2
        ):
            return
        self._last_saved = (self._cx, self._top)
        if self.on_moved is not None:
            self.on_moved(self._cx, self._top)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)

    # ---------- dibujo ----------

    def set_state(self, entry, old_entry, slide, progress, alpha):
        self._entry = entry
        self._old_entry = old_entry
        self._slide = slide
        self._progress = progress
        self._alpha = alpha
        self.update()

    def _paint_content(self, painter, entry, offset, alpha):
        painter.save()
        painter.setOpacity(self._alpha * alpha)
        painter.translate(offset, 0)
        size = (self.width(), self.height())
        paint_ambient_content(painter, size, entry, self._compact, self._images)
        painter.restore()

    def paintEvent(self, event):
        if self._entry is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setOpacity(self._alpha)
        painter.setPen(QPen(TEAL, 2))
        painter.setBrush(QColor(18, 38, 58, 245))
        painter.drawRoundedRect(rect, 22, 22)

        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 22, 22)
        painter.setClipPath(clip)
        if self._slide is not None and self._old_entry is not None:
            width = self.width()
            self._paint_content(
                painter, self._old_entry,
                self._slide.old_offset * width, self._slide.old_alpha,
            )
            self._paint_content(
                painter, self._entry,
                self._slide.new_offset * width, self._slide.new_alpha,
            )
        else:
            self._paint_content(painter, self._entry, 0, 1.0)
        painter.restore()

        done, total = self._progress
        painter.setOpacity(self._alpha)
        if self._compact:
            progress_rect, flags = QRectF(104, 62, 200, 24), SINGLE_LINE_LEFT
        else:
            progress_rect, flags = QRectF(self.width() - 86, 16, 72, 22), SINGLE_LINE_RIGHT
        draw_text(painter, f"{done} of {total}", progress_rect, flags, make_font(13), SOFT)


# ---------- quien lo maneja todo ----------


class VocabularyDisplay:
    """Junta la sesión (qué palabra toca) con las dos ventanas.

    Si se pasa una sesión propia, debe usar el mismo reloj que 'clock'.
    """

    def __init__(self, session=None, clock=time.monotonic):
        self._clock = clock
        self.session = session if session is not None else VocabularySession(clock)
        self.images = ImageCache()
        self.card = SpotlightCard()
        self.ambient = AmbientWidget(self.images)
        self.on_ambient_moved = None  # función(cx, top)
        self.ambient.on_moved = self._ambient_moved
        self._card_pixmaps = {}
        self._positioned = False
        self._presenting = True  # False: oculto a los estudiantes

        self._timer = QTimer()
        self._timer.setInterval(FAST_MS)
        self._timer.timeout.connect(self._tick)

    # ---------- posición del widget pequeño ----------

    def set_ambient_position(self, cx, top):
        """Usa una posición recordada, si todavía cae dentro de alguna pantalla."""
        x, y = int(cx), int(top) + 20
        visible = any(
            screen.availableGeometry().contains(x, y)
            for screen in QGuiApplication.screens()
        )
        if visible:
            self.ambient.place(cx, top)
            self._positioned = True

    def _ensure_position(self):
        if not self._positioned:
            area = classroom_screen().availableGeometry()
            self.ambient.place(
                area.right() - AMBIENT_SIZE[0] / 2 - AMBIENT_TOP_MARGIN,
                area.top() + AMBIENT_TOP_MARGIN,
            )
            self._positioned = True

    def _ambient_moved(self, cx, top):
        if self.on_ambient_moved is not None:
            self.on_ambient_moved(cx, top)

    # ---------- acciones ----------

    def add(self, entry):
        """Agrega una palabra y la muestra en grande."""
        self.images.get(entry.image_path)   # carga la imagen antes de animar
        self._card_pixmap(entry)            # y dibuja la tarjeta una sola vez
        self._ensure_position()
        self.session.add(entry)
        self._start()

    def update(self, entry):
        """Cambia los datos de una palabra que ya está (por ejemplo su imagen)
        y la muestra en grande otra vez."""
        self.images.get(entry.image_path)   # carga la imagen antes de animar
        self._card_pixmap(entry)            # y dibuja la tarjeta una sola vez
        self._ensure_position()
        self.session.update(entry)
        self._start()

    def next(self):
        self.session.next()
        self._start()

    def previous(self):
        self.session.previous()
        self._start()

    def pause(self):
        self.session.pause()

    def resume(self):
        self.session.resume()

    def repeat(self):
        self.session.repeat_example()
        self._start()

    def set_compact(self, compact):
        self.session.set_compact(compact)
        self.ambient.set_compact(self.session.compact)
        self._start()

    def remove(self):
        removed = self.session.remove()
        self._start()
        return removed

    def new_session(self):
        self.session.new_session()
        self._start()

    def set_presenting(self, presenting):
        """Muestra u oculta el vocabulario en la pantalla de los
        estudiantes. Ocultarlo no detiene la sesión: sigue por detrás."""
        self._presenting = bool(presenting)
        if self.session.phase != IDLE:
            self._tick()

    def hide(self):
        self._timer.stop()
        self.card.hide()
        self.ambient.hide()

    def shutdown(self):
        self.hide()
        self.card.close()
        self.ambient.close()

    # ---------- animación ----------

    def _card_pixmap(self, entry):
        if entry not in self._card_pixmaps:
            if len(self._card_pixmaps) >= MAX_CARD_PIXMAPS:
                # Cada tarjeta dibujada pesa varios MB: se descarta la más antigua
                self._card_pixmaps.pop(next(iter(self._card_pixmaps)))
            self._card_pixmaps[entry] = render_card(entry, self.images)
        return self._card_pixmaps[entry]

    def _start(self):
        self._timer.setInterval(FAST_MS)
        self._tick()
        if self.session.phase != IDLE:
            self._timer.start()

    def _tick(self):
        session = self.session
        session.tick()

        if session.phase == IDLE:
            self.hide()
            return

        if not self._presenting:  # oculto a los estudiantes: la sesión sigue
            self.card.hide()
            self.ambient.hide()
            if self._timer.interval() != SLOW_MS:
                self._timer.setInterval(SLOW_MS)
            return

        entry = session.current()
        elapsed = self._clock() - session.changed_at
        animating = False

        if session.phase == SPOTLIGHT:
            frame = spotlight_frame(elapsed, session.spotlight_seconds)
            self._show_card(entry, frame)
            if frame.handoff_alpha > 0:
                self._show_widget(entry, frame.handoff_alpha)
            else:
                self.ambient.hide()
            animating = True
        else:
            self.card.hide()
            old, slide = None, None
            previous = session.previous_index
            in_slide = (
                session.change_kind in ("rotate", "navigate")
                and previous is not None
                and 0 <= previous < len(session.entries)
                and elapsed < SLIDE_SECONDS
            )
            if in_slide:
                old = session.entries[previous]
                slide = slide_frame(slide_progress(elapsed))
                animating = True
            self._show_widget(entry, 1.0, old, slide)

        wanted = FAST_MS if animating else SLOW_MS
        if self._timer.interval() != wanted:
            self._timer.setInterval(wanted)

    def _show_widget(self, entry, alpha, old=None, slide=None):
        self.ambient.set_compact(self.session.compact)
        self.ambient.set_state(entry, old, slide, self.session.position(), alpha)
        if not self.ambient.isVisible():
            self.ambient.show()
            self.ambient.raise_()

    def _show_card(self, entry, frame):
        area = classroom_screen().availableGeometry()
        base_w = min(area.width() * 0.6, 1100.0)
        base_h = base_w * CARD_H / CARD_W
        limit = area.height() * 0.8
        if base_h > limit:
            base_h = limit
            base_w = base_h * CARD_W / CARD_H

        # Al final, la tarjeta se encoge hasta el tamaño del widget pequeño y
        # viaja hasta donde está
        target = self.ambient.center_point()
        final_scale = self.ambient.width() / base_w
        scale = frame.scale * (1.0 + (final_scale - 1.0) * frame.travel)
        center_x = area.center().x() + (target.x() - area.center().x()) * frame.travel
        center_y = area.center().y() + (target.y() - area.center().y()) * frame.travel
        width, height = base_w * scale, base_h * scale

        self.card.setGeometry(
            int(center_x - width / 2),
            int(center_y - height / 2),
            max(1, int(width)),
            max(1, int(height)),
        )
        self.card.set_state(self._card_pixmap(entry), frame.alpha)
        if not self.card.isVisible():
            self.card.show()
            self.card.raise_()