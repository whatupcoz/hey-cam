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
    QVBoxLayout,
    QWidget,
)

from core.grouping import HIGH, LOW, MEDIUM, NONE
from core.tracker_store import TrackerError
from interface.screens import has_private_screen, private_screen

LEVEL_NAMES = [
    (NONE, "Sin clasificar"),
    (HIGH, "Alto"),
    (MEDIUM, "Medio"),
    (LOW, "Bajo"),
]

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
QLabel#summary { font-weight: bold; }
QLabel#header { font-weight: bold; }
QCheckBox { color: #12263A; }
QComboBox {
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
QScrollArea { border: none; background: transparent; }
"""


class GroupsPanel(QWidget):
    """Panel privado del profesor: quién está presente hoy y el nivel de cada
    estudiante. Se abre en la pantalla que no es la del aula."""

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.class_id = None
        self._loading = False
        self._rows = {}  # número -> (casilla de presente, selector de nivel)
        self._placed = False

        self.setObjectName("groupsPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Grupos (privado)")
        self.setStyleSheet(STYLE)
        self.resize(480, 600)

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
        all_present = QPushButton("Todos presentes")
        all_present.clicked.connect(lambda checked=False: self.mark_all_present())
        buttons.addWidget(all_present)
        buttons.addStretch()
        close_button = QPushButton("Cerrar")
        close_button.clicked.connect(lambda checked=False: self.close())
        buttons.addWidget(close_button)
        layout.addLayout(buttons)

    # ---------- mostrar ----------

    def show_panel(self):
        self.refresh()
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

    def refresh(self):
        self._loading = True
        self._clear_grid()
        self._rows = {}
        self.class_id = self.store.active_class_id()

        if has_private_screen():
            self.privacy_label.setObjectName("privacyOk")
            self.privacy_label.setText(
                "🔒 Esta ventana muestra niveles. Está en tu pantalla, no en la del "
                "aula, y los niveles no aparecen en lo que ven los estudiantes."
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
                    "seguimiento (botón 🎟)."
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

    # ---------- cambios ----------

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