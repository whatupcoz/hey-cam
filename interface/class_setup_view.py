"""Preparacion de clase, dentro de la pagina Class Flow del panel del profesor.

Antes de empezar: pasar lista, revisar el plan de etapas y pulsar "Empezar
clase". Todo el texto es para el docente (espanol). La asistencia se guarda al
momento en el mismo registro del dia que usa el panel de grupos, asi que los
ausentes ya no entran en los grupos de hoy. El contenido se desplaza con
scroll y los botones de abajo quedan siempre a la vista.
La logica de edicion vive en core.plan_editor; aqui solo hay pantalla.
"""

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.class_plan import (
    MAX_NAME_LENGTH,
    MAX_STAGE_MINUTES,
    PlanError,
    default_plan,
    load_plan,
)
from core.plan_editor import (
    add_stage,
    move_stage,
    remove_stage,
    rename_stage,
    set_essential,
    set_minimum,
    set_minutes,
    slack_minutes,
    total_text,
)
from core.course import MAX_REWARD_EVERY, TOTAL_LESSONS, lesson_text
from core.tracker_store import TrackerError
from interface import theme

STYLE = f"""
QWidget#classSetup {{ background-color: {theme.CREAM}; border-radius: 18px; }}
QWidget#setupBody {{ background: transparent; }}
QLabel {{ color: {theme.NAVY}; font-size: 13px; }}
QLabel#title {{ font-size: 18px; font-weight: bold; }}
QLabel#section {{ font-size: 14px; font-weight: bold; }}
QLabel#header {{ font-weight: bold; }}
QLabel#hint {{ color: {theme.NAVY_HOVER}; }}
QLabel#warn {{
    color: {theme.WARNING_TEXT}; background-color: {theme.WARNING_BG};
    border-radius: 6px; padding: 8px;
}}
QCheckBox {{ color: {theme.NAVY}; }}
QLineEdit, QSpinBox {{
    background-color: #FFFFFF;
    color: {theme.NAVY};
    border: 1px solid {theme.NAVY};
    border-radius: 4px;
    padding: 3px;
}}
QLineEdit:read-only {{
    background-color: transparent; border: none; font-weight: bold;
}}
QPushButton {{
    background-color: {theme.BEIGE};
    color: {theme.NAVY};
    border: none;
    border-radius: 6px;
    padding: 7px 12px;
}}
QPushButton:hover {{ background-color: {theme.BEIGE_HOVER}; }}
QPushButton#primary {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; font-weight: bold;
}}
QPushButton#primary:hover {{ background-color: {theme.TEAL_HOVER}; }}
QPushButton#primary:disabled {{ background-color: {theme.TEAL_DISABLED}; }}
QPushButton#primary {{ padding: 11px 28px; font-size: 15px; }}
QPushButton#tiny {{ padding: 4px 0px; min-width: 26px; max-width: 26px; }}
QScrollArea {{ border: none; background: transparent; }}
"""

ROW_HEADERS = ("", "Etapa", "Min", "Esencial", "Mínimo", "")


def _label(text, name=None, wrap=False):
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    if wrap:
        label.setWordWrap(True)
    return label


class ClassSetupView(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.class_id = None
        self.plan = default_plan()
        self.on_start = None   # funcion(plan) al pulsar "Empezar clase"
        self.on_cancel = None  # funcion() al pulsar "Cancelar"
        self._present = {}     # numero -> casilla de presente
        self._rows = []        # una entrada por etapa, con sus controles
        self._attendance_open = False  # lista completa a la vista
        self._adjusting = False        # "Ajustar plan" abierto

        self.setObjectName("classSetup")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("setupBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(10)

        self.title_label = _label("", "title")
        layout.addWidget(self.title_label)

        # Numero de clase del curso: por defecto ya viene la que sigue
        lesson_row = QHBoxLayout()
        lesson_row.addWidget(_label("Clase del curso", "header"))
        self.lesson_spin = QSpinBox()
        self.lesson_spin.setRange(1, TOTAL_LESSONS)
        self.lesson_spin.valueChanged.connect(self._on_lesson)
        lesson_row.addWidget(self.lesson_spin)
        self.lesson_label = _label("", "hint")
        lesson_row.addWidget(self.lesson_label)
        lesson_row.addStretch()
        layout.addLayout(lesson_row)

        layout.addWidget(_label("1. Asistencia de hoy", "section"))
        # Una linea de resumen; la lista completa solo se ve con "Cambiar"
        summary_row = QHBoxLayout()
        self.attendance_summary = _label("", "header")
        summary_row.addWidget(self.attendance_summary)
        self.attendance_toggle = QPushButton("Cambiar")
        self.attendance_toggle.clicked.connect(
            lambda checked=False: self._toggle_attendance()
        )
        summary_row.addWidget(self.attendance_toggle)
        summary_row.addStretch()
        layout.addLayout(summary_row)

        self.attendance_detail = QWidget()
        detail = QVBoxLayout(self.attendance_detail)
        detail.setContentsMargins(0, 0, 0, 0)
        detail.setSpacing(8)
        self.attendance_hint = _label("", "hint", wrap=True)
        detail.addWidget(self.attendance_hint)
        self.attendance_box = QWidget()
        self.attendance_grid = QGridLayout(self.attendance_box)
        self.attendance_grid.setContentsMargins(0, 0, 0, 0)
        detail.addWidget(self.attendance_box)
        self.all_present_button = QPushButton("Todos presentes")
        self.all_present_button.clicked.connect(
            lambda checked=False: self._mark_all_present()
        )
        detail.addWidget(self.all_present_button, 0, Qt.AlignLeft)
        self.attendance_detail.hide()
        layout.addWidget(self.attendance_detail)

        layout.addWidget(_label("2. Etapas de la clase", "section"))
        self.rows_box = QWidget()
        self.rows_grid = QGridLayout(self.rows_box)
        self.rows_grid.setContentsMargins(0, 0, 0, 0)
        self.rows_grid.setHorizontalSpacing(8)
        self.rows_grid.setVerticalSpacing(6)
        layout.addWidget(self.rows_box)

        self.total_label = _label("")
        layout.addWidget(self.total_label)
        self.problem_label = _label("", "warn", wrap=True)
        self.problem_label.hide()
        layout.addWidget(self.problem_label)

        # Ajustes del plan (esencial, minimo, orden, quitar, anadir): plegados
        adjust_row = QHBoxLayout()
        self.adjust_button = QPushButton("Ajustar plan ▾")
        self.adjust_button.clicked.connect(
            lambda checked=False: self._toggle_adjust()
        )
        adjust_row.addWidget(self.adjust_button)
        adjust_row.addStretch()
        layout.addLayout(adjust_row)

        self.adjust_extras = QWidget()
        extras = QVBoxLayout(self.adjust_extras)
        extras.setContentsMargins(0, 0, 0, 0)
        extras.setSpacing(8)
        extras.addWidget(_label(
            "Las etapas esenciales no se recortan nunca. Las flexibles "
            "pueden ceder tiempo, hasta su mínimo, si la clase se atrasa.",
            "hint", wrap=True,
        ))
        plan_buttons = QHBoxLayout()
        add_button = QPushButton("+ Añadir etapa")
        add_button.clicked.connect(lambda checked=False: self._add())
        plan_buttons.addWidget(add_button)
        restore_button = QPushButton("Restaurar plan por defecto")
        restore_button.clicked.connect(lambda checked=False: self._restore())
        plan_buttons.addWidget(restore_button)
        plan_buttons.addStretch()
        extras.addLayout(plan_buttons)
        every_row = QHBoxLayout()
        every_row.addWidget(_label("Reward time cada"))
        self.every_spin = QSpinBox()
        self.every_spin.setRange(1, MAX_REWARD_EVERY)
        self.every_spin.valueChanged.connect(self._on_every)
        every_row.addWidget(self.every_spin)
        every_row.addWidget(_label("clases"))
        every_row.addStretch()
        extras.addLayout(every_row)
        self.adjust_extras.hide()
        layout.addWidget(self.adjust_extras)
        layout.addStretch(1)

        scroll.setWidget(body)
        outer.addWidget(scroll, 1)

        self.status_label = _label("", "hint", wrap=True)
        outer.addWidget(self.status_label)

        buttons = QHBoxLayout()
        cancel_button = QPushButton("Cancelar")
        cancel_button.clicked.connect(lambda checked=False: self._cancel())
        buttons.addWidget(cancel_button)
        buttons.addStretch()
        self.start_button = QPushButton("Empezar clase")
        self.start_button.setObjectName("primary")
        self.start_button.clicked.connect(lambda checked=False: self._start())
        buttons.addWidget(self.start_button)
        outer.addLayout(buttons)

    # ---------- cargar ----------

    def load(self):
        """Lee otra vez el grupo activo, la asistencia y el plan guardado."""
        self.class_id = self.store.active_class_id()
        self.plan = load_plan(self.store.load_class_plan())
        today = f"{date.today():%d/%m/%Y}"
        name = next(
            (c.name for c in self.store.classes() if c.id == self.class_id), ""
        )
        self.title_label.setText(
            f"{name}  ·  hoy {today}" if name else f"Preparar la clase  ·  hoy {today}"
        )
        self.status_label.setText("")
        self._load_course()
        self._attendance_open = False
        self._adjusting = False
        self._rebuild_attendance()
        self._rebuild_rows()
        self._refresh_summary()

    # ---------- numero de clase del curso ----------

    def _load_course(self):
        """Pone el numero de clase y el 'cada cuantas' que hay guardados."""
        lesson, every = 1, self.every_spin.value()
        try:
            if self.class_id is not None:
                lesson = self.store.lesson(self.class_id)
            every = self.store.reward_every()
        except TrackerError as error:
            self._say(f"⚠ {error}")
        for spin, value in ((self.lesson_spin, lesson), (self.every_spin, every)):
            spin.blockSignals(True)   # cargar no es cambiar: no se vuelve a guardar
            spin.setValue(value)
            spin.blockSignals(False)
        self._update_lesson_label()

    def _update_lesson_label(self):
        self.lesson_label.setText(
            lesson_text(self.lesson_spin.value(), self.every_spin.value())
        )

    def _on_lesson(self, value):
        try:
            if self.class_id is not None:
                self.store.set_lesson(self.class_id, value)
        except TrackerError as error:
            self._say(f"⚠ {error}")
        self._update_lesson_label()

    def _on_every(self, value):
        try:
            self.store.set_reward_every(value)
        except TrackerError as error:
            self._say(f"⚠ {error}")
        self._update_lesson_label()

    def _clear_grid(self, grid):
        while grid.count():
            item = grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

    def _say(self, text):
        self.status_label.setText(text)

    # ---------- asistencia ----------

    def _rebuild_attendance(self):
        self._clear_grid(self.attendance_grid)
        self._present = {}
        students = []
        if self.class_id is not None:
            students = self.store.students(self.class_id)
        if not students:
            self.attendance_summary.setText(
                "Sin estudiantes en el grupo activo: puedes empezar sin pasar lista."
            )
            self.attendance_toggle.hide()
            self.attendance_detail.hide()
            return
        self.attendance_toggle.show()
        self.attendance_hint.setText(
            "Desmarca a quien falte. Los ausentes no entran en los grupos de hoy."
        )
        absent = set(self.store.absent_numbers(self.class_id))
        for position, student in enumerate(students):
            text = f"{student.number}. {student.name}".replace("&", "&&")
            box = QCheckBox(text)
            box.setChecked(student.number not in absent)
            box.toggled.connect(
                lambda checked, number=student.number: self._on_present(number, checked)
            )
            self.attendance_grid.addWidget(box, position // 2, position % 2)
            self._present[student.number] = box
        self._update_attendance_summary()
        self._show_attendance()

    def _update_attendance_summary(self):
        total = len(self._present)
        present = sum(1 for box in self._present.values() if box.isChecked())
        self.attendance_summary.setText(f"{present} de {total} presentes")

    def _toggle_attendance(self):
        self._attendance_open = not self._attendance_open
        self._show_attendance()

    def _show_attendance(self):
        has_students = bool(self._present)
        self.attendance_detail.setVisible(self._attendance_open and has_students)
        self.attendance_toggle.setText("Listo" if self._attendance_open else "Cambiar")

    def _on_present(self, number, checked):
        absent = [n for n, box in self._present.items() if not box.isChecked()]
        try:
            self.store.set_absent(self.class_id, absent)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._update_attendance_summary()

    def _mark_all_present(self):
        if self.class_id is None:
            return
        try:
            self.store.set_absent(self.class_id, [])
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._rebuild_attendance()

    # ---------- etapas ----------

    def _rebuild_rows(self):
        self._clear_grid(self.rows_grid)
        self._rows = []
        for column, text in enumerate(ROW_HEADERS):
            self.rows_grid.addWidget(_label(text, "header"), 0, column)

        for index, stage in enumerate(self.plan.stages):
            row = index + 1

            order = QWidget()
            order_layout = QHBoxLayout(order)
            order_layout.setContentsMargins(0, 0, 0, 0)
            order_layout.setSpacing(2)
            up = QPushButton("↑")
            up.setObjectName("tiny")
            up.clicked.connect(
                lambda checked=False, i=index: self._move(i, -1)
            )
            down = QPushButton("↓")
            down.setObjectName("tiny")
            down.clicked.connect(
                lambda checked=False, i=index: self._move(i, 1)
            )
            order_layout.addWidget(up)
            order_layout.addWidget(down)
            self.rows_grid.addWidget(order, row, 0)

            name = QLineEdit(stage.name)
            name.setMaxLength(MAX_NAME_LENGTH)
            name.editingFinished.connect(
                lambda i=index, edit=name: self._on_name(i, edit)
            )
            self.rows_grid.addWidget(name, row, 1)

            minutes = QSpinBox()
            minutes.setRange(1, MAX_STAGE_MINUTES)
            minutes.setValue(stage.minutes)
            minutes.valueChanged.connect(
                lambda value, i=index: self._on_minutes(i, value)
            )
            self.rows_grid.addWidget(minutes, row, 2)

            essential = QCheckBox()
            essential.setChecked(stage.essential)
            essential.toggled.connect(
                lambda checked, i=index: self._on_essential(i, checked)
            )
            self.rows_grid.addWidget(essential, row, 3, alignment=Qt.AlignCenter)

            minimum = QSpinBox()
            minimum.setRange(1, stage.minutes)
            minimum.setValue(stage.minimum)
            minimum.valueChanged.connect(
                lambda value, i=index: self._on_minimum(i, value)
            )
            self.rows_grid.addWidget(minimum, row, 4)

            remove = QPushButton("✕")
            remove.setObjectName("tiny")
            remove.clicked.connect(
                lambda checked=False, i=index: self._remove(i)
            )
            self.rows_grid.addWidget(remove, row, 5)

            self._rows.append(
                {"name": name, "minutes": minutes,
                 "essential": essential, "minimum": minimum}
            )
        self.rows_grid.setColumnStretch(1, 1)
        self._apply_mode()

    def _toggle_adjust(self):
        self._adjusting = not self._adjusting
        self._apply_mode()

    def _apply_mode(self):
        """Vista simple (nombre + minutos) o con todos los ajustes del plan."""
        adjusting = self._adjusting
        for r in range(self.rows_grid.rowCount()):
            for c in (0, 3, 4, 5):  # orden, esencial, minimo, quitar
                item = self.rows_grid.itemAtPosition(r, c)
                if item is not None and item.widget() is not None:
                    item.widget().setVisible(adjusting)
        for row in self._rows:
            row["name"].setReadOnly(not adjusting)
        self.adjust_extras.setVisible(adjusting)
        self.adjust_button.setText(
            "Cerrar ajustes ▴" if adjusting else "Ajustar plan ▾"
        )

    def _sync_row(self, index):
        """Pone al dia el minimo y la casilla de una fila sin recrearla."""
        stage = self.plan.stages[index]
        row = self._rows[index]
        minimum = row["minimum"]
        minimum.blockSignals(True)
        minimum.setRange(1, stage.minutes)
        minimum.setValue(stage.minimum)
        minimum.blockSignals(False)
        essential = row["essential"]
        essential.blockSignals(True)
        essential.setChecked(stage.essential)
        essential.blockSignals(False)

    def _on_name(self, index, edit):
        self.plan = rename_stage(self.plan, index, edit.text())
        edit.setText(self.plan.stages[index].name)
        self._refresh_summary()

    def _on_minutes(self, index, value):
        self.plan = set_minutes(self.plan, index, value)
        self._sync_row(index)
        self._refresh_summary()

    def _on_essential(self, index, checked):
        self.plan = set_essential(self.plan, index, checked)
        self._sync_row(index)
        self._refresh_summary()

    def _on_minimum(self, index, value):
        self.plan = set_minimum(self.plan, index, value)
        self._refresh_summary()

    def _move(self, index, delta):
        self.plan = move_stage(self.plan, index, delta)
        self._rebuild_rows()
        self._refresh_summary()

    def _remove(self, index):
        try:
            self.plan = remove_stage(self.plan, index)
        except PlanError as error:
            self._say(f"⚠ {error}")
            return
        self._say("")
        self._rebuild_rows()
        self._refresh_summary()

    def _add(self):
        try:
            self.plan = add_stage(self.plan)
        except PlanError as error:
            self._say(f"⚠ {error}")
            return
        self._say("")
        self._rebuild_rows()
        self._refresh_summary()

    def _restore(self):
        self.plan = default_plan()
        self._say("Plan por defecto restaurado. No se guarda hasta que inicies la clase.")
        self._rebuild_rows()
        self._refresh_summary()

    def _refresh_summary(self):
        plan = self.plan
        self.total_label.setText(
            f"{total_text(plan)}  ·  tiempo recortable en etapas flexibles: "
            f"{slack_minutes(plan)} min"
        )
        if plan.difference() != 0:
            self.total_label.setStyleSheet(
                f"color: {theme.WARNING_TEXT}; font-weight: bold;"
            )
        else:
            self.total_label.setStyleSheet("font-weight: bold;")
        problems = plan.problems()
        self.problem_label.setText("\n".join("⚠ " + p for p in problems))
        self.problem_label.setVisible(bool(problems))
        self.start_button.setEnabled(not problems)

    # ---------- botones finales ----------

    def _start(self):
        if self.plan.problems():
            self._say("⚠ Corrige los avisos del plan antes de empezar.")
            return
        try:
            self.store.save_class_plan(self.plan.to_dict())
        except Exception as error:  # la clase no debe depender de guardar
            self._say(f"⚠ No se pudo guardar el plan: {error}")
        if self.on_start is not None:
            self.on_start(self.plan)

    def _cancel(self):
        if self.on_cancel is not None:
            self.on_cancel()