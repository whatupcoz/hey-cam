"""La pagina Leaderboard del panel del profesor (tema oscuro).

Aqui solo viven las piezas que se ven: la lista de estudiantes y la tarjeta
con las acciones de un estudiante. La logica (tickets, freezes, historial)
sigue en TrackerWindow y TrackerStore.
"""

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtGui import QColor, QPainter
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

from core.student_grid import amount_text, columns_for, grid_cell
from interface import icons, theme
from interface.dark_widgets import COMBO_STYLE

ICON_PX = 18
CARD_W = 400
ROW_H = 52

LEADERBOARD_STYLE = f"""
QLabel {{ color: {theme.CREAM}; font-size: 14px; }}
QLabel#feedback {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#hint {{ color: {theme.MUTED}; font-size: 14px; }}
{COMBO_STYLE}
QPushButton#lbPrimary {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; border: none;
    border-radius: 12px; padding: 9px 16px; font-size: 14px; font-weight: bold;
}}
QPushButton#lbPrimary:hover {{ background-color: {theme.TEAL_HOVER}; }}
QPushButton#lbSecondary {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 14px; font-size: 14px;
}}
QPushButton#lbSecondary:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#lbQuiet {{
    background-color: transparent; color: {theme.MUTED}; border: none;
    border-radius: 10px; padding: 8px 12px; font-size: 13px;
}}
QPushButton#lbQuiet:hover {{ background-color: {theme.PANEL_CARD}; color: {theme.CREAM}; }}
QPushButton#lbIcon {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 12px; padding: 7px;
}}
QPushButton#lbIcon:hover {{ border-color: {theme.TEAL_BRIGHT}; }}

QFrame#studentRow {{
    background-color: {theme.PANEL_CARD}; border: 2px solid transparent;
    border-radius: 14px;
}}
QFrame#studentRow:hover {{ border-color: {theme.PANEL_LINE}; }}
QFrame#studentRow[selected="true"] {{ border-color: {theme.TEAL_BRIGHT}; }}
QFrame#studentRow QLabel {{ background: transparent; }}
QLabel#rowNumber {{ color: {theme.MUTED}; font-size: 14px; font-weight: bold; }}
QLabel#rowName {{ color: {theme.CREAM}; font-size: 16px; font-weight: bold; }}
QLabel#rowTickets {{ color: {theme.CREAM}; font-size: 15px; font-weight: bold; }}
QLabel#rowFreezes {{ color: {theme.OFF_TEXT}; font-size: 15px; }}
QLabel#rowFreezes[active="true"] {{ color: {theme.TEAL_BRIGHT}; font-weight: bold; }}
QFrame#ticketPill {{
    background-color: {theme.PANEL_FIELD}; border-radius: 12px;
}}
"""

CARD_STYLE = f"""
QFrame#actionCard {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 20px;
}}
QFrame#actionCard QLabel {{ background: transparent; color: {theme.CREAM}; }}
QLabel#cardTitle {{ font-size: 22px; font-weight: bold; }}
QLabel#cardCount {{ font-size: 15px; font-weight: bold; }}
QFrame#actionCard QPushButton {{
    background-color: {theme.PANEL_LINE}; color: {theme.CREAM}; border: 2px solid transparent;
    border-radius: 14px; padding: 12px; font-size: 14px; font-weight: bold;
}}
QFrame#actionCard QPushButton:hover {{ background-color: #35597A; }}
QFrame#actionCard QPushButton#cardMain {{ background-color: {theme.TEAL}; }}
QFrame#actionCard QPushButton#cardMain:hover {{ background-color: {theme.TEAL_HOVER}; }}
QFrame#actionCard QPushButton[active="true"] {{
    border-color: {theme.TEAL_BRIGHT}; color: {theme.TEAL_BRIGHT};
}}
QFrame#actionCard QPushButton#cardDanger {{
    background-color: transparent; color: {theme.CORAL}; border: 2px solid {theme.PANEL_LINE};
}}
QFrame#actionCard QPushButton#cardDanger:hover {{ border-color: {theme.CORAL}; }}
QFrame#actionCard QPushButton#cardClose {{
    background-color: transparent; border: none; padding: 6px; border-radius: 10px;
}}
QFrame#actionCard QPushButton#cardClose:hover {{ background-color: {theme.PANEL_LINE}; }}
"""


# Cuadros de dialogo (agregar, renombrar, confirmar): mismo aspecto oscuro
DIALOG_STYLE = f"""
QDialog {{ background-color: {theme.NAVY}; }}
QLabel {{ color: {theme.CREAM}; font-size: 14px; background: transparent; }}
QPlainTextEdit, QLineEdit {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 10px; font-size: 15px;
    selection-background-color: {theme.TEAL};
}}
QPlainTextEdit:focus, QLineEdit:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
{COMBO_STYLE}
QPushButton {{
    background-color: {theme.PANEL_LINE}; color: {theme.CREAM}; border: none;
    border-radius: 12px; padding: 9px 20px; font-size: 14px; min-width: 70px;
}}
QPushButton:hover {{ background-color: #35597A; }}
QPushButton:default {{ background-color: {theme.TEAL}; font-weight: bold; }}
QPushButton:default:hover {{ background-color: {theme.TEAL_HOVER}; }}
"""


def _icon_label(name, color, size=ICON_PX):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class StudentRow(QFrame):
    """Una fila: numero, nombre, tickets y freezes. Un clic la elige."""

    chosen = Signal(int)

    def __init__(self, student):
        super().__init__()
        self.number = student.number
        self.setObjectName("studentRow")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(ROW_H)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(10)

        number = QLabel(str(student.number))
        number.setObjectName("rowNumber")
        number.setMinimumWidth(26)
        row.addWidget(number)

        name = QLabel(student.name)
        name.setObjectName("rowName")
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row.addWidget(name, 1)

        pill = QFrame()
        pill.setObjectName("ticketPill")
        pill_row = QHBoxLayout(pill)
        pill.setFixedWidth(72)  # mismo ancho con 1 o 2 cifras: los iconos quedan alineados
        pill_row.setContentsMargins(10, 4, 10, 4)
        pill_row.setSpacing(6)
        pill_row.addWidget(_icon_label("ticket", theme.TEAL_BRIGHT, 16))
        tickets = QLabel(str(student.tickets))
        tickets.setObjectName("rowTickets")
        pill_row.addWidget(tickets, 1, Qt.AlignRight)
        row.addWidget(pill)

        has_freeze = student.freezes > 0
        row.addWidget(
            _icon_label(
                "snowflake", theme.TEAL_BRIGHT if has_freeze else theme.OFF_TEXT, 16
            )
        )
        freezes = QLabel(str(student.freezes))
        freezes.setObjectName("rowFreezes")
        freezes.setProperty("active", has_freeze)
        freezes.setMinimumWidth(14)
        row.addWidget(freezes)

    def set_selected(self, selected):
        self.setProperty("selected", selected)
        _repolish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.chosen.emit(self.number)
        super().mousePressEvent(event)


class StudentList(QWidget):
    """Los estudiantes en una o dos columnas, segun el ancho que haya."""

    chosen = Signal(int)

    def __init__(self):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(8)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.rows = []
        self.selected = None
        self._columns = 0

    def set_students(self, students):
        for row in self.rows:
            self.grid.removeWidget(row)
            row.hide()
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        for student in students:
            row = StudentRow(student)
            row.chosen.connect(self.chosen)
            row.set_selected(student.number == self.selected)
            self.rows.append(row)
        self._columns = 0
        self._arrange()

    def select(self, number):
        self.selected = number
        for row in self.rows:
            row.set_selected(row.number == number)

    def _arrange(self):
        columns = columns_for(self.width())
        if columns == self._columns:
            return
        self._columns = columns
        for index, row in enumerate(self.rows):
            line, column = grid_cell(index, len(self.rows), columns)
            self.grid.addWidget(row, line, column)
        self.grid.setColumnStretch(1, 1 if columns == 2 else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()


class _ResizeWatcher(QObject):
    def __init__(self, target):
        super().__init__(target)
        self.target = target

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.target.setGeometry(obj.rect())
        return False


class StudentActions(QWidget):
    """Tarjeta con las acciones de un estudiante, sobre la ventana del panel.

    Se cierra con la X, con Esc o con un clic fuera de la tarjeta. Los cambios
    se ven en vivo: la tarjeta sigue abierta despues de cada accion.
    """

    ticket = Signal(int)    # +1 / -1
    freeze = Signal(int)
    rename = Signal()
    remove = Signal()
    closed = Signal()

    def __init__(self, host):
        super().__init__(host.window())
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.hide()
        self._watcher = _ResizeWatcher(self)
        self.parentWidget().installEventFilter(self._watcher)

        outer = QVBoxLayout(self)
        outer.setAlignment(Qt.AlignCenter)
        self.card = QFrame()
        self.card.setObjectName("actionCard")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        self.card.setFixedWidth(CARD_W)
        self.card.setStyleSheet(CARD_STYLE)
        outer.addWidget(self.card, 0, Qt.AlignCenter)

        column = QVBoxLayout(self.card)
        column.setContentsMargins(22, 18, 22, 22)
        column.setSpacing(12)

        head = QHBoxLayout()
        self.title = QLabel("")
        self.title.setObjectName("cardTitle")
        head.addWidget(self.title, 1)
        close = QPushButton()
        close.setObjectName("cardClose")
        close.setCursor(Qt.PointingHandCursor)
        close.setIcon(icons.icon("x", theme.CREAM, 20))
        close.setToolTip("Close")
        close.clicked.connect(self.close_card)
        head.addWidget(close)
        column.addLayout(head)

        counts = QHBoxLayout()
        counts.setSpacing(8)
        counts.addWidget(_icon_label("ticket", theme.TEAL_BRIGHT))
        self.tickets_label = QLabel("0")
        self.tickets_label.setObjectName("cardCount")
        counts.addWidget(self.tickets_label)
        counts.addSpacing(14)
        self.freeze_icon = _icon_label("snowflake", theme.PANEL_OFF)
        counts.addWidget(self.freeze_icon)
        self.freezes_label = QLabel("0")
        self.freezes_label.setObjectName("cardCount")
        counts.addWidget(self.freezes_label)
        counts.addStretch()
        column.addLayout(counts)

        tickets = QHBoxLayout()
        tickets.setSpacing(10)
        self.add_ticket = self._button(
            amount_text("Add Ticket", 1, 1), "ticket", lambda: self.ticket.emit(1)
        )
        self.add_ticket.setObjectName("cardMain")
        tickets.addWidget(self.add_ticket)
        tickets.addWidget(
            self._button(
                amount_text("Remove Ticket", -1, 1), "ticket", lambda: self.ticket.emit(-1)
            )
        )
        column.addLayout(tickets)

        freezes = QHBoxLayout()
        freezes.setSpacing(10)
        self.add_freeze = self._button(
            amount_text("Spanish Freeze", 1, 1), "snowflake", lambda: self.freeze.emit(1)
        )
        freezes.addWidget(self.add_freeze)
        self.remove_freeze = self._button(
            amount_text("Remove Freeze", -1, 1), "snowflake", lambda: self.freeze.emit(-1)
        )
        freezes.addWidget(self.remove_freeze)
        column.addLayout(freezes)

        more = QHBoxLayout()
        more.setSpacing(10)
        more.addWidget(self._button("Rename", "pencil", self.rename.emit))
        danger = self._button("Remove from Class", "trash-2", self.remove.emit, theme.CORAL)
        danger.setObjectName("cardDanger")
        more.addWidget(danger)
        column.addLayout(more)

    def _button(self, text, icon_name, handler, color=None):
        button = QPushButton(text)
        button.setCursor(Qt.PointingHandCursor)
        button.setIcon(icons.icon(icon_name, color or theme.CREAM, ICON_PX))
        button.clicked.connect(lambda checked=False: handler())
        return button

    # ---------- mostrar y ocultar ----------

    def open_for(self, student):
        self.show_student(student)
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()
        self.setFocus()

    def show_student(self, student):
        """Pone en la tarjeta los datos actuales del estudiante."""
        self.title.setText(f"#{student.number} {student.name}")
        self.tickets_label.setText(str(student.tickets))
        self.freezes_label.setText(str(student.freezes))
        active = student.freezes > 0
        self.freezes_label.setStyleSheet(
            f"color: {theme.TEAL_BRIGHT};" if active else f"color: {theme.PANEL_OFF};"
        )
        self.freeze_icon.setPixmap(
            icons.icon(
                "snowflake", theme.TEAL_BRIGHT if active else theme.PANEL_OFF, ICON_PX
            ).pixmap(ICON_PX, ICON_PX)
        )
        self.add_freeze.setProperty("active", active)
        _repolish(self.add_freeze)

    def close_card(self):
        if self.isVisible():
            self.hide()
            self.closed.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(6, 14, 24, 170))

    def mousePressEvent(self, event):
        if not self.card.geometry().contains(event.position().toPoint()):
            self.close_card()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close_card()
        else:
            super().keyPressEvent(event)
