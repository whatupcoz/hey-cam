import math
import time
from dataclasses import dataclass

from PySide6.QtCore import QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.group_icons import group_icon_size, name_icon_size, name_indent
from core.group_timeline import (
    INTRO_TIME,
    CardState,
    intro_alpha,
    intro_progress,
    make_timeline,
)
from core.layout import BOTTOM_RESERVE, top_band
from core.text_fit import fit_text_size, line_spacing, title_size
from interface.backdrop import Backdrop
from interface import theme
from interface.icons import paint_icon
from interface.screens import classroom_scale, classroom_screen

FRAME_MS = 16  # unos 60 cuadros por segundo

# Espacio libre arriba para que el widget de vocabulario (esquina de arriba a la
# derecha), la insignia y el timer no queden tapados por los grupos.
# La banda de arriba (top_band, que depende de la escala de la pantalla) y el
# margen de abajo (BOTTOM_RESERVE) viven en core/layout.py y son los mismos
# para todas las ventanas grandes.

# ---- medidas de la ventana ----
MARGIN_X, MARGIN_TOP, MARGIN_BOTTOM = 28, 20, 24
HEADER_SPACE = 72   # alto de la fila del título y el espacio debajo
GAP = 18            # espacio entre cajas
PAD_X, PAD_Y = 18, 14   # margen dentro de cada caja
MIN_FONT_SIZE = 12      # la letra más pequeña permitida

# (nombre, color de fondo, color del texto)
# Todo el texto es blanco: los fondos son lo bastante oscuros para que se lea
TEAM_COLORS = [
    ("Blue", "#2E86DE", "#FFFFFF"),
    ("Green", "#238A5A", "#FFFFFF"),
    ("Orange", "#D45F00", "#FFFFFF"),
    ("Purple", "#8E5BD9", "#FFFFFF"),
    ("Red", "#E0453A", "#FFFFFF"),
    ("Yellow", "#A87C00", "#FFFFFF"),
    ("Turquoise", "#12909F", "#FFFFFF"),
    ("Pink", "#D44A86", "#FFFFFF"),
    ("Gray", "#64748B", "#FFFFFF"),
]

# Cuántas columnas usar según el número de grupos
COLUMNS = {1: 1, 2: 2, 3: 3, 4: 2, 5: 3, 6: 3, 7: 4, 8: 4, 9: 3}

STYLE = """
QLabel#boardTitle { color: #FAF6EC; font-size: 28px; font-weight: bold; }
QPushButton {
    background-color: #2A4A66;
    color: #FAF6EC;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 16px;
}
QPushButton:hover { background-color: #1F8A8A; }
"""


def team_color(index):
    """(nombre, fondo, texto) del equipo número 'index' (empezando en 0).
    Si hay más grupos que colores, los colores se repiten con un número."""
    name, background, text = TEAM_COLORS[index % len(TEAM_COLORS)]
    cycle = index // len(TEAM_COLORS)
    if cycle:
        name = f"{name} {cycle + 1}"
    return name, background, text


@dataclass
class _Card:
    """Una caja: sus líneas de texto (el título primero), sus colores y el
    lugar donde queda al final."""

    lines: list
    background: QColor
    text_color: QColor
    final: QRectF


class GroupsDisplay(QWidget):
    """Los grupos, en grande, en la pantalla del aula.

    Solo recibe nombres: no sabe nada de niveles, así que no puede mostrarlos.
    Todo se dibuja a mano siguiendo un cronograma (core/group_timeline.py), sin
    efectos de transparencia de Qt.
    """

    def __init__(self):
        super().__init__()
        self._cards = []
        self._timeline = None
        self._start = None  # momento en que empezó la animación; None = quieta
        self._title_font = QFont()
        self._name_font = QFont()
        self._spacing = 4
        self._size = (0, 0)
        self._style = "deal"  # la animación en curso (para el icono de grupo)
        self._intro = 0.0     # lo que dura la intro de esta animación (0 = sin intro)

        # La foto difuminada que se ve detrás de los equipos
        self._backdrop = Backdrop()
        self._backdrop.on_clicked = self.hide

        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._tick)

        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Hey Cam - Groups")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet(STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(MARGIN_X, MARGIN_TOP, MARGIN_X, MARGIN_BOTTOM)
        header = QHBoxLayout()
        title = QLabel("Today's groups")
        title.setObjectName("boardTitle")
        header.addWidget(title, 1)
        close_button = QPushButton("✕")
        close_button.clicked.connect(lambda checked=False: self.hide())
        header.addWidget(close_button)
        root.addLayout(header)
        root.addStretch(1)

    # ---------- mostrar ----------

    def show_groups(self, groups, animate=True, only=None, style="deal"):
        """groups: lista de grupos; cada grupo es una lista de nombres.

        only: número de un equipo (0 = el primero). Si se da, se muestra solo
        ese equipo, grande y en el centro, sin animación.
        style: la animación, "deal" (reparto) o "slide" (deslizar); ver
        core/group_timeline.py. El panel ya resolvió "aleatoria" a una de ellas.
        """
        self._stop_animation()
        self._style = style

        area = classroom_screen().availableGeometry()
        width = int(area.width() * 0.86)
        height = int(area.height() * 0.84)
        top = max(
            area.center().y() - height // 2,
            area.top() + top_band(classroom_scale()),
        )
        height = max(200, min(height, area.bottom() - BOTTOM_RESERVE - top))
        self.setFixedSize(width, height)
        self.move(area.center().x() - width // 2, top)
        self._size = (width, height)

        if only is not None:
            self._build([groups[only]], width, height, [only])
            animate = False
        else:
            self._build(groups, width, height)

        self._backdrop.show_over(exclude=(self,))
        self.show()
        self.raise_()
        # lo pequeño de Hey Cam (vocabulario, insignia, timer) se queda por encima
        self._backdrop._raise_overlays((self,))
        if animate and self._cards:
            self._timeline = make_timeline(style, [len(card.lines) for card in self._cards])
            self._intro = INTRO_TIME
            self._start = time.monotonic()
            self._timer.start()
        self.update()

    def _measure(self, text, pixel_size, bold):
        """(ancho, alto) en píxeles de 'text' con la letra real de esta ventana."""
        font = QFont(self.font())
        font.setPixelSize(pixel_size)
        font.setBold(bold)
        metrics = QFontMetrics(font)
        width = metrics.horizontalAdvance(text)
        if not bold:
            width += name_indent(pixel_size)  # los nombres llevan un icono a la izquierda
        return width, metrics.height()

    def _build(self, groups, width, height, team_indexes=None):
        self._cards = []
        count = len(groups)
        if count == 0:
            return
        if team_indexes is None:
            team_indexes = list(range(count))
        columns = COLUMNS.get(count, 4)
        rows = math.ceil(count / columns)

        area = QRectF(
            MARGIN_X,
            MARGIN_TOP + HEADER_SPACE,
            width - 2 * MARGIN_X,
            height - MARGIN_TOP - HEADER_SPACE - MARGIN_BOTTOM,
        )
        cell_width = (area.width() - GAP * (columns - 1)) / columns
        cell_height = (area.height() - GAP * (rows - 1)) / rows

        single = count == 1
        if single:
            # Un equipo solo: una caja centrada, no tan ancha
            cell_width = min(cell_width, area.width() * 0.55)
            cell_height = min(cell_height, area.height() * 0.9)

        # Tamaño de letra: el más grande con el que TODAS las cajas caben,
        # medido con la letra real (el título va en negrita y más grande)
        titles = [f"Team {team_color(i)[0]}" for i in team_indexes]
        limit = 64 if single else 44
        size = fit_text_size(
            list(zip(titles, groups)),
            cell_width - 2 * PAD_X,
            cell_height - 2 * PAD_Y,
            self._measure,
            limit,
            MIN_FONT_SIZE,
        )

        self._name_font = QFont(self.font())
        self._name_font.setPixelSize(size)
        self._title_font = QFont(self.font())
        self._title_font.setPixelSize(title_size(size))
        self._title_font.setBold(True)
        self._spacing = line_spacing(size)

        for index, members in enumerate(groups):
            team, background, text = team_color(team_indexes[index])
            row, column = divmod(index, columns)
            if single:
                x = area.x() + (area.width() - cell_width) / 2
                y = area.y() + (area.height() - cell_height) / 2
            else:
                x = area.x() + column * (cell_width + GAP)
                y = area.y() + row * (cell_height + GAP)
            final = QRectF(x, y, cell_width, cell_height)
            self._cards.append(
                _Card(
                    [f"Team {team}"] + list(members),
                    QColor(background),
                    QColor(text),
                    final,
                )
            )
            
    # ---------- animación ----------

    def _elapsed(self):
        return None if self._start is None else time.monotonic() - self._start

    def _tick(self):
        elapsed = self._elapsed()
        if elapsed is None or elapsed >= self._intro + self._timeline.total + 0.05:
            self._stop_animation()
        self.update()

    def _stop_animation(self):
        """Detiene la animación; las cajas quedan completas y en su lugar."""
        self._timer.stop()
        self._start = None
        self.update()

    # ---------- dibujo ----------

    def _card_rect(self, card, slide):
        """Dónde está la caja: del centro de la ventana a su lugar final."""
        width, height = self._size
        center_x = (width - card.final.width()) / 2
        center_y = (height - card.final.height()) / 2
        x = center_x + (card.final.x() - center_x) * slide
        y = center_y + (card.final.y() - center_y) * slide
        return QRectF(x, y, card.final.width(), card.final.height())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        painter.fillRect(self.rect(), QColor("#12263A"))
        painter.setPen(QPen(QColor("#1F8A8A"), 2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(self.rect().adjusted(1, 1, -2, -2))

        if not self._cards:
            return

        elapsed = self._elapsed()
        if elapsed is not None:
            progress = intro_progress(elapsed, self._intro)
            if progress is not None:
                self._paint_intro(painter, progress)
                return
            elapsed -= self._intro  # la animación de las cajas empieza al acabar la intro
        states = []
        for index, card in enumerate(self._cards):
            if elapsed is None:
                state = CardState(True, 1.0, tuple(1.0 for _ in card.lines), 1.0)
            else:
                state = self._timeline.state_at(index, elapsed)
            states.append(state)
            if state.visible:
                self._paint_card(painter, card, state)
        # Los nombres que van volando se dibujan al final, por encima de todas las cajas
        for card, state in zip(self._cards, states):
            if state.visible and state.line_progress:
                self._paint_flying(painter, card, state)

    def _paint_intro(self, painter, progress):
        """"Creating groups...": un icono de grupo, el texto y una barra que se llena."""
        width, height = self._size
        alpha = intro_alpha(progress)
        center_x = width / 2
        icon_size = max(48, int(min(width, height) * 0.16))
        icon_top = height * 0.5 - icon_size * 1.05
        self._paint_lucide(
            painter,
            "users",
            QRectF(center_x - icon_size / 2, icon_top, icon_size, icon_size),
            QColor(theme.TEAL_BRIGHT),
            alpha,
        )

        font = QFont(self.font())
        font.setPixelSize(max(22, int(height * 0.05)))
        font.setBold(True)
        metrics = QFontMetrics(font)
        text_top = icon_top + icon_size + metrics.height() * 0.4
        painter.save()
        painter.setOpacity(alpha)
        painter.setFont(font)
        painter.setPen(QColor(theme.CREAM))
        painter.drawText(
            QRectF(0, text_top, width, metrics.height()),
            Qt.AlignHCenter | Qt.AlignVCenter,
            "Creating groups...",
        )

        bar_width = width * 0.3
        bar_height = max(8, int(height * 0.014))
        bar = QRectF(
            center_x - bar_width / 2,
            text_top + metrics.height() + bar_height * 1.8,
            bar_width,
            bar_height,
        )
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.PENDING))
        painter.drawRoundedRect(bar, bar_height / 2, bar_height / 2)
        painter.setBrush(QColor(theme.TEAL_BRIGHT))
        painter.drawRoundedRect(
            QRectF(bar.left(), bar.top(), bar.width() * progress, bar.height()),
            bar_height / 2,
            bar_height / 2,
        )
        painter.restore()

    def _paint_card(self, painter, card, state):
        rect = self._card_rect(card, state.slide)

        box = QColor(card.background)
        box.setAlphaF(state.box_alpha)
        painter.setPen(Qt.NoPen)
        painter.setBrush(box)
        painter.drawRoundedRect(rect, 16, 16)

        y = rect.top() + PAD_Y
        name_pixels = self._name_font.pixelSize()
        indent = name_indent(name_pixels)
        icon = name_icon_size(name_pixels)
        free_top = y
        for number, text in enumerate(card.lines):
            font = self._title_font if number == 0 else self._name_font
            metrics = QFontMetrics(font)
            color = QColor(card.text_color)
            color.setAlphaF(state.line_alphas[number])
            painter.setFont(font)
            painter.setPen(color)
            left = rect.left() + PAD_X
            width = rect.width() - 2 * PAD_X
            # Un nombre que todavía vuela (animación "fly") no se dibuja en la caja
            in_flight = (
                number > 0
                and bool(state.line_progress)
                and state.line_progress[number] < 1.0
            )
            if in_flight:
                y += metrics.height() + self._spacing
                continue
            if number > 0:
                self._paint_person(
                    painter, left, y + (metrics.height() - icon) / 2, icon, color
                )
                left += indent
                width -= indent
            line_rect = QRectF(left, y, width, metrics.height())
            shown = metrics.elidedText(text, Qt.ElideRight, int(line_rect.width()))
            painter.drawText(line_rect, Qt.AlignLeft | Qt.AlignVCenter, shown)
            y += metrics.height() + self._spacing
            if number == 0:
                free_top = y

        # Caja vacía (animaciones "deal" y "fly"): un icono de grupo que se
        # desvanece cuando llega el primer nombre
        if (
            self._style in ("deal", "fly")
            and len(card.lines) > 1
            and self._start is not None
        ):
            first = state.line_progress[1] if state.line_progress else state.line_alphas[1]
            fade = state.box_alpha * (1.0 - first)
            if fade > 0:
                self._paint_group_icon(painter, rect, free_top, card.text_color, fade)

    def _paint_flying(self, painter, card, state):
        """Los nombres de esta caja que van en vuelo: salen del centro de la
        ventana dentro de una pastilla blanca y, al llegar, la pastilla se
        funde y el nombre queda como texto de la caja."""
        rect = self._card_rect(card, state.slide)
        name_metrics = QFontMetrics(self._name_font)
        title_height = QFontMetrics(self._title_font).height()
        height = name_metrics.height()
        indent = name_indent(self._name_font.pixelSize())
        icon = name_icon_size(self._name_font.pixelSize())
        pad = max(6, height // 4)
        window_width, window_height = self._size
        ink_start = QColor("#12263A")

        for number in range(1, len(card.lines)):
            progress = state.line_progress[number]
            if progress <= 0.0 or progress >= 1.0:
                continue
            shown = name_metrics.elidedText(
                card.lines[number], Qt.ElideRight, int(rect.width() - 2 * PAD_X - indent)
            )
            content_width = indent + name_metrics.horizontalAdvance(shown)
            final_x = rect.left() + PAD_X
            final_y = (
                rect.top() + PAD_Y + title_height + self._spacing
                + (number - 1) * (height + self._spacing)
            )
            start_x = (window_width - content_width) / 2
            start_y = (window_height - height) / 2
            x = start_x + (final_x - start_x) * progress
            y = start_y + (final_y - start_y) * progress

            alpha = state.line_alphas[number]
            landing = min(1.0, max(0.0, (progress - 0.75) / 0.25))  # 0 en vuelo, 1 al llegar

            pill = QColor("#FFFFFF")
            pill.setAlphaF(alpha * (1.0 - landing))
            painter.setPen(Qt.NoPen)
            painter.setBrush(pill)
            pill_rect = QRectF(x - pad, y - pad / 2, content_width + 2 * pad, height + pad)
            painter.drawRoundedRect(pill_rect, pill_rect.height() / 2, pill_rect.height() / 2)

            end = QColor(card.text_color)
            ink = QColor(
                round(ink_start.red() + (end.red() - ink_start.red()) * landing),
                round(ink_start.green() + (end.green() - ink_start.green()) * landing),
                round(ink_start.blue() + (end.blue() - ink_start.blue()) * landing),
            )
            ink.setAlphaF(alpha)
            self._paint_person(painter, x, y + (height - icon) / 2, icon, ink)
            painter.setFont(self._name_font)
            painter.setPen(ink)
            painter.drawText(
                QRectF(x + indent, y, content_width - indent + 4, height),
                Qt.AlignLeft | Qt.AlignVCenter,
                shown,
            )

    def _paint_person(self, painter, x, y, size, color):
        """El icono "user" (Lucide) en un cuadrado de lado 'size'."""
        self._paint_lucide(painter, "user", QRectF(x, y, size, size), color, color.alphaF())

    def _paint_group_icon(self, painter, rect, top, base_color, alpha):
        """El icono "users" (Lucide) en el centro del espacio libre de una caja vacía."""
        free_height = rect.bottom() - PAD_Y - top
        size = group_icon_size(rect.width() - 2 * PAD_X, free_height)
        if size <= 0:
            return
        left = rect.center().x() - size / 2
        icon_top = top + (free_height - size) / 2
        self._paint_lucide(
            painter, "users", QRectF(left, icon_top, size, size), base_color, alpha * 0.6
        )

    def _paint_lucide(self, painter, name, rect, color, opacity):
        """Dibuja un icono de assets/icons con el color de 'color' y la
        transparencia 'opacity' (0 a 1)."""
        if opacity <= 0:
            return
        painter.save()
        painter.setOpacity(min(1.0, opacity))
        paint_icon(painter, rect, name, QColor(color).name())
        painter.restore()

    # ---------- eventos ----------

    def hideEvent(self, event):
        self._stop_animation()
        self._backdrop.hide()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._backdrop.hide()
        super().closeEvent(event)

    def mousePressEvent(self, event):
        if self._start is not None:
            self._stop_animation()  # un clic salta la animación
            return
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)
