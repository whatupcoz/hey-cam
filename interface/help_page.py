"""La pagina Help del panel del profesor: un selector de funciones arriba y,
debajo, los comandos de voz de la funcion elegida, con explicaciones y notas.
El contenido sale de core/help_content.py."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.help_content import command_icon
from interface import icons, theme

SECTION_COLUMNS_MIN_W = 640   # con menos ancho, las secciones van en una columna

HELP_STYLE = f"""
QWidget#helpBody {{ background: transparent; }}
QFrame#helpBar, QFrame#helpCard, QFrame#helpSection, QFrame#helpInfo {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#helpSection {{ border-radius: 16px; background-color: {theme.PANEL_FIELD}; }}
QFrame#helpInfo {{ border-radius: 14px; background-color: {theme.PANEL_FIELD}; }}
QFrame#helpBar QLabel, QFrame#helpCard QLabel, QFrame#helpSection QLabel,
QFrame#helpInfo QLabel {{ background: transparent; }}
QLabel#helpBarText {{ color: {theme.MUTED}; font-size: 14px; }}
QLabel#helpTitle {{ color: {theme.CREAM}; font-size: 22px; font-weight: bold; }}
QLabel#helpSub {{ color: {theme.MUTED}; font-size: 14px; }}
QLabel#helpSectionTitle {{ color: {theme.CREAM}; font-size: 16px; font-weight: bold; }}
QLabel#helpNote {{ color: {theme.MUTED}; font-size: 12px; }}
QLabel#helpStepNo {{
    color: {theme.NAVY}; background-color: {theme.TEAL_BRIGHT};
    border-radius: 13px; font-size: 14px; font-weight: bold;
}}
QLabel#helpStep {{ color: {theme.CREAM}; font-size: 15px; }}
QFrame#helpCommand {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 12px;
}}
QFrame#helpCommand QLabel {{ background: transparent; color: {theme.CREAM}; font-size: 14px; }}
QPushButton#helpTab {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 14px;
    padding: 7px 12px; font-size: 13px;
}}
QPushButton#helpTab:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#helpTab:checked {{
    background-color: {theme.TEAL}; border-color: {theme.TEAL_BRIGHT}; font-weight: bold;
}}
"""


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            _clear(item.layout())


def _icon_label(name, color, size):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


class HelpPage(QWidget):
    def __init__(self):
        super().__init__()
        self._categories = ()
        self._buttons = {}
        self._current = None
        self._columns = 2
        self.setStyleSheet(HELP_STYLE)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        body = QWidget()
        body.setObjectName("helpBody")
        scroll.setWidget(body)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 6, 0)
        column.setSpacing(12)

        # El selector de funciones
        self.bar = QFrame()
        self.bar.setObjectName("helpBar")
        self.bar.setAttribute(Qt.WA_StyledBackground, True)
        bar_layout = QVBoxLayout(self.bar)
        bar_layout.setContentsMargins(14, 10, 14, 10)
        bar_layout.setSpacing(8)
        bar_layout.addWidget(self._text("Choose a feature:", "helpBarText"))
        self.tabs_grid = QGridLayout()
        self.tabs_grid.setHorizontalSpacing(8)
        self.tabs_grid.setVerticalSpacing(8)
        bar_layout.addLayout(self.tabs_grid)
        column.addWidget(self.bar)

        # El contenido de la funcion elegida
        self.card = QFrame()
        self.card.setObjectName("helpCard")
        self.card.setAttribute(Qt.WA_StyledBackground, True)
        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(12)
        head = QHBoxLayout()
        head.setSpacing(12)
        self.card_icon = QLabel()
        self.card_icon.setFixedSize(32, 32)
        head.addWidget(self.card_icon, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.card_title = self._text("", "helpTitle")
        self.card_sub = self._text("", "helpSub")
        self.card_sub.setWordWrap(True)
        texts.addWidget(self.card_title)
        texts.addWidget(self.card_sub)
        head.addLayout(texts, 1)
        card_layout.addLayout(head)

        self.steps_box = QVBoxLayout()
        self.steps_box.setSpacing(8)
        card_layout.addLayout(self.steps_box)
        self.sections_grid = QGridLayout()
        self.sections_grid.setHorizontalSpacing(12)
        self.sections_grid.setVerticalSpacing(12)
        card_layout.addLayout(self.sections_grid)
        self.notes_box = QVBoxLayout()
        self.notes_box.setSpacing(8)
        card_layout.addLayout(self.notes_box)
        column.addWidget(self.card)
        column.addStretch(1)

    def _text(self, text, name):
        label = QLabel(text)
        label.setObjectName(name)
        label.setTextFormat(Qt.PlainText)
        return label

    # ---------- contenido ----------

    def set_categories(self, categories):
        """Pone las categorias; si ya habia una elegida, se queda en ella."""
        self._categories = tuple(categories)
        _clear(self.tabs_grid)
        self._buttons = {}
        for category in self._categories:
            button = QPushButton(category.label)
            button.setObjectName("helpTab")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.setIcon(icons.icon(category.icon, theme.CREAM, 16))
            button.clicked.connect(
                lambda checked=False, k=category.key: self.show_category(k)
            )
            self._buttons[category.key] = button
        self._layout_tabs()
        keys = [c.key for c in self._categories]
        if keys:
            self.show_category(self._current if self._current in keys else keys[0])

    def show_category(self, key):
        category = next((c for c in self._categories if c.key == key), None)
        if category is None:
            return
        self._current = key
        for name, button in self._buttons.items():
            button.setChecked(name == key)
        self.card_icon.setPixmap(
            icons.icon(category.icon, theme.TEAL_BRIGHT, 32).pixmap(32, 32)
        )
        self.card_title.setText(category.title)
        self.card_sub.setText(category.subtitle)
        self._fill_steps(category)
        self._fill_sections(category)
        self._fill_notes(category)

    def _fill_steps(self, category):
        _clear(self.steps_box)
        if not category.steps:
            return
        frame = QFrame()
        frame.setObjectName("helpSection")
        frame.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(self._text("How to talk to Hey Cam", "helpSectionTitle"))
        for number, text in enumerate(category.steps, 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = self._text(str(number), "helpStepNo")
            badge.setFixedSize(26, 26)
            badge.setAlignment(Qt.AlignCenter)
            row.addWidget(badge)
            step = self._text(text, "helpStep")
            step.setWordWrap(True)
            row.addWidget(step, 1)
            layout.addLayout(row)
        self.steps_box.addWidget(frame)

    def _fill_sections(self, category):
        _clear(self.sections_grid)
        for column in range(3):
            self.sections_grid.setColumnStretch(column, 0)
        columns = self._columns
        for position, section in enumerate(category.sections):
            self.sections_grid.addWidget(
                self._section_frame(section), position // columns, position % columns
            )
        for column in range(columns):
            self.sections_grid.setColumnStretch(column, 1)

    def _section_frame(self, section):
        frame = QFrame()
        frame.setObjectName("helpSection")
        frame.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)
        layout.addWidget(self._text(section.title, "helpSectionTitle"))
        for phrase in section.commands:
            row = QFrame()
            row.setObjectName("helpCommand")
            row.setAttribute(Qt.WA_StyledBackground, True)
            line = QHBoxLayout(row)
            line.setContentsMargins(12, 6, 12, 6)
            line.setSpacing(10)
            line.addWidget(_icon_label(command_icon(phrase), theme.TEAL_BRIGHT, 16))
            text = self._text(phrase, "helpCommandText")
            text.setWordWrap(True)
            line.addWidget(text, 1)
            layout.addWidget(row)
        if section.note:
            note = self._text(section.note, "helpNote")
            note.setWordWrap(True)
            layout.addWidget(note)
        layout.addStretch(1)
        return frame

    def _fill_notes(self, category):
        _clear(self.notes_box)
        for text in category.notes:
            frame = QFrame()
            frame.setObjectName("helpInfo")
            frame.setAttribute(Qt.WA_StyledBackground, True)
            line = QHBoxLayout(frame)
            line.setContentsMargins(14, 10, 14, 10)
            line.setSpacing(12)
            line.addWidget(_icon_label("info", theme.TEAL_BRIGHT, 20), 0, Qt.AlignTop)
            label = self._text(text, "helpStep")
            label.setWordWrap(True)
            line.addWidget(label, 1)
            self.notes_box.addWidget(frame)

    # ---------- ajuste al ancho ----------

    def _layout_tabs(self):
        """Los botones del selector en tantas columnas como quepan."""
        while self.tabs_grid.count():
            self.tabs_grid.takeAt(0)
        buttons = list(self._buttons.values())
        if not buttons:
            return
        available = max(200, self.width() - 40)
        per_row, used = 0, 0
        for button in buttons:
            width = button.sizeHint().width() + 8
            if per_row and used + width > available:
                break
            per_row += 1
            used += width
        per_row = max(1, per_row)
        for index, button in enumerate(buttons):
            self.tabs_grid.addWidget(button, index // per_row, index % per_row)
        self.tabs_grid.setColumnStretch(per_row, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._layout_tabs()
        columns = 2 if self.width() >= SECTION_COLUMNS_MIN_W else 1
        if columns != self._columns:
            self._columns = columns
            if self._current is not None:
                self.show_category(self._current)
