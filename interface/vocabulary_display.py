import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
)
from PySide6.QtWidgets import QWidget

from core.example_highlight import find_word
from core.layout import fit_in_main
from core.professions import profession_title
from core.placement import inside, settle, top_right
from core.vocab_card_layout import card_layout
from core.word_grid import CELL_H, CELL_W, best_grid, cell_rects, show_details
from interface import theme
from interface.backdrop import Backdrop
from interface.icons import paint_icon
from interface.screens import classroom_area, classroom_scale, classroom_screen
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


# Las dos filas de la tarjeta grande (Definition y Example)
ROW_FILL = QColor("#173350")
ROW_BORDER = QColor(31, 138, 138, 170)
MARK_COLOR = QColor(theme.GOLD)   # subrayado de la palabra en el ejemplo

# Banderas de texto (se combinan como números enteros)
SINGLE_LINE_CENTER = Qt.AlignCenter.value | Qt.TextSingleLine.value
SINGLE_LINE_LEFT = Qt.AlignLeft.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
SINGLE_LINE_RIGHT = Qt.AlignRight.value | Qt.AlignVCenter.value | Qt.TextSingleLine.value
WRAP_CENTER = Qt.AlignHCenter.value | Qt.AlignTop.value | Qt.TextWordWrap.value
WRAP_LEFT = Qt.AlignLeft.value | Qt.AlignTop.value | Qt.TextWordWrap.value


# ---------- utilidades de dibujo ----------


def make_font(pixel_size, bold=False, italic=False):
    font = QFont(theme.FONT_FAMILY)  # la letra se elige al arrancar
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


def draw_fitted_doc(painter, text, rect, color, max_px, min_px, italic=False, mark=None):
    """Texto en varias líneas, alineado a la izquierda y centrado a lo alto,
    con la letra más grande que quepa. 'mark' = (inicio, fin) de una parte que
    se pone en negrita y subrayada en dorado."""
    doc = QTextDocument()
    doc.setDocumentMargin(0)
    size = int(max_px)
    while True:
        doc.setDefaultFont(make_font(size, italic=italic))
        doc.setPlainText(text)
        doc.setTextWidth(rect.width())
        base = QTextCharFormat()
        base.setForeground(QBrush(color))
        cursor = QTextCursor(doc)
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.mergeCharFormat(base)
        if mark:
            cursor.setPosition(mark[0])
            cursor.setPosition(mark[1], QTextCursor.MoveMode.KeepAnchor)
            marked = QTextCharFormat()
            marked.setFontWeight(700)
            marked.setFontUnderline(True)
            marked.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SingleUnderline)
            marked.setUnderlineColor(MARK_COLOR)
            cursor.mergeCharFormat(marked)
        height = doc.size().height()
        if height <= rect.height() or size <= min_px:
            break
        size -= 2
    painter.save()
    painter.translate(rect.left(), rect.top() + max(0.0, (rect.height() - height) / 2))
    doc.drawContents(painter, QRectF(0, 0, rect.width(), height))
    painter.restore()


def paint_info_row(painter, rect, icon_name, icon_color, label, text, italic=False, mark=None):
    """Una fila de la tarjeta: icono, etiqueta en negrita y el texto."""
    painter.setPen(QPen(ROW_BORDER, 2))
    painter.setBrush(ROW_FILL)
    painter.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 24, 24)

    icon = 40
    paint_icon(
        painter,
        QRectF(rect.left() + 24, rect.center().y() - icon / 2, icon, icon),
        icon_name,
        icon_color,
    )
    label_rect = QRectF(rect.left() + 84, rect.top(), 190, rect.height())
    draw_text(painter, label, label_rect, SINGLE_LINE_LEFT, make_font(30, bold=True), CREAM)

    text_rect = QRectF(rect.left() + 290, rect.top() + 8, rect.width() - 290 - 24, rect.height() - 16)
    draw_fitted_doc(painter, text, text_rect, CREAM, 30, 18, italic=italic, mark=mark)


def paint_card(painter, entry, images):
    """Dibuja la tarjeta grande en un lienzo de 1000 x 790: la imagen, la
    palabra y sus filas: Definition, Example (con la palabra subrayada) y, en
    las carreras, Title (el titulo de quien la ejerce)."""
    card = QRectF(0, 0, CARD_W, CARD_H)
    painter.setPen(QPen(TEAL, 4))
    painter.setBrush(NAVY)
    painter.drawRoundedRect(card.adjusted(2, 2, -2, -2), 36, 36)

    rows = []
    if entry.definition:
        rows.append(("book-open", theme.GOLD, "Definition:", entry.definition, False, None))
    if entry.example:
        found = find_word(entry.example, entry.word)
        mark = (found[0] + 1, found[1] + 1) if found else None  # +1: la comilla de apertura
        rows.append((
            "message-circle-more",
            theme.TEAL_BRIGHT,
            "Example:",
            f"\u201c{entry.example}\u201d",
            True,
            mark,
        ))
    title = profession_title(entry.word, getattr(entry, "category", ""))
    if title and title != " ".join(entry.word.lower().split()):  # «streamer» ya es el título
        rows.append(("briefcase", theme.GOLD, "Title:", title, False, None))
    layout = card_layout(len(rows))

    # La imagen se ve COMPLETA, sin recortar: puede traer texto que importa
    draw_contain(
        painter,
        images.get(entry.image_path),
        QRectF(24, 24, 952, layout.image_height),
        24,
    )

    word = entry.word.upper()
    rect = QRectF(40, layout.word_top, 920, layout.word_height)
    font = fitted_font(word, rect, SINGLE_LINE_CENTER, 80, 36, bold=True)
    draw_text(painter, word, rect, SINGLE_LINE_CENTER, font, CREAM)

    top = layout.rows_top
    for icon_name, icon_color, label, text, italic, mark in rows:
        paint_info_row(
            painter,
            QRectF(24, top, 952, layout.row_height),
            icon_name,
            icon_color,
            label,
            text,
            italic,
            mark,
        )
        top += layout.row_step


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
    try:
        paint_card(painter, entry, images)
    finally:
        painter.end()   # si algo falla al dibujar, el pincel igual se cierra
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
        self._scale = 1.0     # escala de la pantalla del aula (core/scale.py)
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
        self._scale = classroom_scale()
        width, height = scaled(
            COMPACT_SIZE if self._compact else AMBIENT_SIZE, self._scale
        )
        self._placing = True
        right = self._cx + scaled(AMBIENT_SIZE, self._scale)[0] / 2  # borde derecho fijo
        self.setGeometry(int(right - width), int(self._top), width, height)
        self._placing = False

    def center_point(self):
        right = self._cx + scaled(AMBIENT_SIZE, self._scale)[0] / 2
        return QPointF(right - self.width() / 2, self._top + self.height() / 2)
    
    def set_compact(self, compact):
        if compact != self._compact:
            self._compact = compact
            self._apply_geometry()  # conserva el centro y el borde de arriba

    def moveEvent(self, event):
        super().moveEvent(event)
        if self._placing:
            return
        self._cx = self.x() + self.width() - scaled(AMBIENT_SIZE, self._scale)[0] / 2
        self._top = float(self.y())
        self._moved_timer.start()  # avisa medio segundo después de dejar de moverlo

    def _snap_to_margin(self):
        """Al soltarlo cerca de un borde de la pantalla del aula, se pega al
        margen de siempre. Si lo dejaron en otra pantalla, no se toca."""
        area = classroom_area()
        if not inside(area, int(self._cx), int(self._top) + 20):
            return
        full_w, full_h = scaled(AMBIENT_SIZE, self._scale)
        half = full_w / 2
        x, y = settle(self._cx - half, self._top, full_w, full_h, area)
        if abs(x + half - self._cx) >= 1 or abs(y - self._top) >= 1:
            self.place(x + half, y)

    def _notify_moved(self):
        # Solo cuenta si de verdad se movió (no al mostrarse por primera vez)
        if (
            abs(self._cx - self._last_saved[0]) < 2
            and abs(self._top - self._last_saved[1]) < 2
        ):
            return
        self._snap_to_margin()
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
        size = (self.width() / self._scale, self.height() / self._scale)
        paint_ambient_content(painter, size, entry, self._compact, self._images)
        painter.restore()

    def paintEvent(self, event):
        if self._entry is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.scale(self._scale, self._scale)  # se dibuja a tamaño de diseño
        design_w = self.width() / self._scale

        rect = QRectF(0, 0, design_w, self.height() / self._scale).adjusted(1, 1, -1, -1)
        painter.setOpacity(self._alpha)
        painter.setPen(QPen(TEAL, 2))
        painter.setBrush(QColor(18, 38, 58, 245))
        painter.drawRoundedRect(rect, 22, 22)

        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 22, 22)
        painter.setClipPath(clip)
        if self._slide is not None and self._old_entry is not None:
            width = design_w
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
            progress_rect, flags = QRectF(design_w - 86, 16, 72, 22), SINGLE_LINE_RIGHT
        draw_text(painter, f"{done} of {total}", progress_rect, flags, make_font(13), SOFT)


# ---------- la lista de palabras de hoy (repaso) ----------

LIST_PAD = 28                # margen dentro de la tarjeta
LIST_TITLE_H = 76            # alto de la franja del título
CELL_FILL = QColor("#17304A")


def paint_word_cell(painter, entry, images, details):
    """Una palabra en su casilla, en un lienzo de CELL_W x CELL_H. Con 'details'
    lleva también la definición; si no, la imagen ocupa más sitio."""
    painter.setPen(Qt.NoPen)
    painter.setBrush(CELL_FILL)
    painter.drawRoundedRect(QRectF(0, 0, CELL_W, CELL_H), 18, 18)

    image_height = 190.0 if details else 250.0
    draw_contain(
        painter, images.get(entry.image_path),
        QRectF(8, 8, CELL_W - 16, image_height), 12,
    )
    word_top = 8 + image_height + 6
    rect = QRectF(12, word_top, CELL_W - 24, 50 if details else 54)
    font = fitted_font(entry.word, rect, SINGLE_LINE_CENTER, 40, 16, bold=True)
    text = elide(entry.word, font, rect.width())
    draw_text(painter, text, rect, SINGLE_LINE_CENTER, font, CREAM)

    if details and entry.definition:
        top = word_top + 52
        rect = QRectF(14, top, CELL_W - 28, CELL_H - top - 8)
        font = fitted_font(entry.definition, rect, WRAP_CENTER, 22, 12)
        draw_text(painter, entry.definition, rect, WRAP_CENTER, font, SOFT)


def paint_word_list(painter, entries, size, images):
    """La tarjeta de repaso: todas las palabras de hoy en una sola página."""
    width, height = size
    painter.setPen(QPen(TEAL, 4))
    painter.setBrush(NAVY)
    painter.drawRoundedRect(QRectF(2, 2, width - 4, height - 4), 36, 36)

    title = QRectF(LIST_PAD + 8, 16, width * 0.6, LIST_TITLE_H - 16)
    draw_text(
        painter, "Words of today", title, SINGLE_LINE_LEFT,
        make_font(40, bold=True), CREAM,
    )
    count = len(entries)
    label = f"{count} word" if count == 1 else f"{count} words"
    counter = QRectF(width * 0.6, 16, width * 0.4 - LIST_PAD - 8, LIST_TITLE_H - 16)
    draw_text(painter, label, counter, SINGLE_LINE_RIGHT, make_font(28), SOFT)

    area_width = width - 2 * LIST_PAD
    area_height = height - LIST_TITLE_H - LIST_PAD
    grid = best_grid(count, area_width, area_height)
    details = show_details(grid)
    for entry, (x, y, _w, _h) in zip(
        entries, cell_rects(grid, count, area_width, area_height)
    ):
        painter.save()
        painter.translate(LIST_PAD + x, LIST_TITLE_H + y)
        painter.scale(grid.scale, grid.scale)
        paint_word_cell(painter, entry, images, details)
        painter.restore()


def render_word_list(entries, size, images):
    """La tarjeta de repaso ya dibujada: se hace una sola vez al mostrarla."""
    width, height = size
    pixmap = QPixmap(int(width * CARD_RENDER_SCALE), int(height * CARD_RENDER_SCALE))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.scale(CARD_RENDER_SCALE, CARD_RENDER_SCALE)
    paint_word_list(painter, entries, size, images)
    painter.end()
    return pixmap


class WordListCard(QWidget):
    """Ventana de la lista de palabras de hoy. No se puede hacer clic en ella ni
    le quita el teclado a la presentación. Se cierra con la voz o desde el panel."""

    TOP_MARGIN = 80      # deja libre arriba la insignia y el timer
    BOTTOM_MARGIN = 40

    def __init__(self):
        super().__init__()
        self._pixmap = None
        # La foto difuminada detrás de la lista; los clics la atraviesan
        self._backdrop = Backdrop(click_through=True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Word list")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )

    def show_entries(self, entries, images):
        area = classroom_screen().availableGeometry()
        width = int(area.width() * 0.92)
        top_margin = round(self.TOP_MARGIN * classroom_scale())  # libre arriba: insignia y timer
        height = area.height() - top_margin - self.BOTTOM_MARGIN
        self._pixmap = render_word_list(entries, (width, height), images)
        self.setGeometry(
            area.x() + (area.width() - width) // 2,
            area.y() + top_margin,
            width,
            height,
        )
        self._backdrop.show_over(exclude=(self,))
        self.show()
        self.raise_()
        self.update()

    def hideEvent(self, event):
        self._backdrop.hide()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._backdrop.hide()
        super().closeEvent(event)

    def paintEvent(self, event):
        if self._pixmap is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(
            QRectF(self.rect()), self._pixmap, QRectF(self._pixmap.rect())
        )


def scaled(size, scale):
    """(ancho, alto) de diseño a la escala de la pantalla (core/scale.py)."""
    return round(size[0] * scale), round(size[1] * scale)


def default_ambient_position():
    """(centro, borde de arriba) del widget pequeño en su sitio de siempre:
    arriba a la derecha de la pantalla del aula, a la escala de esa pantalla."""
    width, _height = scaled(AMBIENT_SIZE, classroom_scale())
    x, y = top_right(classroom_area(), width)
    return x + width / 2, y


# ---------- elegir entre palabras parecidas ----------

CHOICE_H = 200
CHOICE_PAD = 28


def paint_choices(painter, options, size):
    """Opciones numeradas en una fila: 1 work   2 world   3 walk ..."""
    width, height = size
    painter.setPen(QPen(TEAL, 4))
    painter.setBrush(NAVY)
    painter.drawRoundedRect(QRectF(2, 2, width - 4, height - 4), 32, 32)

    title = QRectF(CHOICE_PAD, 14, width - 2 * CHOICE_PAD, 52)
    draw_text(
        painter, "Which word do you mean?", title, SINGLE_LINE_CENTER,
        make_font(34, bold=True), CREAM,
    )
    count = max(1, len(options))
    slot = (width - 2 * CHOICE_PAD) / count
    for index, word in enumerate(options):
        left = CHOICE_PAD + index * slot
        circle = QRectF(left + 10, 92, 68, 68)
        painter.setPen(Qt.NoPen)
        painter.setBrush(TEAL)
        painter.drawEllipse(circle)
        draw_text(
            painter, str(index + 1), circle, SINGLE_LINE_CENTER,
            make_font(36, bold=True), CREAM,
        )
        rect = QRectF(left + 90, 88, slot - 100, 76)
        font = fitted_font(word, rect, SINGLE_LINE_LEFT, 46, 18, bold=True)
        draw_text(
            painter, elide(word, font, rect.width()), rect, SINGLE_LINE_LEFT,
            font, CREAM,
        )


class ChoiceCard(QWidget):
    """Ventana con las opciones numeradas. No recibe clics ni toma el teclado:
    se responde con la voz ('option two')."""

    def __init__(self):
        super().__init__()
        self._options = []
        self._scale = 1.0     # escala de la pantalla del aula (core/scale.py)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle("Hey Cam - Which word?")
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )

    def show_options(self, options):
        self._options = list(options)
        area = classroom_screen().availableGeometry()
        self._scale = classroom_scale()
        # Justo debajo de la banda de arriba: no tapa el widget de vocabulario
        x, y, width, height = fit_in_main(
            classroom_area(),
            min(int(area.width() * 0.8), round(1500 * self._scale)),
            round(CHOICE_H * self._scale),
            top_aligned=True,
            scale=self._scale,
        )
        self.setGeometry(x, y, width, height)
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        if not self._options:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        painter.scale(self._scale, self._scale)  # se dibuja a tamaño de diseño
        paint_choices(
            painter, self._options,
            (self.width() / self._scale, self.height() / self._scale),
        )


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
        self.word_list = WordListCard()
        self._list_open = False  # la lista de palabras de hoy está abierta
        self.choice_card = ChoiceCard()
        self._choices = None     # opciones a la vista, o None

        self._timer = QTimer()
        self._timer.setInterval(FAST_MS)
        self._timer.timeout.connect(self._tick)

    # ---------- posición del widget pequeño ----------

    def set_ambient_position(self, cx, top):
        """Usa una posición recordada, si todavía cae dentro de la pantalla del
        aula, y la acomoda para que el widget nunca quede cortado por el borde."""
        area = classroom_area()
        if not inside(area, int(cx), int(top) + 20):
            return
        full_w, full_h = scaled(AMBIENT_SIZE, classroom_scale())
        half = full_w / 2
        x, y = settle(cx - half, top, full_w, full_h, area)
        self.ambient.place(x + half, y)
        self._positioned = True

    def _ensure_position(self):
        if not self._positioned:
            width, _height = scaled(AMBIENT_SIZE, classroom_scale())
            x, y = top_right(classroom_area(), width)
            self.ambient.place(x + width / 2, y)
            self._positioned = True

    def place_ambient(self, cx, top):
        """Pone el widget pequeño en una posición (centro, borde de arriba)."""
        self.ambient.place(cx, top)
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
        self._start(keep_list=True)  # la lista de palabras no se cierra por esto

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
        if self._choices:
            if self._presenting:
                self._draw_choices()
            else:
                self.choice_card.hide()
        if self.session.phase != IDLE:
            self._tick()

    def show_choices(self, options):
        """Muestra a los estudiantes las opciones numeradas (palabras parecidas).
        No toca la sesión: las opciones no son una palabra de la clase."""
        self._choices = list(options)
        self._draw_choices()

    def hide_choices(self):
        self._choices = None
        self.choice_card.hide()

    def _draw_choices(self):
        if self._presenting and self._choices:
            self.choice_card.show_options(self._choices)

    def show_word_list(self):
        """Muestra a los estudiantes todas las palabras de hoy (para repasar).
        Devuelve cuántas son; con 0 no hace nada. La palabra actual y la sesión
        no cambian: al cerrar la lista vuelve el widget pequeño."""
        count = len(self.session.entries)
        if count == 0:
            return 0
        self._list_open = True
        self._draw_word_list()
        self._tick()
        return count

    def hide_word_list(self):
        self._list_open = False
        self.word_list.hide()
        self._tick()

    def _draw_word_list(self):
        if self._presenting and self.session.entries:
            self.word_list.show_entries(list(self.session.entries), self.images)

    def hide(self):
        self._list_open = False
        self.word_list.hide()
        self._timer.stop()
        self.card.hide()
        self.ambient.hide()

    def shutdown(self):
        self.hide()
        self.card.close()
        self.ambient.close()
        self.word_list.close()
        self.choice_card.close()

    # ---------- animación ----------

    def _card_pixmap(self, entry):
        if entry not in self._card_pixmaps:
            if len(self._card_pixmaps) >= MAX_CARD_PIXMAPS:
                # Cada tarjeta dibujada pesa varios MB: se descarta la más antigua
                self._card_pixmaps.pop(next(iter(self._card_pixmaps)))
            self._card_pixmaps[entry] = render_card(entry, self.images)
        return self._card_pixmaps[entry]

    def _start(self, keep_list=False):
        if self._list_open and not keep_list:
            # Pedir otra palabra, avanzar o quitar cierra la lista de repaso
            self._list_open = False
            self.word_list.hide()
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
            self.word_list.hide()
            if self._timer.interval() != SLOW_MS:
                self._timer.setInterval(SLOW_MS)
            return

        if self._list_open:  # con la lista de repaso abierta, lo demás espera
            self.card.hide()
            self.ambient.hide()
            if not self.word_list.isVisible():
                self._draw_word_list()  # por ejemplo, al restaurar la pantalla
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
