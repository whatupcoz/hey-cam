from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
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
from core.tracker_store import TrackerError
from interface.groups_display import GroupsDisplay, team_color
from interface.screens import has_private_screen, private_screen

LEVEL_NAMES = [
    (NONE, "Sin clasificar"),
    (HIGH, "Alto"),
    (MEDIUM, "Medio"),
    (LOW, "Bajo"),
]

RULE_TEXT = {
    "two_low": "tiene a dos estudiantes de nivel bajo",
    "low_without_high": "tiene a alguien de nivel bajo sin nadie de nivel alto",
}

STYLE = """
QWidget#groupsPanel { background-color: #FAF6EC; }
QWidget#panelBody { background: transparent; }
QLabel { color: #12263A; font-size: 13px; }
QLabel#privacyOk {
    color: #12452F; background-color: #DDF3E6; border-radius: 6px; padding: 8px;
}
QLabel#privacyWarn {
    color: #7A3E00; background-color: #FFE9C7; border-radius: 6px; padding: 8px;
}
QLabel#problem {
    color: #7A3E00; background-color: #FFE9C7; border-radius: 6px; padding: 8px;
}
QLabel#proposal {
    background-color: #FFFFFF; border: 1px solid #D6CDB6;
    border-radius: 6px; padding: 8px;
}
QLabel#summary { font-weight: bold; }
QLabel#header { font-weight: bold; }
QCheckBox { color: #12263A; }
QComboBox, QSpinBox {
    background-color: #FFFFFF;
    color: #12263A;
    border: 1px solid #12263A;
    border-radius: 4px;
    padding: 3px;
}
QComboBox QAbstractItemView {
    background-color: #FFFFFF;
    color: #12263A;
    selection-background-color: #1F8A8A;
    selection-color: #FAF6EC;
}
QPushButton {
    background-color: #E4DDCB;
    color: #12263A;
    border: none;
    border-radius: 6px;
    padding: 7px 12px;
}
QPushButton:hover { background-color: #D6CDB6; }
QPushButton#primary { background-color: #1F8A8A; color: #FAF6EC; font-weight: bold; }
QPushButton#primary:hover { background-color: #187272; }
QScrollArea { border: none; background: transparent; }
QPushButton#lvlHigh, QPushButton#lvlMedium, QPushButton#lvlLow {
    background-color: #FFFFFF;
    border: 1px solid #12263A;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 12px;
}
QPushButton#lvlHigh:checked { background-color: #7FD6B5; font-weight: bold; }
QPushButton#lvlMedium:checked { background-color: #F5D27A; font-weight: bold; }
QPushButton#lvlLow:checked { background-color: #F29E94; font-weight: bold; }
QLabel#hint { color: #5B6B7A; }
"""

LEVEL_OBJECT_NAMES = {HIGH: "lvlHigh", MEDIUM: "lvlMedium", LOW: "lvlLow"}


class GroupsPanel(QWidget):
    """Panel privado del profesor: presentes de hoy, niveles y creación de
    grupos. Se abre en la pantalla que no es la del aula. Los grupos se
    muestran a la clase en GroupsDisplay, que solo recibe nombres."""

    def __init__(self, store, settings=None):
        super().__init__()
        self.store = store
        self.settings = settings  # para recordar la animación elegida
        self._last_style = None   # la animación de la vez anterior (para no repetir)
        self.class_id = None
        self._loading = False
        self._rows = {}  # número -> (casilla de presente, selector de nivel)
        self._levels_mode = False  # vista "Editar niveles": la lista ocupa toda la página
        self._hidden_for_levels = []  # lo que se ocultó al entrar a esa vista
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
        self.resize(620, 780)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self.privacy_label = QLabel("")
        self.privacy_label.setWordWrap(True)
        layout.addWidget(self.privacy_label)

        self.title_label = QLabel("")
        self.title_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.title_label)

        self.summary_label = QLabel("")
        self.summary_label.setObjectName("summary")
        self.summary_label.setWordWrap(True)
        layout.addWidget(self.summary_label)

        self.levels_hint = QLabel(
            "Toca un nivel para asignarlo. Vuelve a tocarlo para quitarlo."
        )
        self.levels_hint.setObjectName("hint")
        self.levels_hint.hide()
        layout.addWidget(self.levels_hint)

        self.creator_box = self._build_creator()
        layout.addWidget(self.creator_box)

        self.problems_box = QVBoxLayout()
        layout.addLayout(self.problems_box)

        self.proposal_label = QLabel("")
        self.proposal_label.setObjectName("proposal")
        self.proposal_label.setTextFormat(Qt.PlainText)
        self.proposal_label.setWordWrap(True)
        self.proposal_label.hide()
        layout.addWidget(self.proposal_label)

        self.move_box = self._build_move_controls()
        layout.addWidget(self.move_box)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.body.setObjectName("panelBody")
        self.grid = QGridLayout(self.body)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(6)
        scroll.setWidget(self.body)
        layout.addWidget(scroll, 1)

        buttons = QHBoxLayout()
        self.levels_button = QPushButton("Editar niveles")
        self.levels_button.clicked.connect(
            lambda checked=False: self.toggle_levels_mode()
        )
        buttons.addWidget(self.levels_button)
        all_present = QPushButton("Todos presentes")
        all_present.clicked.connect(lambda checked=False: self.mark_all_present())
        buttons.addWidget(all_present)
        buttons.addStretch()
        layout.addLayout(buttons)

    def _build_creator(self):
        box = QWidget()
        outer = QVBoxLayout(box)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        top = QHBoxLayout()
        top.addWidget(QLabel("Tamaño del grupo:"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(2, 10)
        self.size_spin.setValue(3)
        top.addWidget(self.size_spin)
        create = QPushButton("Crear grupos")
        create.setObjectName("primary")
        create.clicked.connect(lambda checked=False: self.create_groups())
        top.addWidget(create)
        reshuffle = QPushButton("Mezclar de nuevo")
        reshuffle.clicked.connect(lambda checked=False: self.reshuffle())
        top.addWidget(reshuffle)
        self.animate_check = QCheckBox("Animación")
        self.animate_check.setChecked(True)
        top.addWidget(self.animate_check)
        self.animation_combo = QComboBox()
        for choice in CHOICES:
            self.animation_combo.addItem(LABELS[choice], choice)
        if self.settings is not None:
            index = self.animation_combo.findData(self.settings.get("groups_animation"))
            if index >= 0:
                self.animation_combo.setCurrentIndex(index)
        self.animation_combo.currentIndexChanged.connect(self._animation_changed)
        top.addWidget(self.animation_combo)
        top.addStretch()
        outer.addLayout(top)

        bottom = QHBoxLayout()
        confirm = QPushButton("Confirmar")
        confirm.setObjectName("primary")
        confirm.clicked.connect(lambda checked=False: self.confirm())
        bottom.addWidget(confirm)
        hide_button = QPushButton("Ocultar grupos")
        hide_button.clicked.connect(lambda checked=False: self.display.hide())
        bottom.addWidget(hide_button)
        bottom.addStretch()
        outer.addLayout(bottom)
        return box

    def _new_combo(self):
        combo = QComboBox()
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(12)
        return combo

    def _build_move_controls(self):
        box = QWidget()
        outer = QVBoxLayout(box)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(6)

        move_row = QHBoxLayout()
        move_row.addWidget(QLabel("Mover:"))
        self.move_student_combo = self._new_combo()
        move_row.addWidget(self.move_student_combo, 1)
        move_row.addWidget(QLabel("→"))
        self.move_team_combo = self._new_combo()
        move_row.addWidget(self.move_team_combo, 1)
        move_button = QPushButton("Mover")
        move_button.clicked.connect(lambda checked=False: self.move_selected())
        move_row.addWidget(move_button)
        outer.addLayout(move_row)

        swap_row = QHBoxLayout()
        swap_row.addWidget(QLabel("Intercambiar:"))
        self.swap_a_combo = self._new_combo()
        swap_row.addWidget(self.swap_a_combo, 1)
        swap_row.addWidget(QLabel("⇄"))
        self.swap_b_combo = self._new_combo()
        swap_row.addWidget(self.swap_b_combo, 1)
        swap_button = QPushButton("Intercambiar")
        swap_button.clicked.connect(lambda checked=False: self.swap_selected())
        swap_row.addWidget(swap_button)
        outer.addLayout(swap_row)

        box.hide()
        return box

    # ---------- mostrar ----------

    def show_panel(self):
        self.refresh()
        if self.parent() is not None:  # dentro del panel del profesor
            return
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
            self.proposal_label.hide()
            self.move_box.hide()
            self.display.hide()
            # Si se estaba en la vista de niveles, no se vuelve a mostrar un reparto viejo
            self._hidden_for_levels = [
                w for w in self._hidden_for_levels if w is self.creator_box
            ]

        if has_private_screen():
            self.privacy_label.setObjectName("privacyOk")
            self.privacy_label.setText(
                "🔒 Esta página muestra niveles. El panel está en tu pantalla, no en "
                "la del aula, y los niveles no aparecen en lo que ven los estudiantes."
            )
        else:
            self.privacy_label.setObjectName("privacyWarn")
            self.privacy_label.setText(
                "⚠ Solo hay una pantalla. Si los estudiantes la ven, verán los "
                "niveles: úsala antes de clase o con la pantalla del aula mostrando "
                "otra cosa."
            )
        self.privacy_label.setStyleSheet(STYLE)  # vuelve a aplicar el estilo nuevo

        if self.class_id is None:
            self.grid.addWidget(
                QLabel(
                    "Primero crea un grupo y agrega estudiantes en el "
                    "seguimiento (Leaderboard)."
                ),
                0, 0,
            )
            self.title_label.setText("")
            self.summary_label.setText("")
            self._loading = False
            return

        students = self.store.students(self.class_id)
        levels = self.store.levels(self.class_id)
        absent = set(self.store.absent_numbers(self.class_id))

        if self._levels_mode:
            self._fill_levels_grid(students, levels, absent)
        else:
            for column, text in enumerate(("#", "Nombre", "Presente", "Nivel")):
                header = QLabel(text)
                header.setObjectName("header")
                self.grid.addWidget(header, 0, column)

            for row, student in enumerate(students, start=1):
                self.grid.addWidget(QLabel(str(student.number)), row, 0)
                name = QLabel(student.name)
                name.setTextFormat(Qt.PlainText)
                self.grid.addWidget(name, row, 1)

                present = QCheckBox()
                present.setChecked(student.number not in absent)
                present.toggled.connect(
                    lambda checked, number=student.number: self._on_present(number, checked)
                )
                self.grid.addWidget(present, row, 2, alignment=Qt.AlignCenter)

                combo = QComboBox()
                for level, text in LEVEL_NAMES:
                    combo.addItem(text, level)
                combo.setCurrentIndex(combo.findData(levels.get(student.number, NONE)))
                combo.activated.connect(
                    lambda index, number=student.number, box=combo: self._on_level(
                        number, box.itemData(index)
                    )
                )
                self.grid.addWidget(combo, row, 3)
                self._rows[student.number] = (present, combo)

            if not students:
                self.grid.addWidget(
                    QLabel("Este grupo todavía no tiene estudiantes. Agrégalos con ➕ en el seguimiento."),
                    1, 0, 1, 4,
                )
        self.grid.setColumnStretch(1, 1)
        self.grid.setRowStretch(len(students) + 2, 1)
        self._loading = False
        self._update_texts()

    # ---------- vista "Editar niveles" ----------

    def toggle_levels_mode(self):
        """Entra o sale de la vista de niveles: oculta lo de crear grupos para
        que la lista de estudiantes ocupe toda la página."""
        self._levels_mode = not self._levels_mode
        if self._levels_mode:
            candidates = (self.creator_box, self.proposal_label, self.move_box)
            self._hidden_for_levels = [w for w in candidates if not w.isHidden()]
            for widget in self._hidden_for_levels:
                widget.hide()
            self.levels_hint.show()
            self.levels_button.setText("Volver a grupos")
        else:
            for widget in self._hidden_for_levels:
                widget.show()
            self._hidden_for_levels = []
            self.levels_hint.hide()
            self.levels_button.setText("Editar niveles")
        self.refresh()

    def _fill_levels_grid(self, students, levels, absent):
        """Los estudiantes en dos columnas; cada uno con tres botones de nivel."""
        self._current_levels = {}
        if not students:
            self.grid.addWidget(
                QLabel("Este grupo todavía no tiene estudiantes. Agrégalos con ➕ en el seguimiento."),
                0, 0, 1, 2,
            )
            return
        half = (len(students) + 1) // 2
        for position, student in enumerate(students):
            column, row = divmod(position, half)
            cell = QWidget()
            line = QHBoxLayout(cell)
            line.setContentsMargins(0, 0, 0, 0)
            line.setSpacing(6)

            number = QLabel(str(student.number))
            number.setFixedWidth(24)
            line.addWidget(number)

            name = QLabel(student.name)
            name.setTextFormat(Qt.PlainText)
            name.setMinimumWidth(40)
            line.addWidget(name, 1)

            present = QCheckBox()
            present.setToolTip("Presente hoy")
            present.setChecked(student.number not in absent)
            present.toggled.connect(
                lambda checked, n=student.number: self._on_present(n, checked)
            )
            line.addWidget(present)

            buttons = {}
            for level, text in LEVEL_NAMES:
                if level == NONE:
                    continue
                button = QPushButton(text)
                button.setObjectName(LEVEL_OBJECT_NAMES[level])
                button.setCheckable(True)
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
            self.summary_label.setText(f"⚠ {error}")
            self._show_level_buttons(buttons, current)
            return
        self._current_levels[number] = new_level
        self._show_level_buttons(buttons, new_level)
        self._update_texts()

    # ---------- presentes y niveles ----------

    def _on_present(self, number, checked):
        if self._loading:
            return
        absent = [n for n, (box, _) in self._rows.items() if not box.isChecked()]
        try:
            self.store.set_absent(self.class_id, absent)
        except TrackerError as error:
            self.summary_label.setText(f"⚠ {error}")
            return
        self._update_texts()

    def _on_level(self, number, level):
        if self._loading:
            return
        try:
            self.store.set_level(self.class_id, number, level)
        except TrackerError as error:
            self.summary_label.setText(f"⚠ {error}")
            return
        self._update_texts()

    def mark_all_present(self):
        if self.class_id is None:
            return
        try:
            self.store.set_absent(self.class_id, [])
        except TrackerError as error:
            self.summary_label.setText(f"⚠ {error}")
            return
        self.refresh()

    def _update_texts(self):
        if self.class_id is None:
            return
        name = next(
            (c.name for c in self.store.classes() if c.id == self.class_id), ""
        )
        self.title_label.setText(f"{name}  ·  hoy {date.today():%d/%m/%Y}")

        total = len(self.store.levels(self.class_id))
        present = self.store.present_levels(self.class_id)
        counts = {level: 0 for level, _ in LEVEL_NAMES}
        for level in present.values():
            counts[level] += 1
        self.summary_label.setText(
            f"Presentes: {len(present)} de {total}  ·  Alto: {counts[HIGH]}  ·  "
            f"Medio: {counts[MEDIUM]}  ·  Bajo: {counts[LOW]}  ·  "
            f"Sin clasificar: {counts[NONE]}"
        )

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
        if self._levels_mode:
            self.toggle_levels_mode()  # volver a la vista de grupos para ver el reparto
        if self.class_id is None:
            self._show_message("Primero crea un grupo y agrega estudiantes.")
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
            self._show_message(f"No se pudo crear: {error}")
            return

        if not result.ok:
            self._show_problems(result)
            return

        self._clear_layout(self.problems_box)
        self.proposal = result.groups
        self.confirmed = False
        self._populate_move_controls()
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
            self._show_message("Todavía no hay grupos que confirmar.")
            return
        if self.confirmed:
            return
        try:
            self.store.save_grouping(self.class_id, self.proposal)
        except TrackerError as error:
            self._show_message(f"No se pudo confirmar: {error}")
            return
        self.confirmed = True
        self._update_proposal_text()

    def _names(self):
        return {s.number: s.name for s in self.store.students(self.class_id)}

    def _named_groups(self):
        names = self._names()
        return [[names.get(n, f"#{n}") for n in group] for group in self.proposal]

    def _update_proposal_text(self, note=None):
        lines = []
        if note:
            lines.append(note)
            lines.append("")
        if not self._options["enforce_rules"]:
            lines.append("Esta vez se ignoraron las reglas de nivel.")
        for index, members in enumerate(self._named_groups()):
            team = team_color(index)[0]
            lines.append(f"Team {team}: " + ", ".join(members))

        # Avisos de reglas: solo aquí, en el panel privado
        levels = self.store.present_levels(self.class_id)
        seen = set()
        for index, code in violations(self.proposal, levels):
            if (index, code) in seen:
                continue
            seen.add((index, code))
            lines.append(f"⚠ Team {team_color(index)[0]} {RULE_TEXT[code]}.")

        lines.append("")
        lines.append(
            "✓ Confirmado: cuenta para no repetir parejas."
            if self.confirmed
            else "Sin confirmar: pulsa Confirmar para guardarlo en el historial."
        )
        self.proposal_label.setText("\n".join(lines))
        self.proposal_label.show()
        self.move_box.show()

    def _show_message(self, text):
        self.proposal_label.setText(text)
        self.proposal_label.show()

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
            use = QPushButton(f"Usar {suggested} grupos")
            use.clicked.connect(
                lambda checked=False, n=suggested: self.create_groups(group_total=n)
            )
            row.addWidget(use)
        if any(p.code != "no_students" for p in result.problems):
            ignore = QPushButton("Ignorar los niveles esta vez")
            ignore.clicked.connect(
                lambda checked=False: self.create_groups(enforce_rules=False)
            )
            row.addWidget(ignore)
        row.addStretch()
        self.problems_box.addLayout(row)
        self.proposal_label.hide()

    # ---------- mover estudiantes a mano ----------

    def _populate_move_controls(self):
        """Llena los selectores con el reparto actual, conservando lo elegido."""
        combos = (
            self.move_student_combo,
            self.swap_a_combo,
            self.swap_b_combo,
            self.move_team_combo,
        )
        chosen = [combo.currentData() for combo in combos]
        for combo in combos:
            combo.blockSignals(True)
            combo.clear()

        names = self._names()
        for index, group in enumerate(self.proposal):
            team = team_color(index)[0]
            for number in group:
                label = f"{names.get(number, f'#{number}')} ({team})"
                for combo in (
                    self.move_student_combo, self.swap_a_combo, self.swap_b_combo
                ):
                    combo.addItem(label, number)
            self.move_team_combo.addItem(f"Team {team}", index)

        for combo, value in zip(combos, chosen):
            if value is not None:
                position = combo.findData(value)
                if position >= 0:
                    combo.setCurrentIndex(position)
            combo.blockSignals(False)

    def move_selected(self):
        number = self.move_student_combo.currentData()
        target = self.move_team_combo.currentData()
        self._apply_edit(lambda groups: move_student(groups, number, target))

    def swap_selected(self):
        first = self.swap_a_combo.currentData()
        second = self.swap_b_combo.currentData()
        self._apply_edit(lambda groups: swap_students(groups, first, second))

    def _apply_edit(self, edit):
        if not self.proposal:
            return
        if self.confirmed:
            self._update_proposal_text(
                note="Estos grupos ya están confirmados. Para cambiarlos, "
                "crea o mezcla de nuevo."
            )
            return
        try:
            new_groups = edit(self.proposal)
        except ValueError as error:
            self._update_proposal_text(note=f"No se hizo el cambio: {error}")
            return
        if new_groups == self.proposal:
            self._update_proposal_text(note="Ese cambio no modifica nada.")
            return
        self.proposal = new_groups
        self._populate_move_controls()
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