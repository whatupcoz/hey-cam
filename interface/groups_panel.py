from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.grouping import (
    HIGH,
    LOW,
    MEDIUM,
    NONE,
    generate_groups,
    move_student,
    swap_students,
    violations,
)
from core.group_timeline import CHOICES, LABELS, resolve_style
from core.grouping_summary import level_counts, level_text, present_text
from core.tracker_store import TrackerError
from interface import icons, theme
from interface.dark_widgets import CheckBox, Stepper
from interface.groups_display import GroupsDisplay, team_color
from interface.leaderboard_page import DIALOG_STYLE, LEADERBOARD_STYLE
from interface.screens import has_private_screen, private_screen

LEVEL_NAMES = [
    (NONE, "Unclassified"),
    (HIGH, "High"),
    (MEDIUM, "Medium"),
    (LOW, "Low"),
]

RULE_TEXT = {
    "two_low": "has two low-level students",
    "low_without_high": "has a low-level student with no high-level student",
}

ANIMATION_LABELS = {
    "random": "Random", "deal": "Deal", "slide": "Slide", "fly": "Fly",
}

# Color de cada nivel (puntos del resumen y botones de "Edit Levels")
LEVEL_COLORS = {
    HIGH: theme.GREEN, MEDIUM: theme.GOLD, LOW: theme.CORAL, NONE: theme.MUTED,
}
LEVEL_OBJECT_NAMES = {HIGH: "lvlHigh", MEDIUM: "lvlMedium", LOW: "lvlLow"}
LEVEL_BUTTONS = ((HIGH, "H"), (MEDIUM, "M"), (LOW, "L"))
LEVEL_TIPS = {HIGH: "High", MEDIUM: "Medium", LOW: "Low"}
SIDE_W = 232   # ancho de la tarjeta Quick Actions

STYLE = LEADERBOARD_STYLE + f"""
QWidget#groupsPanel {{ background: transparent; }}
QWidget#panelContent {{ background: transparent; }}
QFrame#card {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#card QLabel {{ background: transparent; }}
QLabel#cardTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QLabel#info {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#status {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#header {{ color: {theme.MUTED}; font-size: 13px; font-weight: bold; }}
QLabel#cell {{ color: {theme.CREAM}; font-size: 15px; }}
QLabel#cellMuted {{ color: {theme.MUTED}; font-size: 15px; }}
QLabel#levels {{ color: {theme.MUTED}; font-size: 13px; }}
QPushButton#tab {{
    background-color: transparent; color: {theme.MUTED};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 7px 16px; font-size: 14px;
}}
QPushButton#tab:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#tab:checked {{
    background-color: {theme.TEAL}; color: {theme.CREAM};
    border-color: {theme.TEAL}; font-weight: bold;
}}
QLabel#problem {{
    color: {theme.GOLD}; background-color: rgba(245, 184, 46, 28);
    border-radius: 12px; padding: 10px 12px; font-size: 13px;
}}
QLabel#chip {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border-radius: 12px; padding: 5px 12px; font-size: 13px;
}}
QFrame#teamRow {{
    background-color: {theme.PANEL_FIELD}; border-radius: 14px;
}}
QFrame#teamRow QLabel {{ background: transparent; }}
QFrame#card QLabel#chip {{ background-color: {theme.PANEL_FIELD}; }}
QFrame#teamRow QLabel#chip {{ background-color: {theme.PANEL_CARD}; }}
QLabel#teamNames {{ color: {theme.CREAM}; font-size: 15px; }}
QLabel#teamWarn {{ color: {theme.GOLD}; font-size: 16px; font-weight: bold; }}
QFrame#infoBar {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 14px;
}}
QFrame#infoBar[warn="true"] {{ border-color: {theme.GOLD}; }}
QFrame#infoBar QLabel {{ background: transparent; }}
QPushButton#lbPrimary:disabled {{ background-color: #1B5E63; color: {theme.PANEL_OFF}; }}
QPushButton#lbSecondary:disabled {{ color: {theme.PANEL_OFF}; border-color: {theme.PANEL_LINE}; }}
QPushButton#lvlHigh, QPushButton#lvlMedium, QPushButton#lvlLow {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 10px;
    padding: 0px; font-size: 13px; font-weight: bold;
}}
QPushButton#lvlHigh:hover, QPushButton#lvlMedium:hover, QPushButton#lvlLow:hover {{
    border-color: {theme.TEAL_BRIGHT};
}}
QPushButton#lvlHigh:checked {{ background-color: {theme.GREEN}; color: {theme.NAVY}; font-weight: bold; border-color: {theme.GREEN}; }}
QPushButton#lvlMedium:checked {{ background-color: {theme.GOLD}; color: {theme.NAVY}; font-weight: bold; border-color: {theme.GOLD}; }}
QPushButton#lvlLow:checked {{ background-color: {theme.CORAL}; color: {theme.NAVY}; font-weight: bold; border-color: {theme.CORAL}; }}
"""


def _icon_label(name, color, size=18):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


def _card():
    frame = QFrame()
    frame.setObjectName("card")
    frame.setAttribute(Qt.WA_StyledBackground, True)
    return frame


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def pick_dialog(parent, title, fields, ok_text):
    """Cuadro oscuro con uno o dos desplegables. 'fields' es una lista de
    (texto, [(etiqueta, dato), ...]). Devuelve los datos elegidos o None."""
    dialog = QDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
    dialog.setStyleSheet(DIALOG_STYLE)
    dialog.setMinimumWidth(380)
    column = QVBoxLayout(dialog)
    column.setContentsMargins(20, 18, 20, 18)
    column.setSpacing(8)
    combos = []
    for text, items in fields:
        column.addWidget(QLabel(text))
        combo = QComboBox()
        for label, data in items:
            combo.addItem(label, data)
        column.addWidget(combo)
        combos.append(combo)
    column.addSpacing(8)
    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
    )
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    column.addWidget(buttons)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return [combo.currentData() for combo in combos]


class GroupsPanel(QWidget):
    """Panel privado del profesor: presentes de hoy, niveles y creación de
    grupos. Vive en la pagina Smart Grouping. Los grupos se muestran a la
    clase en GroupsDisplay, que solo recibe nombres (nunca niveles)."""

    def __init__(self, store, settings=None):
        super().__init__()
        self.store = store
        self.settings = settings  # para recordar la animación elegida
        self._last_style = None   # la animación de la vez anterior (para no repetir)
        self.class_id = None
        self._loading = False
        self._rows = {}  # número -> (casilla de presente, selector de nivel)
        self._current_levels = {}  # número -> nivel (en la vista de niveles)
        self._placed = False
        self.on_attention = None  # funcion(): pide al profesor mirar este panel

        self.display = GroupsDisplay()
        self.proposal = None   # reparto actual: lista de grupos con números
        self.confirmed = False
        self._options = {"enforce_rules": True, "group_total": None}

        self.setObjectName("groupsPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Grupos (privado)")
        self.setStyleSheet(STYLE)
        self.resize(900, 780)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)

        outer.addLayout(self._build_tabs())

        # Dos vistas que se alternan: caben en el panel sin depender del scroll
        self.groups_view = QWidget()
        groups_column = QVBoxLayout(self.groups_view)
        groups_column.setContentsMargins(0, 0, 0, 0)
        groups_column.setSpacing(12)
        self.creator_box = self._build_creator()
        groups_column.addWidget(self.creator_box)
        middle = QHBoxLayout()
        middle.setSpacing(12)
        middle.addWidget(self._build_groups_card(), 1)
        middle.addWidget(self._build_actions_card(), 0, Qt.AlignTop)
        groups_column.addLayout(middle, 1)

        self.students_view = self._build_students_card()

        # Si una vista no cabe (muchos equipos o estudiantes), solo ella
        # tiene scroll vertical; nunca horizontal.
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        content = QWidget()
        content.setObjectName("panelContent")
        self.scroll.setWidget(content)
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 6, 0)
        column.setSpacing(0)
        column.addWidget(self.groups_view)
        column.addWidget(self.students_view)
        column.addStretch(1)
        outer.addWidget(self.scroll, 1)

        outer.addWidget(self._build_info_bar())
        self.students_view.hide()
        self._fill_teams()

    def _build_tabs(self):
        row = QHBoxLayout()
        row.setSpacing(8)
        self.tab_groups = QPushButton("Groups")
        self.tab_students = QPushButton("Students")
        for button, name in ((self.tab_groups, "groups"), (self.tab_students, "students")):
            button.setObjectName("tab")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.clicked.connect(lambda checked=False, n=name: self.show_tab(n))
            row.addWidget(button)
        self.tab_groups.setIcon(icons.icon("layers", theme.CREAM, 18))
        self.tab_students.setIcon(icons.icon("user", theme.CREAM, 18))
        self.tab_groups.setChecked(True)
        row.addStretch(1)
        self.title_label = QLabel("")
        self.title_label.setObjectName("info")
        row.addWidget(self.title_label)
        return row

    def show_tab(self, name):
        """Alterna entre la vista de grupos y la de estudiantes."""
        students = name == "students"
        self.groups_view.setVisible(not students)
        self.students_view.setVisible(students)
        self.tab_groups.setChecked(not students)
        self.tab_students.setChecked(students)
        self.scroll.verticalScrollBar().setValue(0)

    # ---------- piezas ----------

    def _build_creator(self):
        card = _card()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 10, 16, 10)
        row.setSpacing(12)

        row.addWidget(QLabel("Group size"))
        self.size_spin = Stepper(2, 10, 3)
        row.addWidget(self.size_spin)
        row.addSpacing(6)

        create = QPushButton("Create Groups")
        create.setObjectName("lbPrimary")
        create.setCursor(Qt.PointingHandCursor)
        create.setIcon(icons.icon("users", theme.CREAM, 18))
        create.clicked.connect(lambda checked=False: self.create_groups())
        row.addWidget(create)

        reshuffle = QPushButton("Shuffle again")
        reshuffle.setObjectName("lbSecondary")
        reshuffle.setCursor(Qt.PointingHandCursor)
        reshuffle.setIcon(icons.icon("shuffle", theme.CREAM, 18))
        reshuffle.clicked.connect(lambda checked=False: self.reshuffle())
        row.addWidget(reshuffle)

        row.addStretch(1)
        return card

    def _chip(self, color=None):
        """Etiqueta de resumen; con 'color' lleva un punto de ese color."""
        label = QLabel("")
        label.setObjectName("chip")
        label.setTextFormat(Qt.RichText)
        label._dot = color
        return label

    def _set_chip(self, chip, text):
        chip.setText(text)

    def _build_groups_card(self):
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.groups_title = QLabel("Groups")
        self.groups_title.setObjectName("cardTitle")
        head.addWidget(self.groups_title)
        head.addStretch(1)
        self.present_chip = self._chip()
        head.addWidget(self.present_chip)
        column.addLayout(head)

        self.levels_line = QLabel("")
        self.levels_line.setObjectName("levels")
        self.levels_line.setTextFormat(Qt.RichText)
        self.levels_line.setWordWrap(True)
        column.addWidget(self.levels_line)

        self.problems_box = QVBoxLayout()
        self.problems_box.setSpacing(8)
        column.addLayout(self.problems_box)

        self.teams_box = QVBoxLayout()
        self.teams_box.setSpacing(6)
        column.addLayout(self.teams_box)
        return card

    def _build_actions_card(self):
        card = _card()
        card.setFixedWidth(SIDE_W)
        column = QVBoxLayout(card)
        column.setContentsMargins(14, 14, 14, 14)
        column.setSpacing(8)
        title = QLabel("Quick Actions")
        title.setObjectName("cardTitle")
        column.addWidget(title)

        def action(kind, text, tip, icon_name, handler):
            button = QPushButton(text)
            button.setObjectName(kind)
            button.setToolTip(tip)
            button.setCursor(Qt.PointingHandCursor)
            button.setIcon(icons.icon(icon_name, theme.CREAM, 18))
            button.setStyleSheet("padding: 9px 6px;")
            button.clicked.connect(lambda checked=False: handler())
            return button

        self.move_button = action(
            "lbSecondary", "Move", "Move a student to another team",
            "arrow-right", self.move_dialog,
        )
        self.swap_button = action(
            "lbSecondary", "Swap", "Swap two students between teams",
            "arrow-left-right", self.swap_dialog,
        )
        first = QHBoxLayout()
        first.setSpacing(8)
        first.addWidget(self.move_button)
        first.addWidget(self.swap_button)
        column.addLayout(first)

        self.confirm_button = action(
            "lbPrimary", "Confirm", "Save these groups to the history",
            "check", self.confirm,
        )
        self.hide_button = action(
            "lbSecondary", "Hide", "Hide the groups on the classroom screen",
            "eye-off", self._hide_groups,
        )
        second = QHBoxLayout()
        second.setSpacing(8)
        second.addWidget(self.confirm_button)
        second.addWidget(self.hide_button)
        column.addLayout(second)

        anim = QHBoxLayout()
        anim.setSpacing(8)
        self.animate_check = CheckBox("Animation")
        self.animate_check.setChecked(True)
        anim.addWidget(self.animate_check)
        self.animation_combo = QComboBox()
        self.animation_combo.setStyleSheet(
            "QComboBox { min-width: 60px; padding: 6px 10px; font-size: 14px; }"
        )
        for choice in CHOICES:
            self.animation_combo.addItem(
                ANIMATION_LABELS.get(choice, LABELS.get(choice, choice)), choice
            )
        if self.settings is not None:
            index = self.animation_combo.findData(self.settings.get("groups_animation"))
            if index >= 0:
                self.animation_combo.setCurrentIndex(index)
        self.animation_combo.currentIndexChanged.connect(self._animation_changed)
        anim.addWidget(self.animation_combo, 1)
        column.addLayout(anim)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status")
        self.status_label.setWordWrap(True)
        column.addWidget(self.status_label)
        return card

    def _build_students_card(self):
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        self.students_title = QLabel("Students")
        self.students_title.setObjectName("cardTitle")
        head.addWidget(self.students_title)
        legend = QLabel(
            f'<span style="color:{LEVEL_COLORS[HIGH]};">●</span> H high &nbsp; '
            f'<span style="color:{LEVEL_COLORS[MEDIUM]};">●</span> M medium &nbsp; '
            f'<span style="color:{LEVEL_COLORS[LOW]};">●</span> L low'
        )
        legend.setObjectName("info")
        legend.setTextFormat(Qt.RichText)
        legend.setToolTip("Tap a level to assign it. Tap it again to clear it.")
        head.addWidget(legend)
        head.addStretch(1)
        all_present = QPushButton("Mark All Present")
        all_present.setObjectName("lbSecondary")
        all_present.setCursor(Qt.PointingHandCursor)
        all_present.setIcon(icons.icon("check", theme.CREAM, 18))
        all_present.clicked.connect(lambda checked=False: self.mark_all_present())
        head.addWidget(all_present)
        column.addLayout(head)

        self.body = QWidget()
        self.body.setObjectName("panelBody")
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(24)
        self.grid.setVerticalSpacing(6)
        column.addWidget(self.body)
        return card

    def _build_info_bar(self):
        bar = QFrame()
        bar.setObjectName("infoBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        self.privacy_icon = _icon_label("lock", theme.TEAL_BRIGHT, 20)
        row.addWidget(self.privacy_icon, 0, Qt.AlignTop)
        self.privacy_label = QLabel("")
        self.privacy_label.setObjectName("info")
        self.privacy_label.setWordWrap(True)
        row.addWidget(self.privacy_label, 1)
        self.info_bar = bar
        return bar

    # ---------- los equipos ----------

    def _fill_teams(self):
        """Dibuja una tarjeta por equipo (o el aviso de que aun no hay)."""
        self._clear_layout(self.teams_box)
        groups = self._named_groups() if self.proposal else []
        self.groups_title.setText(f"Groups ({len(groups)})" if groups else "Groups")
        has = bool(groups)
        for button in (
            self.move_button, self.swap_button, self.confirm_button, self.hide_button,
        ):
            button.setEnabled(has)
        if not has:
            hint = QLabel("No groups yet. Choose a size and press Create Groups.")
            hint.setObjectName("cellMuted")
            self.teams_box.addWidget(hint)
            return

        levels = self.store.present_levels(self.class_id)
        warnings = {}
        for index, code in violations(self.proposal, levels):
            warnings.setdefault(index, [])
            text = RULE_TEXT[code]
            if text not in warnings[index]:
                warnings[index].append(text)

        for index, members in enumerate(groups):
            name, background, text_color = team_color(index)
            row = QFrame()
            row.setObjectName("teamRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            line = QHBoxLayout(row)
            line.setContentsMargins(8, 6, 12, 6)
            line.setSpacing(10)

            chip = QLabel(name)
            chip.setFixedWidth(96)
            chip.setAlignment(Qt.AlignCenter)
            chip.setStyleSheet(
                f"background-color: {background}; color: {text_color};"
                " border-radius: 10px; padding: 7px 4px; font-size: 14px;"
                " font-weight: bold;"
            )
            line.addWidget(chip)

            names = QLabel(", ".join(members))
            names.setObjectName("teamNames")
            names.setTextFormat(Qt.PlainText)
            names.setWordWrap(True)
            names.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            line.addWidget(names, 1)

            if index in warnings:
                warn = QLabel("⚠")
                warn.setObjectName("teamWarn")
                warn.setToolTip("Team " + name + " " + " and ".join(warnings[index]))
                line.addWidget(warn)

            count = QLabel(str(len(members)))
            count.setObjectName("chip")
            count.setToolTip("Students in this team")
            line.addWidget(count)
            self.teams_box.addWidget(row)

    def _hide_groups(self):
        self.display.hide()

    # ---------- mostrar ----------

    def show_panel(self):
        self.refresh()
        if self.parent() is not None:  # dentro del panel del profesor
            return
        self.setStyleSheet(STYLE + f"QWidget#groupsPanel {{ background-color: {theme.NAVY}; }}")
        if not self._placed:
            area = private_screen().availableGeometry()
            self.move(
                area.center().x() - self.width() // 2,
                area.center().y() - self.height() // 2,
            )
            self._placed = True
        self.show()
        self.raise_()
        self.activateWindow()

    def _clear_grid(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
            else:
                child = item.layout()
                if child is not None:
                    self._clear_layout(child)

    def refresh(self):
        self._loading = True
        self._clear_grid()
        self._rows = {}
        previous_class = self.class_id
        self.class_id = self.store.active_class_id()
        if self.class_id != previous_class:
            # Se cambió de grupo: el reparto anterior ya no corresponde
            self.proposal = None
            self.confirmed = False
            self._clear_layout(self.problems_box)
            self.status_label.setText("")
            self.display.hide()
            self._fill_teams()

        if has_private_screen():
            self.info_bar.setProperty("warn", False)
            self.privacy_icon.setPixmap(
                icons.icon("lock", theme.TEAL_BRIGHT, 20).pixmap(20, 20)
            )
            self.privacy_label.setText(
                "Levels are private: this page is on your screen, not the "
                "classroom screen."
            )
        else:
            self.info_bar.setProperty("warn", True)
            self.privacy_icon.setPixmap(
                icons.icon("triangle-alert", theme.GOLD, 20).pixmap(20, 20)
            )
            self.privacy_label.setText(
                "Only one screen: students could see the levels. Use this page "
                "before class or while the classroom screen shows something else."
            )
        _repolish(self.info_bar)

        if self.class_id is None:
            empty = QLabel(
                "First create a group and add students in the Leaderboard."
            )
            empty.setObjectName("cellMuted")
            self.grid.addWidget(empty, 0, 0)
            self.title_label.setText("")
            self.students_title.setText("Students")
            self._loading = False
            return

        students = self.store.students(self.class_id)
        levels = self.store.levels(self.class_id)
        absent = set(self.store.absent_numbers(self.class_id))
        self._fill_students(students, levels, absent)
        self._loading = False
        self._update_texts()

    def _fill_students(self, students, levels, absent):
        """Los estudiantes en dos columnas; cada uno con su casilla de presente
        y tres botones de nivel (H, M, L). Un toque asigna; otro toque quita."""
        self._current_levels = {}
        if not students:
            empty = QLabel("This group has no students yet. Add them in the Leaderboard.")
            empty.setObjectName("cellMuted")
            self.grid.addWidget(empty, 0, 0, 1, 2)
            return
        half = (len(students) + 1) // 2
        for position, student in enumerate(students):
            column, row = divmod(position, half)
            cell = QWidget()
            line = QHBoxLayout(cell)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(8)

            number = QLabel(str(student.number))
            number.setObjectName("cellMuted")
            number.setFixedWidth(22)
            line.addWidget(number)

            name = QLabel(student.name)
            name.setObjectName("cell")
            name.setTextFormat(Qt.PlainText)
            name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            line.addWidget(name, 1)

            present = CheckBox()
            present.setToolTip("Present today")
            present.setChecked(student.number not in absent)
            present.toggled.connect(
                lambda checked, n=student.number: self._on_present(n, checked)
            )
            line.addWidget(present)

            buttons = {}
            for level, text in LEVEL_BUTTONS:
                button = QPushButton(text)
                button.setObjectName(LEVEL_OBJECT_NAMES[level])
                button.setToolTip(LEVEL_TIPS[level])
                button.setCheckable(True)
                button.setFixedSize(34, 32)
                button.setCursor(Qt.PointingHandCursor)
                button.setFocusPolicy(Qt.NoFocus)
                button.clicked.connect(
                    lambda checked=False, n=student.number, lv=level: self._on_level_click(n, lv)
                )
                line.addWidget(button)
                buttons[level] = button

            current = levels.get(student.number, NONE)
            self._current_levels[student.number] = current
            self._show_level_buttons(buttons, current)
            self.grid.addWidget(cell, row, column)
            self._rows[student.number] = (present, buttons)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)

    def _show_level_buttons(self, buttons, level):
        for button_level, button in buttons.items():
            button.setChecked(button_level == level)

    def _on_level_click(self, number, level):
        """Un toque asigna el nivel; tocar el mismo otra vez lo quita."""
        if self._loading or number not in self._rows:
            return
        buttons = self._rows[number][1]
        current = self._current_levels.get(number, NONE)
        new_level = NONE if current == level else level
        try:
            self.store.set_level(self.class_id, number, new_level)
        except TrackerError as error:
            self.status_label.setText(f"⚠ {error}")
            self._show_level_buttons(buttons, current)
            return
        self._current_levels[number] = new_level
        self._show_level_buttons(buttons, new_level)
        self._update_texts()
        if self.proposal:
            self._fill_teams()  # los avisos de reglas dependen de los niveles

    # ---------- presentes y niveles ----------

    def _on_present(self, number, checked):
        if self._loading:
            return
        absent = [n for n, (box, _) in self._rows.items() if not box.isChecked()]
        try:
            self.store.set_absent(self.class_id, absent)
        except TrackerError as error:
            self.status_label.setText(f"⚠ {error}")
            return
        self._update_texts()

    def mark_all_present(self):
        if self.class_id is None:
            return
        try:
            self.store.set_absent(self.class_id, [])
        except TrackerError as error:
            self.status_label.setText(f"⚠ {error}")
            return
        self.refresh()

    def _update_texts(self):
        if self.class_id is None:
            return
        name = next(
            (c.name for c in self.store.classes() if c.id == self.class_id), ""
        )
        self.title_label.setText(f"{name}  ·  today {date.today():%d/%m/%Y}")

        total = len(self.store.levels(self.class_id))
        present = self.store.present_levels(self.class_id)
        self.students_title.setText("Students")
        self.tab_students.setText(f"Students ({total})")
        self._set_chip(self.present_chip, present_text(len(present), total))
        parts = []
        for level, count in level_counts(present):
            parts.append(
                f'<span style="color:{LEVEL_COLORS[level]};">●</span> '
                f"{level_text(level, count)}"
            )
        self.levels_line.setText(" &nbsp;&nbsp; ".join(parts))

    # ---------- crear, mezclar y confirmar grupos ----------

    def create_groups(self, enforce_rules=True, group_total=None, size=None):
        """Arma un reparto nuevo con los presentes de hoy."""
        if size:
            self.size_spin.setValue(size)
        self._options = {"enforce_rules": enforce_rules, "group_total": group_total}
        self._run_generation(avoid_current=False)

    def reshuffle(self):
        """Otro reparto distinto al actual, con las mismas opciones."""
        if self.proposal is None:
            self.create_groups()
            return
        self._run_generation(avoid_current=True)

    def _run_generation(self, avoid_current):
        self.show_tab("groups")  # para ver el reparto
        if self.class_id is None:
            self._show_message("First create a group and add students.")
            return
        levels = self.store.present_levels(self.class_id)
        history = self.store.grouping_history(self.class_id)
        avoid = [self.proposal] if (avoid_current and self.proposal) else []
        try:
            result = generate_groups(
                levels,
                self.size_spin.value(),
                history=history,
                avoid=avoid,
                enforce_rules=self._options["enforce_rules"],
                group_total=self._options["group_total"],
            )
        except ValueError as error:
            self._show_message(f"Could not create groups: {error}")
            return

        if not result.ok:
            self._show_problems(result)
            return

        self._clear_layout(self.problems_box)
        self.proposal = result.groups
        self.confirmed = False
        self._update_proposal_text()
        self._last_style = resolve_style(
            self.animation_combo.currentData(), self._last_style
        )
        self.display.show_groups(
            self._named_groups(),
            animate=self.animate_check.isChecked(),
            style=self._last_style,
        )

    def _animation_changed(self, index):
        """El profesor eligió otra animación: se guarda para la próxima vez."""
        if self.settings is None:
            return
        self.settings.set("groups_animation", self.animation_combo.itemData(index))
        if not self.settings.save():
            print(self.settings.problem)

    def confirm(self):
        if not self.proposal:
            self._show_message("There are no groups to confirm yet.")
            return
        if self.confirmed:
            return
        try:
            self.store.save_grouping(self.class_id, self.proposal)
        except TrackerError as error:
            self._show_message(f"Could not confirm: {error}")
            return
        self.confirmed = True
        self._update_proposal_text()

    def _names(self):
        return {s.number: s.name for s in self.store.students(self.class_id)}

    def _named_groups(self):
        names = self._names()
        return [[names.get(n, f"#{n}") for n in group] for group in self.proposal]

    def _update_proposal_text(self, note=None):
        """Tarjetas de los equipos y el estado (confirmado o no) del reparto."""
        lines = []
        if note:
            lines.append(note)
        if not self._options["enforce_rules"]:
            lines.append("Level rules were ignored this time.")
        lines.append(
            "✓ Confirmed: counts toward avoiding repeated pairs."
            if self.confirmed
            else "Not confirmed yet. Press Confirm Groups to save them to the history."
        )
        self.status_label.setText("\n\n".join(lines))
        self._fill_teams()

    def _show_message(self, text):
        self.status_label.setText(text)

    def _show_problems(self, result):
        self._clear_layout(self.problems_box)
        for problem in result.problems:
            label = QLabel("⚠ " + problem.message)
            label.setObjectName("problem")
            label.setWordWrap(True)
            self.problems_box.addWidget(label)

        row = QHBoxLayout()
        suggested = next(
            (p.suggested_groups for p in result.problems if p.suggested_groups), 0
        )
        if suggested:
            use = QPushButton(f"Use {suggested} groups")
            use.setObjectName("lbPrimary")
            use.setCursor(Qt.PointingHandCursor)
            use.clicked.connect(
                lambda checked=False, n=suggested: self.create_groups(group_total=n)
            )
            row.addWidget(use)
        if any(p.code != "no_students" for p in result.problems):
            ignore = QPushButton("Ignore levels this time")
            ignore.setObjectName("lbSecondary")
            ignore.setCursor(Qt.PointingHandCursor)
            ignore.clicked.connect(
                lambda checked=False: self.create_groups(enforce_rules=False)
            )
            row.addWidget(ignore)
        row.addStretch()
        self.problems_box.addLayout(row)

    # ---------- mover estudiantes a mano ----------

    def _student_items(self):
        names = self._names()
        items = []
        for index, group in enumerate(self.proposal):
            team = team_color(index)[0]
            for number in group:
                items.append((f"{names.get(number, f'#{number}')} ({team})", number))
        return items

    def move_dialog(self):
        if not self.proposal:
            return
        teams = [
            (f"Team {team_color(index)[0]}", index)
            for index in range(len(self.proposal))
        ]
        chosen = pick_dialog(
            self,
            "Move student",
            [("Student", self._student_items()), ("Move to", teams)],
            "Move",
        )
        if chosen is None:
            return
        number, target = chosen
        self._apply_edit(lambda groups: move_student(groups, number, target))

    def swap_dialog(self):
        if not self.proposal:
            return
        chosen = pick_dialog(
            self,
            "Swap students",
            [("First student", self._student_items()),
             ("Second student", self._student_items())],
            "Swap",
        )
        if chosen is None:
            return
        first, second = chosen
        self._apply_edit(lambda groups: swap_students(groups, first, second))

    def _apply_edit(self, edit):
        if not self.proposal:
            return
        if self.confirmed:
            self._update_proposal_text(
                note="These groups are already confirmed. To change them, "
                "create or shuffle again."
            )
            return
        try:
            new_groups = edit(self.proposal)
        except ValueError as error:
            self._update_proposal_text(note=f"Nothing changed: {error}")
            return
        if new_groups == self.proposal:
            self._update_proposal_text(note="That change does not modify anything.")
            return
        self.proposal = new_groups
        self._update_proposal_text()
        self.display.show_groups(self._named_groups())

    # ---------- comandos de voz ----------

    def _sync(self):
        """Pone al día el grupo activo antes de un comando de voz."""
        if self.store.active_class_id() != self.class_id:
            self.refresh()

    def _request_attention(self):
        """Pide al profesor mirar este panel (por ejemplo, si por voz no se
        pudieron crear los grupos)."""
        if self.on_attention is not None:
            self.on_attention()
        else:
            self.show_panel()

    def _voice_result(self, before):
        """Mensaje para el panel de voz después de crear o mezclar grupos."""
        if self.proposal is before:
            # No se pudo: el panel explica por qué y el profesor decide
            self._request_attention()
            return "No se pudieron crear los grupos: mira el panel en tu pantalla"
        return f"{len(self.proposal)} grupos creados"

    def voice_create(self, size):
        self._sync()
        before = self.proposal
        self.create_groups(size=size)
        return self._voice_result(before)

    def voice_reshuffle(self):
        self._sync()
        before = self.proposal
        self.reshuffle()
        return self._voice_result(before)

    def voice_confirm(self):
        self._sync()
        if not self.proposal:
            return "Todavía no hay grupos que confirmar"
        if self.confirmed:
            return "Los grupos ya estaban confirmados"
        self.confirm()
        return "Grupos confirmados" if self.confirmed else "No se pudieron confirmar"

    def voice_show(self):
        self._sync()
        if not self.proposal:
            return "Todavía no hay grupos"
        # Al volver a mostrarlos no se repite la animación: aparecen completos
        self.display.show_groups(self._named_groups(), animate=False)
        return "Grupos visibles"

    def voice_team(self, position):
        self._sync()
        if not self.proposal:
            return "Todavía no hay grupos"
        name = team_color(position)[0]
        if position >= len(self.proposal):
            return f"No hay un equipo {name} en este reparto"
        self.display.show_groups(self._named_groups(), only=position)
        return f"Mostrando el equipo {name}"
    
    def voice_hide(self):
        self.display.hide()
        return "Grupos ocultos"
    
    # ---------- cierre ----------

    def closeEvent(self, event):
        self.display.close()
        super().closeEvent(event)