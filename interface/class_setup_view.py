"""Preparacion de clase, dentro de la pagina Class Flow del panel del profesor.

Dos pasos a la vista (solo una guia, se puede ir y venir): los datos de la
clase (numero de clase, asistencia) y las etapas con su tiempo. Los ausentes
no entran en los grupos de hoy: la asistencia se guarda al momento en el
mismo registro del dia que usa el panel de grupos. Los botones de abajo quedan
siempre a la vista.
La logica de edicion vive en core.plan_editor; aqui solo hay pantalla.
"""

from datetime import date

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.class_plan import (
    MAX_NAME_LENGTH,
    MAX_STAGE_MINUTES,
    TARGET_MINUTES,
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
)
from core.course import MAX_REWARD_EVERY, TOTAL_LESSONS, lesson_text
from core.group_cards import build_cards
from core.stage_icons import difference_text, stage_icon
from core.tracker_store import TrackerError
from interface import icons, theme
from interface.dark_widgets import CheckBox, Stepper
from interface.fit_label import FitLabel
from interface.group_tiles import GroupTiles
from interface.objectives_card import ObjectivesCard
from interface.leaderboard_page import LEADERBOARD_STYLE

STEP_DETAILS, STEP_OBJECTIVES, STEP_STAGES = 0, 1, 2
STEP_NAMES = {STEP_DETAILS: "Group", STEP_OBJECTIVES: "Objectives", STEP_STAGES: "Stages"}

STYLE = LEADERBOARD_STYLE + f"""
QWidget#classSetup {{ background: transparent; }}
QWidget#setupBody {{ background: transparent; }}
QFrame#setupCard {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 22px;
}}
QFrame#setupCard QLabel {{ background: transparent; }}
QLabel {{ color: {theme.CREAM}; font-size: 14px; }}
QLabel#title {{ font-size: 18px; font-weight: bold; }}
QLabel#section {{ font-size: 16px; font-weight: bold; }}
QLabel#header {{ font-weight: bold; }}
QLabel#hint {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#warn {{
    color: {theme.GOLD}; background-color: rgba(245, 184, 46, 28);
    border-radius: 10px; padding: 8px 12px;
}}
QLabel#stepNo {{
    color: {theme.MUTED}; background-color: {theme.PANEL_FIELD};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 16px;
    font-size: 14px; font-weight: bold;
}}
QLabel#stepNo[current="true"] {{
    color: {theme.NAVY}; background-color: {theme.TEAL_BRIGHT};
    border-color: {theme.TEAL_BRIGHT};
}}
QPushButton#stepText {{
    background: transparent; color: {theme.MUTED}; border: none;
    font-size: 15px; padding: 4px 6px;
}}
QPushButton#stepText[current="true"] {{ color: {theme.CREAM}; font-weight: bold; }}
QFrame#stepLine {{ background-color: {theme.PANEL_LINE}; max-height: 2px; min-height: 2px; border: none; }}
QFrame#infoPanel {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#infoPanel QLabel {{ background: transparent; }}
QFrame#stageRow {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 14px;
}}
QFrame#stageRow QLabel {{ background: transparent; }}
QLabel#stageBadge {{ background-color: {theme.TEAL}; border-radius: 10px; }}
QLineEdit#stageName {{
    background: transparent; border: none; color: {theme.CREAM};
    font-size: 16px; font-weight: bold; padding: 4px 2px;
}}
QLineEdit#stageName:!read-only {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 10px; padding: 4px 8px;
}}
QFrame#summaryBar {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 16px;
}}
QFrame#summaryBar QLabel {{ background: transparent; font-size: 16px; }}
QLabel#sumValue {{ color: {theme.GOLD}; font-weight: bold; }}
QLabel#diff {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#diff[warn="true"] {{ color: {theme.GOLD}; }}
QScrollArea {{ border: none; background: transparent; }}
"""


def _label(text, name=None, wrap=False):
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    if wrap:
        label.setWordWrap(True)
    return label


class _ClickLabel(QLabel):
    """Etiqueta que se puede pulsar (los numeros de los pasos)."""

    clicked = Signal()

    def __init__(self, text, name):
        super().__init__(text)
        self.setObjectName(name)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


def _icon_label(name, color, size):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


def _button(text, icon_name=None, object_name="lbSecondary"):
    button = QPushButton(text)
    button.setObjectName(object_name)
    button.setCursor(Qt.PointingHandCursor)
    if icon_name:
        button.setIcon(icons.icon(icon_name, theme.CREAM, 16))
    return button


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class ClassSetupView(QWidget):
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.class_id = None
        self.plan = default_plan()
        self.on_start = None   # funcion(plan) al pulsar "Start class"
        self.on_cancel = None  # funcion() al pulsar "Cancel"
        self.on_select_group = None  # funcion(id): se eligio otro grupo
        self.on_new_group = None     # funcion(): crear un grupo nuevo
        self.on_edit_group = None    # funcion(id): editar un grupo y sus estudiantes
        self.on_phone = None         # funcion(): abrir el QR de Phone Notes
        self.phone_status = None     # funcion() -> 'off' | 'waiting' | 'connected'
        self.objectives_for = None   # funcion(id, clase) -> [(codigo, descripcion)]
        self._present = {}     # numero -> casilla de presente
        self._rows = []        # una entrada por etapa, con sus controles
        self._attendance_open = False  # lista completa a la vista
        self._adjusting = False        # "Adjust plan" abierto
        self._step = STEP_DETAILS
        self._phone_timer = QTimer(self)   # el punto de estado de Phone Notes
        self._phone_timer.setInterval(1500)
        self._phone_timer.timeout.connect(self._refresh_phone)

        self.setObjectName("classSetup")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        card = QFrame()
        card.setObjectName("setupCard")
        card.setAttribute(Qt.WA_StyledBackground, True)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 14, 20, 14)
        card_layout.setSpacing(12)
        card_layout.addLayout(self._build_steps())
        self.details_view = self._build_details()
        self.objectives_view = self._build_objectives()
        self.stages_view = self._build_stages()
        card_layout.addWidget(self.details_view, 1)
        card_layout.addWidget(self.objectives_view, 1)
        card_layout.addWidget(self.stages_view, 1)
        outer.addWidget(card, 1)

        self.status_label = _label("", "hint", wrap=True)
        outer.addWidget(self.status_label)
        outer.addLayout(self._build_buttons())
        self._show_step(STEP_DETAILS)

    # ---------- construccion ----------

    def _build_steps(self):
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addStretch(1)
        self._step_numbers = []
        self._step_texts = []
        for index in (STEP_DETAILS, STEP_OBJECTIVES, STEP_STAGES):
            text = STEP_NAMES[index]
            if index != STEP_DETAILS:
                line = QFrame()
                line.setObjectName("stepLine")
                line.setFixedWidth(70)
                row.addWidget(line, 0, Qt.AlignVCenter)
            number = _ClickLabel(str(index + 1), "stepNo")
            number.setCursor(Qt.PointingHandCursor)
            number.clicked.connect(lambda i=index: self._show_step(i))
            number.setFixedSize(32, 32)
            number.setAlignment(Qt.AlignCenter)
            button = QPushButton(text)
            button.setObjectName("stepText")
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.clicked.connect(lambda checked=False, i=index: self._show_step(i))
            row.addWidget(number)
            row.addWidget(button)
            self._step_numbers.append(number)
            self._step_texts.append(button)
        row.addStretch(1)
        return row

    def _build_details(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("setupBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(12)

        # Los grupos que hay en Hey Cam: se elige con quien se va a dar la clase
        layout.addWidget(_label("Your groups", "section"))
        self.group_tiles = GroupTiles()
        self.group_tiles.chosen.connect(self._on_group_chosen)
        self.group_tiles.new_requested.connect(self._on_new_group)
        self.group_tiles.edit_requested.connect(self._on_edit_group)
        layout.addWidget(self.group_tiles)

        self.title_label = FitLabel("", 18, 13)
        self.title_label.setObjectName("title")
        layout.addWidget(self.title_label)

        # Numero de clase del curso: por defecto ya viene la que sigue
        lesson_row = QHBoxLayout()
        lesson_row.setSpacing(12)
        lesson_row.addWidget(_label("Course class", "header"))
        self.lesson_spin = Stepper(1, TOTAL_LESSONS, 1)
        self.lesson_spin.valueChanged.connect(self._on_lesson)
        lesson_row.addWidget(self.lesson_spin)
        self.lesson_label = _label("", "hint")
        lesson_row.addWidget(self.lesson_label)
        lesson_row.addStretch()
        layout.addLayout(lesson_row)

        layout.addWidget(_label("Today's attendance", "section"))
        # Una linea de resumen; la lista completa solo se ve con "Change"
        summary_row = QHBoxLayout()
        summary_row.setSpacing(12)
        self.attendance_summary = _label("", "header")
        summary_row.addWidget(self.attendance_summary)
        self.add_students_button = _button("Add students", "plus")
        self.add_students_button.clicked.connect(
            lambda checked=False: self._on_edit_group(self.class_id)
        )
        self.add_students_button.hide()
        self.attendance_toggle = _button("Change")
        self.attendance_toggle.clicked.connect(
            lambda checked=False: self._toggle_attendance()
        )
        summary_row.addWidget(self.attendance_toggle)
        summary_row.addWidget(self.add_students_button)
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
        self.attendance_grid.setVerticalSpacing(8)
        detail.addWidget(self.attendance_box)
        self.all_present_button = _button("All present")
        self.all_present_button.clicked.connect(
            lambda checked=False: self._mark_all_present()
        )
        detail.addWidget(self.all_present_button, 0, Qt.AlignLeft)
        self.attendance_detail.hide()
        layout.addWidget(self.attendance_detail)
        layout.addStretch(1)
        scroll.setWidget(body)
        return scroll

    def _build_objectives(self):
        """Paso 2: los objetivos de la clase del curso elegida en el paso 1."""
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("setupBody")
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 8, 0)
        layout.setSpacing(10)
        self.objectives_editor = ObjectivesCard(embedded=True)
        layout.addWidget(self.objectives_editor)
        layout.addWidget(
            _label("Optional. Pick any class from 1 to 18 to plan ahead. Phone "
                   "Notes uses the objectives of the class you teach.", "hint", wrap=True)
        )
        layout.addStretch(1)
        scroll.setWidget(body)
        return scroll

    def _build_stages(self):
        view = QWidget()
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        middle = QHBoxLayout()
        middle.setSpacing(14)

        # Panel informativo de la izquierda
        self.info_panel = QFrame()
        self.info_panel.setObjectName("infoPanel")
        self.info_panel.setAttribute(Qt.WA_StyledBackground, True)
        self.info_panel.setFixedWidth(190)
        info = QVBoxLayout(self.info_panel)
        info.setContentsMargins(14, 18, 14, 18)
        info.setSpacing(10)
        info.addStretch(1)
        info.addWidget(_icon_label("calendar-check", theme.TEAL_BRIGHT, 72), 0, Qt.AlignHCenter)
        title = _label("Class Stages", "section")
        title.setAlignment(Qt.AlignCenter)
        info.addWidget(title)
        text = _label(
            "Define the stages of your class and set the time for each one.",
            "hint", wrap=True,
        )
        text.setAlignment(Qt.AlignCenter)
        info.addWidget(text)
        info.addStretch(2)
        middle.addWidget(self.info_panel)

        # Las etapas, una fila cada una (con scroll si no caben)
        right = QVBoxLayout()
        right.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.rows_box = QWidget()
        self.rows_box.setObjectName("setupBody")
        box_layout = QVBoxLayout(self.rows_box)
        box_layout.setContentsMargins(0, 0, 6, 0)
        box_layout.setSpacing(10)
        self.rows_holder = QWidget()
        self.rows_holder.setObjectName("setupBody")
        self.rows_grid = QVBoxLayout(self.rows_holder)
        self.rows_grid.setContentsMargins(0, 0, 0, 0)
        self.rows_grid.setSpacing(8)
        box_layout.addWidget(self.rows_holder)
        scroll.setWidget(self.rows_box)
        right.addWidget(scroll, 1)

        self.problem_label = _label("", "warn", wrap=True)
        self.problem_label.hide()
        right.addWidget(self.problem_label)

        # Ajustes del plan (anadir, restaurar, cada cuantas clases): plegados
        self.adjust_extras = QWidget()
        extras = QVBoxLayout(self.adjust_extras)
        extras.setContentsMargins(0, 0, 0, 0)
        extras.setSpacing(8)
        extras.addWidget(_label(
            "Essential stages are never cut. Flexible ones can give up time, "
            "down to their minimum, if the class runs late.",
            "hint", wrap=True,
        ))
        plan_buttons = QHBoxLayout()
        plan_buttons.setSpacing(8)
        add_button = _button("Add stage", "plus")
        add_button.clicked.connect(lambda checked=False: self._add())
        plan_buttons.addWidget(add_button)
        restore_button = _button("Restore default plan", "rotate-ccw")
        restore_button.clicked.connect(lambda checked=False: self._restore())
        plan_buttons.addWidget(restore_button)
        plan_buttons.addStretch()
        extras.addLayout(plan_buttons)
        every_row = QHBoxLayout()
        every_row.setSpacing(10)
        every_row.addWidget(_label("Reward Time every"))
        self.every_spin = Stepper(1, MAX_REWARD_EVERY, 1)
        self.every_spin.valueChanged.connect(self._on_every)
        every_row.addWidget(self.every_spin)
        every_row.addWidget(_label("classes"))
        every_row.addStretch()
        extras.addLayout(every_row)
        self.adjust_extras.hide()
        box_layout.addWidget(self.adjust_extras)
        box_layout.addStretch(1)

        # Resumen del tiempo: siempre a la vista
        bar = QFrame()
        bar.setObjectName("summaryBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        summary = QHBoxLayout(bar)
        summary.setContentsMargins(18, 10, 18, 10)
        summary.setSpacing(10)
        summary.addStretch(1)
        summary.addWidget(_icon_label("timer", theme.CREAM, 22))
        summary.addWidget(_label("Total:"))
        self.total_value = _label("", "sumValue")
        summary.addWidget(self.total_value)
        summary.addSpacing(22)
        summary.addWidget(_icon_label("layers", theme.CREAM, 22))
        summary.addWidget(_label("Flexible time:"))
        self.slack_value = _label("", "sumValue")
        summary.addWidget(self.slack_value)
        summary.addStretch(1)
        right.addWidget(bar)
        self.difference_label = _label("", "diff")
        self.difference_label.setAlignment(Qt.AlignCenter)
        right.addWidget(self.difference_label)

        middle.addLayout(right, 1)
        layout.addLayout(middle, 1)
        return view

    def _build_buttons(self):
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.back_button = _button("Back", "arrow-left", "lbQuiet")
        self.back_button.clicked.connect(
            lambda checked=False: self._show_step(self._step - 1)
        )
        buttons.addWidget(self.back_button)
        self.adjust_button = _button("Adjust plan", "chevron-down")
        self.adjust_button.setLayoutDirection(Qt.RightToLeft)  # la flecha a la derecha
        self.adjust_button.clicked.connect(
            lambda checked=False: self._toggle_adjust()
        )
        buttons.addWidget(self.adjust_button)
        self.next_button = _button("Next", "arrow-right")
        self.next_button.setLayoutDirection(Qt.RightToLeft)
        self.next_button.clicked.connect(
            lambda checked=False: self._show_step(self._step + 1)
        )
        buttons.addWidget(self.next_button)
        buttons.addStretch()
        self.phone_button = _button("Phone Notes", "notebook-text")
        self.phone_button.clicked.connect(lambda checked=False: self._open_phone())
        buttons.addWidget(self.phone_button)
        self.start_button = _button("Start class", "play", "lbPrimary")
        self.start_button.setMinimumWidth(190)
        self.start_button.clicked.connect(lambda checked=False: self._start())
        buttons.addWidget(self.start_button)
        return buttons

    def _show_step(self, step):
        """Marca el paso a la vista. Es solo una guia: se puede ir y venir."""
        step = max(STEP_DETAILS, min(STEP_STAGES, step))
        self._step = step
        self.details_view.setVisible(step == STEP_DETAILS)
        self.objectives_view.setVisible(step == STEP_OBJECTIVES)
        self.stages_view.setVisible(step == STEP_STAGES)
        self.adjust_button.setVisible(step == STEP_STAGES)
        self.start_button.setVisible(step == STEP_STAGES)
        self.phone_button.setVisible(step == STEP_STAGES)
        if step == STEP_STAGES:
            self._refresh_phone()
            self._phone_timer.start()
        else:
            self._phone_timer.stop()
        self.back_button.setVisible(step != STEP_DETAILS)
        self.next_button.setVisible(step != STEP_STAGES)
        if step != STEP_STAGES:
            self.next_button.setText(f"Next: {STEP_NAMES[step + 1].lower()}")
        if step == STEP_OBJECTIVES:
            self._sync_objectives()
        for index in (STEP_DETAILS, STEP_OBJECTIVES, STEP_STAGES):
            current = index == step
            for widget in (self._step_numbers[index], self._step_texts[index]):
                widget.setProperty("current", current)
                _repolish(widget)

    def _open_phone(self):
        if self.on_phone is not None:
            self.on_phone()
        self._refresh_phone()

    def _refresh_phone(self):
        """El icono de Phone Notes cambia de color segun el estado: apagado
        (gris), esperando el celular (amarillo) o conectado (verde). Nunca
        bloquea nada: Start class siempre esta disponible."""
        try:
            state = self.phone_status() if self.phone_status is not None else "off"
        except Exception:
            state = "off"
        color = {"connected": theme.GREEN, "waiting": theme.GOLD}.get(state, theme.MUTED)
        text = {"connected": "Phone connected", "waiting": "Waiting for phone"}.get(
            state, "Phone Notes"
        )
        self.phone_button.setIcon(icons.icon("notebook-text", color, 16))
        self.phone_button.setText(text)
        self.phone_button.setToolTip(
            "Scan the QR code to take notes from your phone (optional)"
            if state != "connected" else "Your phone is connected"
        )

    def _sync_objectives(self):
        """Los objetivos son de la clase del curso que marca el paso 1."""
        # Salta a la clase de hoy solo si cambio el grupo o su clase; si el
        # docente estaba planeando otra clase, se queda en ella
        self.objectives_editor.refresh()

    # ---------- cargar ----------

    def load(self, keep_step=False):
        """Lee otra vez el grupo activo, la asistencia y el plan guardado.
        Con keep_step=True se queda en el paso que estaba a la vista (al
        cambiar de grupo no se salta de pantalla)."""
        self.class_id = self.store.active_class_id()
        self.plan = load_plan(self.store.load_class_plan())
        today = f"{date.today():%d/%m/%Y}"
        name = next(
            (c.name for c in self.store.classes() if c.id == self.class_id), ""
        )
        self.title_label.set_full_text(
            f"{name}  ·  today {today}" if name else f"Class setup  ·  today {today}"
        )
        self.status_label.setText("")
        self._load_course()
        self._attendance_open = False
        self._adjusting = False
        self._rebuild_groups()
        self._rebuild_attendance()
        if not keep_step:
            self._rebuild_rows()   # el plan no cambia al cambiar de grupo
        self._refresh_summary()
        if keep_step:
            self._show_step(self._step)
            return
        self._show_step(STEP_DETAILS)   # se empieza por elegir el grupo

    # ---------- grupos ----------

    def _rebuild_groups(self):
        cards = build_cards(
            self.store.classes(),
            student_count=lambda class_id: len(self.store.students(class_id)),
            lesson_of=self.store.lesson,
            objectives_of=self._objectives_of,
        )
        self.group_tiles.set_groups(cards, self.class_id)

    def _objectives_of(self, class_id, lesson):
        if self.objectives_for is None:
            return []
        return self.objectives_for(class_id, lesson)

    def _on_group_chosen(self, class_id):
        if class_id == self.class_id or self.on_select_group is None:
            return
        # Primero se ve el cambio (la tarjeta se marca), luego se pone al dia
        # el resto: asi el clic se siente inmediato
        self.group_tiles.mark_active(class_id)
        QTimer.singleShot(0, lambda: self.on_select_group(class_id))

    def _on_edit_group(self, class_id):
        if class_id is not None and self.on_edit_group is not None:
            self.on_edit_group(class_id)

    def _on_new_group(self):
        if self.on_new_group is not None:
            self.on_new_group()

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
                "No students in this group yet. You can add them now or start without them."
            )
            self.attendance_toggle.hide()
            self.attendance_detail.hide()
            self.add_students_button.setVisible(self.class_id is not None)
            return
        self.add_students_button.hide()
        self.attendance_toggle.show()
        self.attendance_hint.setText(
            "Uncheck anyone who is missing. Absent students are left out of today's groups."
        )
        absent = set(self.store.absent_numbers(self.class_id))
        for position, student in enumerate(students):
            box = CheckBox(f"{student.number}. {student.name}")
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
        self.attendance_summary.setText(f"{present} of {total} present")

    def _toggle_attendance(self):
        self._attendance_open = not self._attendance_open
        self._show_attendance()
        if self._attendance_open:
            # La lista queda a la vista sin que el docente tenga que bajar
            QTimer.singleShot(30, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        bar = self.details_view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _show_attendance(self):
        has_students = bool(self._present)
        self.attendance_detail.setVisible(self._attendance_open and has_students)
        self.attendance_toggle.setText("Done" if self._attendance_open else "Change")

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
        # Todos presentes: la lista ya no hace falta, se cierra y se vuelve arriba
        self._attendance_open = False
        self._show_attendance()
        QTimer.singleShot(30, self._scroll_to_top)

    def _scroll_to_top(self):
        self.details_view.verticalScrollBar().setValue(0)

    # ---------- etapas ----------

    def _rebuild_rows(self):
        self._clear_grid(self.rows_grid)
        self._rows = []
        for index, stage in enumerate(self.plan.stages):
            frame = QFrame()
            frame.setObjectName("stageRow")
            frame.setAttribute(Qt.WA_StyledBackground, True)
            outer = QVBoxLayout(frame)
            outer.setContentsMargins(10, 7, 12, 7)
            outer.setSpacing(6)
            line = QHBoxLayout()
            line.setSpacing(10)
            outer.addLayout(line)

            order = QWidget()
            order_layout = QHBoxLayout(order)
            order_layout.setContentsMargins(0, 0, 0, 0)
            order_layout.setSpacing(4)
            for icon_name, delta, tip in (
                ("chevron-up", -1, "Move up"), ("chevron-down", 1, "Move down"),
            ):
                button = QPushButton()
                button.setObjectName("lbIcon")
                button.setToolTip(tip)
                button.setCursor(Qt.PointingHandCursor)
                button.setIcon(icons.icon(icon_name, theme.CREAM, 14))
                button.setFixedSize(28, 28)
                button.clicked.connect(
                    lambda checked=False, i=index, d=delta: self._move(i, d)
                )
                order_layout.addWidget(button)
            line.addWidget(order)

            badge = QLabel()
            badge.setObjectName("stageBadge")
            badge.setFixedSize(36, 36)
            badge.setAlignment(Qt.AlignCenter)
            badge.setPixmap(
                icons.icon(stage_icon(stage.name), theme.CREAM, 20).pixmap(20, 20)
            )
            line.addWidget(badge)

            name = QLineEdit(stage.name)
            name.setObjectName("stageName")
            name.setMaxLength(MAX_NAME_LENGTH)
            name.setMinimumWidth(150)
            name.editingFinished.connect(
                lambda i=index, edit=name: self._on_name(i, edit)
            )
            line.addWidget(name, 1)

            minutes = Stepper(1, MAX_STAGE_MINUTES, stage.minutes)
            minutes.valueChanged.connect(
                lambda value, i=index: self._on_minutes(i, value)
            )
            line.addWidget(minutes)
            line.addWidget(_label("min", "hint"))

            remove = QPushButton()
            remove.setObjectName("lbIcon")
            remove.setToolTip("Remove stage")
            remove.setCursor(Qt.PointingHandCursor)
            remove.setIcon(icons.icon("x", theme.CREAM, 14))
            remove.setFixedSize(28, 28)
            remove.clicked.connect(
                lambda checked=False, i=index: self._remove(i)
            )
            line.addWidget(remove)

            # Segunda linea (solo con "Adjust plan"): esencial y minimo
            second = QWidget()
            second_layout = QHBoxLayout(second)
            second_layout.setContentsMargins(100, 0, 0, 0)
            second_layout.setSpacing(16)
            essential = CheckBox("Essential")
            essential.setChecked(stage.essential)
            essential.toggled.connect(
                lambda checked, i=index: self._on_essential(i, checked)
            )
            second_layout.addWidget(essential)
            second_layout.addWidget(_label("Minimum", "hint"))
            minimum = Stepper(1, stage.minutes, stage.minimum)
            minimum.valueChanged.connect(
                lambda value, i=index: self._on_minimum(i, value)
            )
            second_layout.addWidget(minimum)
            second_layout.addWidget(_label("min", "hint"))
            second_layout.addStretch(1)
            outer.addWidget(second)

            self.rows_grid.addWidget(frame)
            self._rows.append(
                {"name": name, "minutes": minutes, "essential": essential,
                 "minimum": minimum, "extras": (order, second, remove),
                 "badge": badge}
            )
        self._apply_mode()

    def _toggle_adjust(self):
        self._adjusting = not self._adjusting
        self._apply_mode()

    def _apply_mode(self):
        """Vista simple (nombre + minutos) o con todos los ajustes del plan."""
        adjusting = self._adjusting
        for row in self._rows:
            for widget in row["extras"]:
                widget.setVisible(adjusting)
            row["name"].setReadOnly(not adjusting)
        self.adjust_extras.setVisible(adjusting)
        self.info_panel.setVisible(not adjusting)
        self.adjust_button.setText("Close adjustments" if adjusting else "Adjust plan")
        self.adjust_button.setIcon(
            icons.icon("chevron-up" if adjusting else "chevron-down", theme.CREAM, 16)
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
        row["badge"].setPixmap(
            icons.icon(stage_icon(stage.name), theme.CREAM, 20).pixmap(20, 20)
        )
        essential = row["essential"]
        essential.blockSignals(True)
        essential.setChecked(stage.essential)
        essential.blockSignals(False)

    def _on_name(self, index, edit):
        self.plan = rename_stage(self.plan, index, edit.text())
        edit.setText(self.plan.stages[index].name)
        self._sync_row(index)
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
        difference = plan.difference()
        self.total_value.setText(f"{plan.total_minutes} min")
        self.slack_value.setText(f"{slack_minutes(plan)} min")
        self.difference_label.setText(difference_text(difference, TARGET_MINUTES))
        self.difference_label.setProperty("warn", difference != 0)
        self.difference_label.style().unpolish(self.difference_label)
        self.difference_label.style().polish(self.difference_label)
        problems = plan.problems()
        self.problem_label.setText("\n".join("⚠ " + p for p in problems))
        self.problem_label.setVisible(bool(problems))
        self.start_button.setEnabled(not problems)

    # ---------- botones finales ----------

    def _start(self):
        if self.plan.problems():
            self._say("⚠ Fix the plan warnings before starting.")
            return
        try:
            self.store.save_class_plan(self.plan.to_dict())
        except Exception as error:  # la clase no debe depender de guardar
            self._say(f"⚠ The plan could not be saved: {error}")
        if self.on_start is not None:
            self.on_start(self.plan)

    def _cancel(self):
        if self.on_cancel is not None:
            self.on_cancel()