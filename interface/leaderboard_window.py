import math
from html import escape

from PySide6.QtCore import QTimer, QVariantAnimation, Qt
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.layout import fit_in_main
from core.placement import clamp, inside
from core.ranking import board_entries
from interface.backdrop import Backdrop
from interface.screens import classroom_area, classroom_scale, classroom_screen
from interface import theme

BOARD_STYLE = """
#board { background: transparent; }
QLabel { color: #FAF6EC; }
QLabel#boardTitle { font-size: 26px; font-weight: bold; }
QPushButton {
    background-color: #2A4A66;
    color: #FAF6EC;
    border: none;
    border-radius: 8px;
    padding: 8px 14px;
    font-size: 15px;
}
QPushButton:hover { background-color: #1F8A8A; }
QFrame#row { background-color: #1B3652; border-radius: 10px; }
QFrame#rowGold { background-color: #F2B705; border-radius: 10px; }
QFrame#rowSilver { background-color: #C9D1D9; border-radius: 10px; }
QFrame#rowBronze { background-color: #D08A4E; border-radius: 10px; }
QFrame#rowGold QLabel, QFrame#rowSilver QLabel, QFrame#rowBronze QLabel {
    color: #12263A;
}
"""

# Sin ranking, los números de los estudiantes se ven unos segundos (para que
# el profesor sepa a quién dar puntos) y se desvanecen. Vuelven a aparecer
# cada vez que cambia algo (un ticket, un freeze, abrir el marcador).
NUMBERS_HOLD_MS = 7000
NUMBERS_FADE_MS = 900

ROW_NAMES = {"🥇": "rowGold", "🥈": "rowSilver", "🥉": "rowBronze"}


def _clear(grid):
    while grid.count():
        item = grid.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()


class LeaderboardWindow(QWidget):
    """Marcador grande para toda la clase, con tickets y Spanish freezes."""

    def __init__(self):
        super().__init__()
        self.ranked = False  # sin ranking: orden por número, sin puestos ni medallas
        self._chip_effects = []      # la transparencia de cada número de estudiante
        self._numbers_opacity = 1.0
        self._title = ""
        self._students = []
        self._placed = False

        # La foto difuminada que se ve detrás del marcador
        self._backdrop = Backdrop()
        self._backdrop.on_clicked = self.hide

        # Los números de los estudiantes: se ven un rato y se desvanecen
        self._numbers_hold = QTimer(self)
        self._numbers_hold.setSingleShot(True)
        self._numbers_hold.timeout.connect(self._fade_numbers)
        self._numbers_fade = QVariantAnimation(self)
        self._numbers_fade.setDuration(NUMBERS_FADE_MS)
        self._numbers_fade.setStartValue(1.0)
        self._numbers_fade.setEndValue(0.0)
        self._numbers_fade.valueChanged.connect(
            lambda value: self._set_numbers_opacity(float(value))
        )

        self.setObjectName("board")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Hey Cam - Leaderboard")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet(BOARD_STYLE)
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 24)
        root.setSpacing(14)

        header = QHBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("boardTitle")
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        header.addWidget(self.title_label, 1)
        self.order_button = QPushButton("")
        self.order_button.clicked.connect(lambda checked=False: self.toggle_order())
        header.addWidget(self.order_button)
        close_button = QPushButton("✕")
        close_button.clicked.connect(lambda checked=False: self.hide())
        header.addWidget(close_button)
        root.addLayout(header)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(8)
        root.addLayout(self.grid)
        root.addStretch(1)

    # ---------- mostrar y actualizar ----------

    def show_board(self, title, students):
        area = classroom_screen().availableGeometry()
        # Debajo de la banda de arriba (insignia, timer, vocabulario) y entero
        # dentro de la pantalla del aula; si la pantalla es baja, se achica
        scale = classroom_scale()
        x, y, width, height = fit_in_main(
            classroom_area(),
            min(int(area.width() * 0.62), round(1100 * scale)),
            min(int(area.height() * 0.80), round(820 * scale)),
            scale=scale,
        )
        self.setFixedSize(width, height)
        if not self._placed:  # solo la primera vez: después se queda donde la dejes
            self.move(x, y)
            self._placed = True
        elif inside(classroom_area(), self.x() + 60, self.y() + 20):
            # Si cambió la pantalla o el tamaño, que no quede cortada
            self.move(*clamp(self.x(), self.y(), width, height, classroom_area()))

        self.set_data(title, students)
        self._backdrop.show_over(exclude=(self,))
        self.show()
        self.raise_()

    def set_data(self, title, students):
        self._title = title
        self._students = list(students)
        self._rebuild()
        self.reveal_numbers()

    def toggle_order(self):
        self.ranked = not self.ranked
        self._rebuild()
        self.reveal_numbers()

    # ---------- los números de los estudiantes ----------

    def reveal_numbers(self):
        """Muestra los números y, pasados unos segundos, los desvanece. Con
        ranking (orden por tickets) los números se quedan a la vista."""
        self._numbers_fade.stop()
        self._set_numbers_opacity(1.0)
        if self.ranked:
            self._numbers_hold.stop()
        else:
            self._numbers_hold.start(NUMBERS_HOLD_MS)

    def _fade_numbers(self):
        self._numbers_fade.start()

    def _set_numbers_opacity(self, value):
        self._numbers_opacity = value
        for effect in self._chip_effects:
            effect.setOpacity(value)

    # ---------- contenido ----------

    def _rebuild(self):
        _clear(self.grid)
        self._chip_effects = []
        self.title_label.setText(
            f"{self._title}   ·   🎟 Tickets   ·   ❄ Spanish freezes"
        )
        self.order_button.setText(
            "Order: 🏆 by tickets" if self.ranked else "Order: by number"
        )

        if not self._students:
            empty = QLabel("No students yet.")
            empty.setStyleSheet("font-size: 22px;")
            self.grid.addWidget(empty, 0, 0)
            return

        entries = board_entries(self._students, self.ranked)

        columns = 2 if len(entries) > 6 else 1
        per_column = math.ceil(len(entries) / columns)
        available = self.height() - 150
        size = int(max(14, min(30, (available / per_column - 8) / 2.3)))

        for index, entry in enumerate(entries):
            column, row = divmod(index, per_column)
            self.grid.addWidget(self._make_row(entry, size), row, column)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1 if columns == 2 else 0)

    def _make_row(self, entry, size):
        student = entry.student
        row_name = ROW_NAMES.get(entry.medal, "row")
        podium = row_name != "row"
        freeze_color = "#7FC4FF" if not podium else "#1B5FA6"

        frame = QFrame()
        frame.setObjectName(row_name)
        frame.setFixedHeight(int(size * 2.3))
        frame.setStyleSheet(f"QLabel {{ font-size: {size}px; }}")

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 0, 12, 0)
        layout.setSpacing(8)

        # El LUGAR (grande): la medalla o el puesto. Nunca el número del estudiante.
        # Sin ranking no hay lugar: la fila empieza con el nombre.
        if entry.lead:
            side = int(size * 1.6)
            place = QLabel(entry.lead)
            place.setAlignment(Qt.AlignCenter)
            place.setFixedSize(side, side)
            if entry.medal:
                place.setStyleSheet(f"font-size: {int(size * 1.25)}px;")
            else:
                tint = "rgba(18, 38, 58, 0.16)" if podium else "rgba(255, 255, 255, 0.10)"
                place.setStyleSheet(
                    f"font-weight: bold; background-color: {tint}; "
                    f"border-radius: {side // 2}px;"
                )
            layout.addWidget(place)
        else:
            layout.addSpacing(6)

        name = QLabel(student.name)
        name.setTextFormat(Qt.PlainText)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(name, 1)

        # El número del estudiante (pequeño y discreto): se ve, pero no manda
        if entry.chip:
            chip_text = "rgba(18, 38, 58, 0.62)" if podium else "#9FB1C2"
            chip_fill = "rgba(18, 38, 58, 0.14)" if podium else "rgba(255, 255, 255, 0.09)"
            chip = QLabel(entry.chip)
            chip.setAlignment(Qt.AlignCenter)
            chip_h = int(size * 1.1)
            chip.setFixedSize(int(size * 2.4), chip_h)
            chip.setStyleSheet(
                f"font-size: {max(10, int(size * 0.62))}px; font-weight: bold; "
                f"color: {chip_text}; background-color: {chip_fill}; "
                f"border-radius: {chip_h // 2}px;"
            )
            if not self.ranked:
                effect = QGraphicsOpacityEffect(chip)
                effect.setOpacity(self._numbers_opacity)
                chip.setGraphicsEffect(effect)
                self._chip_effects.append(effect)
            layout.addWidget(chip, 0, Qt.AlignVCenter)

        tickets = QLabel(f"🎟 {student.tickets}")
        tickets.setStyleSheet("font-weight: bold;")
        tickets.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tickets.setFixedWidth(int(size * 3.6))
        layout.addWidget(tickets)

        freezes = QLabel(f"❄ {student.freezes}")
        freezes.setStyleSheet(f"font-weight: bold; color: {freeze_color};")
        freezes.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        freezes.setFixedWidth(int(size * 2.6))
        layout.addWidget(freezes)
        return frame

    def hideEvent(self, event):
        self._numbers_hold.stop()
        self._numbers_fade.stop()
        self._backdrop.hide()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._backdrop.hide()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        theme.paint_card(painter, self.rect())  # navy, borde teal, redondeado

    # ---------- mover la ventana ----------

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)
