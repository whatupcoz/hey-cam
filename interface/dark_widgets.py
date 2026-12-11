"""Piezas oscuras compartidas por las paginas del panel del profesor:
casilla, contador con - y +, y el estilo de los desplegables."""

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QHBoxLayout, QLineEdit, QPushButton, QWidget

from core.icon_source import icon_path
from interface import icons, theme

BOX_PX = 22


def _arrow_url():
    return icon_path("chevron-down-muted").as_posix()


# Desplegables oscuros con su flechita
COMBO_STYLE = f"""
QComboBox {{
    background-color: {theme.PANEL_CARD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 12px; font-size: 15px; min-width: 110px;
}}
QComboBox:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QComboBox::drop-down {{ border: none; width: 30px; }}
QComboBox::down-arrow {{ image: url("{_arrow_url()}"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
    background-color: {theme.PANEL_CARD}; color: {theme.CREAM};
    selection-background-color: {theme.TEAL}; selection-color: {theme.CREAM};
    border: 1px solid {theme.PANEL_LINE}; outline: none;
}}
"""


class CheckBox(QCheckBox):
    """Casilla pintada a mano: cuadro redondeado y una palomita."""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        text = self.text()
        width = BOX_PX + 2
        if text:
            width += 10 + self.fontMetrics().horizontalAdvance(text)
        return QSize(width, max(BOX_PX + 4, self.fontMetrics().height() + 4))

    def minimumSizeHint(self):
        return self.sizeHint()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        top = (self.height() - BOX_PX) / 2
        box = QRectF(1.5, top + 1.5, BOX_PX - 3, BOX_PX - 3)
        if self.isChecked():
            painter.setPen(QPen(QColor(theme.TEAL_BRIGHT), 2))
            painter.setBrush(QColor(theme.TEAL))
        else:
            border = theme.TEAL_BRIGHT if self.underMouse() else theme.PANEL_LINE
            painter.setPen(QPen(QColor(border), 2))
            painter.setBrush(QColor(theme.PANEL_FIELD))
        painter.drawRoundedRect(box, 6, 6)
        if self.isChecked():
            icons.paint_icon(
                painter, QRectF(4, top + 4, BOX_PX - 8, BOX_PX - 8), "check", theme.CREAM
            )
        if self.text():
            painter.setPen(QColor(theme.CREAM))
            painter.drawText(
                QRectF(BOX_PX + 10, 0, self.width() - BOX_PX - 10, self.height()),
                Qt.AlignVCenter | Qt.AlignLeft,
                self.text(),
            )

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)


STEPPER_STYLE = f"""
QPushButton#stepBtn {{
    background-color: {theme.PANEL_LINE}; border: none; border-radius: 10px;
}}
QPushButton#stepBtn:hover {{ background-color: #35597A; }}
QLineEdit#stepValue {{
    color: {theme.CREAM}; font-size: 16px; font-weight: bold;
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 10px; padding: 4px;
}}
QLineEdit#stepValue:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
"""


class Stepper(QWidget):
    """Numero con botones - y +; tambien se puede escribir. Usa los mismos
    metodos que un QSpinBox (value, setValue, setRange)."""

    valueChanged = Signal(int)

    def __init__(self, minimum, maximum, value, field_width=46):
        super().__init__()
        self._min, self._max, self._value = minimum, maximum, value
        self.setStyleSheet(STEPPER_STYLE)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.minus = self._button("minus", -1)
        row.addWidget(self.minus)
        self.edit = QLineEdit(str(value))
        self.edit.setObjectName("stepValue")
        self.edit.setAlignment(Qt.AlignCenter)
        self.edit.setFixedWidth(field_width)
        self.edit.setValidator(QIntValidator(0, 99999, self.edit))
        self.edit.editingFinished.connect(self._typed)
        row.addWidget(self.edit)
        self.plus = self._button("plus", 1)
        row.addWidget(self.plus)

    def _button(self, icon_name, step):
        button = QPushButton()
        button.setObjectName("stepBtn")
        button.setCursor(Qt.PointingHandCursor)
        button.setFixedSize(34, 34)
        button.setIcon(icons.icon(icon_name, theme.CREAM, 16))
        button.clicked.connect(lambda checked=False: self.setValue(self._value + step))
        return button

    def _typed(self):
        text = self.edit.text().strip()
        self.setValue(int(text) if text.isdigit() else self._value)
        self.edit.setText(str(self._value))

    def setEnabled(self, enabled):
        super().setEnabled(enabled)
        self.edit.setEnabled(enabled)

    def value(self):
        return self._value

    def setRange(self, minimum, maximum):
        self._min, self._max = minimum, maximum
        self.setValue(self._value)

    def setValue(self, value):
        value = max(self._min, min(self._max, int(value)))
        self.edit.setText(str(value))
        if value == self._value:
            return
        self._value = value
        self.valueChanged.emit(value)


class Switch(QAbstractButton):
    """Interruptor deslizante con su texto a la derecha (por ejemplo,
    Visible u Hidden). Se usa como un boton marcable."""

    TRACK_W = 46
    TRACK_H = 26

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setText(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.TabFocus)

    def sizeHint(self):
        width = self.TRACK_W
        if self.text():
            width += 10 + 62
        return QSize(width, self.TRACK_H + 4)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setOpacity(1.0 if self.isEnabled() else 0.55)
        top = (self.height() - self.TRACK_H) / 2
        track = QRectF(1, top, self.TRACK_W - 2, self.TRACK_H)
        on = self.isChecked()
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.TEAL if on else theme.PANEL_LINE))
        painter.drawRoundedRect(track, self.TRACK_H / 2, self.TRACK_H / 2)
        knob = self.TRACK_H - 8
        x = track.right() - knob - 4 if on else track.left() + 4
        painter.setBrush(QColor(theme.CREAM))
        painter.drawEllipse(QRectF(x, top + 4, knob, knob))
        if self.text():
            painter.setPen(QColor(theme.CREAM))
            painter.drawText(
                QRectF(self.TRACK_W + 10, 0, self.width() - self.TRACK_W - 10, self.height()),
                Qt.AlignVCenter | Qt.AlignLeft,
                self.text(),
            )
