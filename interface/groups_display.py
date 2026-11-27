import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interface.screens import classroom_screen

# (nombre, color de fondo, color del texto)
TEAM_COLORS = [
    ("Azul", "#2E86DE", "#FFFFFF"),
    ("Verde", "#2E9E6B", "#FFFFFF"),
    ("Naranja", "#F28C28", "#12263A"),
    ("Morado", "#8E5BD9", "#FFFFFF"),
    ("Rojo", "#E0453A", "#FFFFFF"),
    ("Amarillo", "#F2B705", "#12263A"),
    ("Turquesa", "#1AA6B7", "#FFFFFF"),
    ("Rosa", "#E8629A", "#FFFFFF"),
    ("Gris", "#64748B", "#FFFFFF"),
]

# Cuántas columnas usar según el número de grupos
COLUMNS = {1: 1, 2: 2, 3: 3, 4: 2, 5: 3, 6: 3, 7: 4, 8: 4, 9: 3}

STYLE = """
#groupsBoard { background-color: #12263A; border: 2px solid #1F8A8A; }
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


def _clear(grid):
    while grid.count():
        item = grid.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()


class GroupsDisplay(QWidget):
    """Los grupos, en grande, en la pantalla del aula.

    Solo recibe nombres: no sabe nada de niveles, así que no puede mostrarlos.
    """

    def __init__(self):
        super().__init__()
        self.setObjectName("groupsBoard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Hey Cam - Grupos")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet(STYLE)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 20, 28, 24)
        root.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("Grupos de hoy")
        title.setObjectName("boardTitle")
        header.addWidget(title, 1)
        close_button = QPushButton("✕")
        close_button.clicked.connect(lambda checked=False: self.hide())
        header.addWidget(close_button)
        root.addLayout(header)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(18)
        root.addLayout(self.grid, 1)

    def show_groups(self, groups):
        """groups: lista de grupos; cada grupo es una lista de nombres."""
        area = classroom_screen().availableGeometry()
        width = int(area.width() * 0.86)
        height = int(area.height() * 0.84)
        self.setFixedSize(width, height)
        self.move(
            area.center().x() - width // 2,
            area.center().y() - height // 2,
        )
        self._build(groups, width, height)
        self.show()
        self.raise_()

    def _build(self, groups, width, height):
        _clear(self.grid)
        count = len(groups)
        if count == 0:
            return
        columns = COLUMNS.get(count, 4)
        rows = math.ceil(count / columns)

        cell_width = (width - 56 - 18 * (columns - 1)) / columns
        cell_height = (height - 110 - 18 * (rows - 1)) / rows
        longest = max((len(name) for group in groups for name in group), default=1)
        biggest = max((len(group) for group in groups), default=1)
        lines = biggest + 1.4
        size = min(
            cell_height / (lines * 1.55),
            cell_width / (max(longest, 8) * 0.62),
            44,
        )
        size = int(max(14, size))

        for index, members in enumerate(groups):
            row, column = divmod(index, columns)
            self.grid.addWidget(self._make_cell(index, members, size), row, column)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        for row in range(rows):
            self.grid.setRowStretch(row, 1)

    def _make_cell(self, index, members, size):
        team, background, text = team_color(index)
        frame = QFrame()
        frame.setObjectName("team")
        frame.setStyleSheet(
            f"QFrame#team {{ background-color: {background}; border-radius: 16px; }}"
            f"QFrame#team QLabel {{ color: {text}; background: transparent; }}"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(max(2, size // 5))

        title = QLabel(f"Equipo {team}")
        title.setTextFormat(Qt.PlainText)
        title.setStyleSheet(f"font-size: {int(size * 1.15)}px; font-weight: bold;")
        layout.addWidget(title)

        for name in members:
            label = QLabel(name)
            label.setTextFormat(Qt.PlainText)
            label.setStyleSheet(f"font-size: {size}px;")
            layout.addWidget(label)
        layout.addStretch(1)
        return frame

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)