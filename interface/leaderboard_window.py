import math
from html import escape

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import (
    QFrame,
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
from core.ranking import medal, rank_students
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
        self.ranked = True
        self._title = ""
        self._students = []
        self._placed = False

        # La foto difuminada que se ve detrás del marcador
        self._backdrop = Backdrop()
        self._backdrop.on_clicked = self.hide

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

    def toggle_order(self):
        self.ranked = not self.ranked
        self._rebuild()

    # ---------- contenido ----------

    def _rebuild(self):
        _clear(self.grid)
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

        if self.ranked:
            entries = rank_students(self._students)
        else:
            entries = [(None, student) for student in self._students]

        columns = 2 if len(entries) > 6 else 1
        per_column = math.ceil(len(entries) / columns)
        available = self.height() - 150
        size = int(max(14, min(30, (available / per_column - 8) / 2.3)))

        for index, (position, student) in enumerate(entries):
            column, row = divmod(index, per_column)
            self.grid.addWidget(self._make_row(position, student, size), row, column)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1 if columns == 2 else 0)

    def _make_row(self, position, student, size):
        medal_mark = medal(position, student.tickets) if position is not None else ""
        row_name = ROW_NAMES.get(medal_mark, "row")
        freeze_color = "#7FC4FF" if row_name == "row" else "#1B5FA6"

        frame = QFrame()
        frame.setObjectName(row_name)
        frame.setFixedHeight(int(size * 2.3))
        frame.setStyleSheet(f"QLabel {{ font-size: {size}px; }}")

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(10)

        lead = QLabel(f"{medal_mark} #{student.number}".strip())
        lead.setStyleSheet("font-weight: bold;")
        lead.setMinimumWidth(int(size * 4.2))
        layout.addWidget(lead)

        name = QLabel(student.name)
        name.setTextFormat(Qt.PlainText)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        layout.addWidget(name, 1)

        tickets = QLabel(f"🎟 {student.tickets}")
        tickets.setStyleSheet("font-weight: bold;")
        tickets.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        tickets.setMinimumWidth(int(size * 3.0))
        layout.addWidget(tickets)

        freezes = QLabel(f"❄ {student.freezes}")
        freezes.setStyleSheet(f"font-weight: bold; color: {freeze_color};")
        freezes.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        freezes.setMinimumWidth(int(size * 3.0))
        layout.addWidget(freezes)
        return frame

    def hideEvent(self, event):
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
