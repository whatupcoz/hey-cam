"""Tarjeta "Class objectives" de la pagina Class Flow.

Siempre disponible (con o sin clase en marcha): el docente elige la clase
(1 a 18), escribe hasta MAX_OBJECTIVES objetivos (codigo corto y descripcion)
y los guarda cuando quiera. Phone Notes los lee de aqui. Solo presenta: los
datos van y vienen por las funciones que pone el AppController:

  on_groups()                    -> ([(id, nombre, clase de hoy)], id del grupo
                                    activo) o None si no hay grupos
  on_objectives(grupo, clase)    -> [(codigo, descripcion)]
  on_planned(grupo)              -> {clase: [(codigo, descripcion)]}
  on_save(grupo, clase, items)   -> los objetivos guardados; puede lanzar
                                    ObservationError / ObservationStoreError

La tarjeta sigue al grupo activo (se elige en las tarjetas "Your groups" de
Class Flow).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from core.course import TOTAL_LESSONS, clamp_lesson
from core.objectives_text import planned_items, summary_text
from core.observation_store import ObservationStoreError
from core.observations import (
    MAX_CODE_LENGTH,
    MAX_LABEL_LENGTH,
    MAX_OBJECTIVES,
    ObservationError,
)
from interface import icons, theme
from interface.dark_widgets import Stepper
from interface.leaderboard_page import LEADERBOARD_STYLE

STYLE = LEADERBOARD_STYLE + f"""
QFrame#objCard {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#objCard QLabel {{ background: transparent; }}
QFrame#objCard[embedded="true"] {{ background: transparent; border: none; }}
QLabel#objHeading {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QFrame#objHeader {{ background: transparent; border: none; }}
QLabel#objTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QLabel#objSummary {{ color: {theme.MUTED}; font-size: 13px; }}
QFrame#objBody {{ background: transparent; border: none; }}
QLabel#objColumn {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#objMessage {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#objMessage[kind="error"] {{ color: {theme.CORAL}; }}
QLabel#objMessage[kind="ok"] {{ color: {theme.GREEN}; }}
QLineEdit {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 12px; font-size: 15px;
}}
QLineEdit:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
"""


class _Header(QFrame):
    clicked = Signal()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ObjectivesCard(QFrame):
    expanded_changed = Signal(bool)

    def __init__(self, embedded=False):
        """embedded=True: sin encabezado ni selector de clase, siempre abierta
        (la usa la preparacion de la clase, que pone la clase con set_lesson)."""
        super().__init__()
        self._embedded = bool(embedded)
        self.on_groups = None
        self.on_objectives = None
        self.on_planned = None
        self.on_save = None
        self._seen = None        # (grupo activo, su clase de hoy) de la ultima vez
        self._class_id = None    # el grupo que se esta editando
        self._groups = {}        # id -> (nombre, clase de hoy)
        self._group = ""
        self._loading = False
        self._expanded = self._embedded
        self.setObjectName("objCard")
        self.setProperty("embedded", self._embedded)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 14, 20, 14)
        outer.setSpacing(10)

        # Encabezado: se pulsa para abrir o cerrar
        self.header = _Header()
        self.header.setObjectName("objHeader")
        self.header.setCursor(Qt.PointingHandCursor)
        self.header.clicked.connect(self.toggle)
        head = QHBoxLayout(self.header)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(icons.icon("target", theme.TEAL_BRIGHT, 28).pixmap(28, 28))
        icon.setFixedSize(28, 28)
        icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(icon, 0, Qt.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        title = QLabel("Class objectives")
        title.setObjectName("objTitle")
        self.summary = QLabel("")
        self.summary.setObjectName("objSummary")
        for label in (title, self.summary):
            label.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            texts.addWidget(label)
        head.addLayout(texts, 1)
        self.chevron = QLabel()
        self.chevron.setFixedSize(22, 22)
        self.chevron.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(self.chevron, 0, Qt.AlignVCenter)
        outer.addWidget(self.header)
        self.header.setVisible(not self._embedded)

        # Contenido (cerrado por defecto)
        self.body = QFrame()
        self.body.setObjectName("objBody")
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(10)

        self.heading = QLabel("")
        self.heading.setObjectName("objHeading")
        self.heading.setVisible(self._embedded)
        body.addWidget(self.heading)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.class_label = QLabel("Class")
        top.addWidget(self.class_label)
        self.lesson = Stepper(1, TOTAL_LESSONS, 1)
        self.lesson.valueChanged.connect(self._load)
        top.addWidget(self.lesson)
        if self._embedded:   # la clase la pone la preparacion
            self.class_label.setVisible(False)
            self.lesson.setVisible(False)
        top.addSpacing(10)
        self.planned = QComboBox()
        self.planned.setMinimumWidth(220)
        self.planned.activated.connect(self._jump)
        top.addWidget(self.planned)
        top.addStretch(1)
        body.addLayout(top)

        heads = QHBoxLayout()
        heads.setSpacing(10)
        code_head = QLabel("Code")
        code_head.setObjectName("objColumn")
        code_head.setFixedWidth(120)
        label_head = QLabel("Description")
        label_head.setObjectName("objColumn")
        heads.addWidget(code_head)
        heads.addWidget(label_head, 1)
        body.addLayout(heads)

        self.rows = []
        for i in range(MAX_OBJECTIVES):
            row = QHBoxLayout()
            row.setSpacing(10)
            code = QLineEdit()
            code.setMaxLength(MAX_CODE_LENGTH)
            code.setFixedWidth(120)
            label = QLineEdit()
            label.setMaxLength(MAX_LABEL_LENGTH)
            if i == 0:
                code.setPlaceholderText("PAST")
                label.setPlaceholderText("Past verbs")
            row.addWidget(code)
            row.addWidget(label, 1)
            body.addLayout(row)
            self.rows.append((code, label))

        self.message = QLabel("")
        self.message.setObjectName("objMessage")
        self.message.setWordWrap(True)
        body.addWidget(self.message)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.save_button = QPushButton("Save")
        self.save_button.setObjectName("lbPrimary")
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.clicked.connect(self._save)
        clear = QPushButton("Clear fields")
        clear.setObjectName("lbSecondary")
        clear.setCursor(Qt.PointingHandCursor)
        clear.clicked.connect(self._clear)
        buttons.addWidget(self.save_button)
        buttons.addWidget(clear)
        buttons.addStretch(1)
        body.addLayout(buttons)

        outer.addWidget(self.body)
        self._apply_expanded()

    # ---------- abrir y cerrar ----------

    @property
    def expanded(self):
        return self._expanded

    def toggle(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded):
        expanded = bool(expanded)
        if expanded == self._expanded:
            return
        self._expanded = expanded
        if expanded:
            self.refresh()
        self._apply_expanded()
        self.expanded_changed.emit(expanded)

    def set_lesson(self, lesson):
        """Pone la clase del curso que se esta editando (modo incrustado)."""
        self.lesson.setValue(clamp_lesson(lesson))   # carga esa clase

    def _apply_expanded(self):
        self.body.setVisible(self._expanded)
        name = "chevron-up" if self._expanded else "chevron-down"
        self.chevron.setPixmap(icons.icon(name, theme.MUTED, 22).pixmap(22, 22))

    # ---------- datos ----------

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        """Pone al dia la tarjeta (se llama al mostrarse la pagina). Si el
        grupo activo o su clase de hoy cambiaron, salta a ellos; si no, deja
        lo que el docente estaba escribiendo."""
        data = self.on_groups() if self.on_groups is not None else None
        groups, active = data if data else ([], None)
        self.body.setEnabled(bool(groups))
        if not groups:
            self._groups = {}
            self._class_id = None
            self._group = ""
            self._seen = None
            self.summary.setText("No active group")
            self.heading.setText("No active group")
            return
        self._groups = {gid: (name, lesson) for gid, name, lesson in groups}
        if active not in self._groups:
            active = groups[0][0]
        key = (active, self._groups[active][1])
        reset = self._seen != key or self._class_id not in self._groups
        self._seen = key
        if reset:
            self._class_id = active
        self._group = self._groups[self._class_id][0]
        self._refresh_planned()
        if reset:
            self._go_to_group_lesson()
        else:
            self._update_summary()

    def _go_to_group_lesson(self):
        """Salta a la clase de hoy del grupo que se esta editando."""
        self._loading = True
        self.lesson.setValue(clamp_lesson(self._groups[self._class_id][1]))
        self._loading = False
        self._load()

    def _objectives(self, lesson):
        if self.on_objectives is None or self._class_id is None:
            return []
        try:
            return list(self.on_objectives(self._class_id, lesson))
        except (ObservationError, ObservationStoreError):
            return []

    def _load(self, *_):
        """Muestra los objetivos guardados de la clase elegida."""
        if self._loading:
            return
        saved = self._objectives(self.lesson.value())
        for i, (code, label) in enumerate(self.rows):
            if i < len(saved):
                code.setText(saved[i][0])
                text = saved[i][1]
                label.setText("" if text == saved[i][0] else text)
            else:
                code.clear()
                label.clear()
        self._say("")
        self._update_summary()

    def _update_summary(self):
        lesson = self.lesson.value()
        self.summary.setText(
            summary_text(self._group, lesson, self._objectives(lesson))
        )
        name = self._group or "No active group"
        self.heading.setText(f"{name}  \u00b7  Class {lesson} objectives")

    def _refresh_planned(self):
        plan = {}
        if self.on_planned is not None and self._class_id is not None:
            try:
                plan = self.on_planned(self._class_id)
            except (ObservationError, ObservationStoreError):
                plan = {}
        self.planned.blockSignals(True)
        self.planned.clear()
        items = planned_items(plan)
        self.planned.addItem(
            "Planned classes..." if items else "No planned classes yet", None
        )
        for lesson, text in items:
            self.planned.addItem(text, lesson)
        self.planned.setEnabled(bool(items))
        self.planned.blockSignals(False)

    def _jump(self, index):
        lesson = self.planned.itemData(index)
        if lesson is not None:
            self.lesson.setValue(int(lesson))   # carga esa clase
        self.planned.setCurrentIndex(0)

    def _clear(self):
        for code, label in self.rows:
            code.clear()
            label.clear()
        self._say("Fields cleared. Press Save to leave this class without objectives.")

    def _save(self):
        if self.on_save is None or self._class_id is None:
            return
        lesson = self.lesson.value()
        items = [(code.text(), label.text()) for code, label in self.rows]
        try:
            saved = self.on_save(self._class_id, lesson, items)
        except (ObservationError, ObservationStoreError) as error:
            self._say(f"Not saved: {error}", "error")
            return
        self._load()
        self._refresh_planned()
        if saved:
            self._say(f"Class {lesson}: {len(saved)} objective(s) saved.", "ok")
        else:
            self._say(f"Class {lesson}: no objectives.", "ok")

    def _say(self, text, kind=""):
        self.message.setText(text)
        self.message.setProperty("kind", kind)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
