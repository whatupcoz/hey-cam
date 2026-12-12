"""Ventana para planear los objetivos de cada clase de un grupo.

EXPLORATORIO. Ventana independiente (no toca el panel del profesor). Lee y
guarda en observations.db con ObservationStore; las reglas (maximo 3,
codigos cortos, sin repetir los codigos generales) son las de
core.observations. Solo para el docente: textos en espanol.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from core.course import TOTAL_LESSONS, clamp_lesson
from core.observations import (
    MAX_CODE_LENGTH,
    MAX_LABEL_LENGTH,
    MAX_OBJECTIVES,
    ObservationError,
)

COLORS = {"hint": "#8fa3b8", "error": "#e5606b", "ok": "#2ec4b6"}

STYLE = """
QDialog { background: #0f1b2d; }
QLabel { color: #e8eef5; }
QLineEdit, QSpinBox, QListWidget {
    background: #0b1524; color: #e8eef5;
    border: 1px solid #25405f; border-radius: 6px; padding: 6px;
}
QListWidget::item { padding: 4px; }
QListWidget::item:selected { background: #163a44; }
QPushButton {
    background: #172a42; color: #e8eef5;
    border: 1px solid #25405f; border-radius: 8px; padding: 8px 14px;
}
QPushButton#primary { background: #2ec4b6; color: #0f1b2d; border: none; font-weight: bold; }
"""


class ObjectivesDialog(QDialog):
    def __init__(self, notes_store, class_id, group_name, lesson, parent=None):
        super().__init__(parent)
        self._notes = notes_store
        self._class_id = class_id
        self.setWindowTitle(f"Objetivos por clase - {group_name}")
        # Cerrar esta ventana nunca debe cerrar la aplicacion
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        title = QLabel(f"Objetivos de {group_name}")
        font = QFont(title.font())
        font.setPointSize(font.pointSize() + 4)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        hint = QLabel(
            f"Hasta {MAX_OBJECTIVES} por clase. El c\u00f3digo es corto "
            "(PAST, BE) y aparece arriba en el celular."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {COLORS['hint']};")
        layout.addWidget(hint)

        top = QHBoxLayout()
        top.addWidget(QLabel("Clase:"))
        self.lesson_box = QSpinBox()
        self.lesson_box.setRange(1, TOTAL_LESSONS)
        self.lesson_box.setValue(clamp_lesson(lesson))
        self.lesson_box.valueChanged.connect(self._load)
        top.addWidget(self.lesson_box)
        top.addStretch()
        layout.addLayout(top)

        grid = QGridLayout()
        grid.addWidget(QLabel("C\u00f3digo"), 0, 0)
        grid.addWidget(QLabel("Descripci\u00f3n"), 0, 1)
        self.rows = []
        for i in range(MAX_OBJECTIVES):
            code = QLineEdit()
            code.setMaxLength(MAX_CODE_LENGTH)
            code.setFixedWidth(100)
            label = QLineEdit()
            label.setMaxLength(MAX_LABEL_LENGTH)
            if i == 0:
                code.setPlaceholderText("PAST")
                label.setPlaceholderText("Past verbs")
            grid.addWidget(code, i + 1, 0)
            grid.addWidget(label, i + 1, 1)
            self.rows.append((code, label))
        layout.addLayout(grid)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)

        buttons = QHBoxLayout()
        save = QPushButton("Guardar")
        save.setObjectName("primary")
        save.clicked.connect(self._save)
        clear = QPushButton("Vaciar campos")
        clear.clicked.connect(self._clear_fields)
        close = QPushButton("Cerrar")
        close.clicked.connect(self.accept)
        buttons.addWidget(save)
        buttons.addWidget(clear)
        buttons.addStretch()
        buttons.addWidget(close)
        layout.addLayout(buttons)

        layout.addWidget(QLabel("Clases planeadas"))
        self.planned = QListWidget()
        self.planned.itemClicked.connect(self._pick_planned)
        layout.addWidget(self.planned)

        self._load()
        self._refresh_planned()

    # ---------- cargar y guardar ----------

    def _load(self, *_):
        """Muestra los objetivos guardados de la clase elegida."""
        objectives = self._notes.objectives(self._class_id, self.lesson_box.value())
        for i, (code, label) in enumerate(self.rows):
            if i < len(objectives):
                objective = objectives[i]
                code.setText(objective.code)
                label.setText("" if objective.label == objective.code else objective.label)
            else:
                code.clear()
                label.clear()
        self._say("")

    def _clear_fields(self):
        for code, label in self.rows:
            code.clear()
            label.clear()
        self._say("Campos vac\u00edos: pulsa Guardar para dejar la clase sin objetivos.")

    def _save(self):
        lesson = self.lesson_box.value()
        items = [(code.text(), label.text()) for code, label in self.rows]
        try:
            saved = self._notes.set_objectives(self._class_id, lesson, items)
        except ObservationError as error:
            self._say(str(error), "error")
            return
        self._load()
        self._refresh_planned()
        if saved:
            self._say(f"Clase {lesson}: {len(saved)} objetivo(s) guardado(s).", "ok")
        else:
            self._say(f"Clase {lesson}: sin objetivos.", "ok")

    # ---------- lista de clases planeadas ----------

    def _refresh_planned(self):
        self.planned.clear()
        plan = self._notes.planned_lessons(self._class_id)
        if not plan:
            item = QListWidgetItem("Todav\u00eda no hay clases planeadas.")
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.planned.addItem(item)
            return
        for lesson in sorted(plan):
            parts = [
                o.code if o.label == o.code else f"{o.code} ({o.label})"
                for o in plan[lesson]
            ]
            item = QListWidgetItem(f"Clase {lesson}: " + ", ".join(parts))
            item.setData(Qt.ItemDataRole.UserRole, lesson)
            self.planned.addItem(item)

    def _pick_planned(self, item):
        lesson = item.data(Qt.ItemDataRole.UserRole)
        if lesson is not None:
            self.lesson_box.setValue(int(lesson))   # carga esa clase

    def _say(self, text, kind="hint"):
        self.message.setText(text)
        self.message.setStyleSheet(f"color: {COLORS[kind]};")