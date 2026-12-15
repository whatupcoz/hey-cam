"""Tarjeta de la pagina "Hands Up" del panel del profesor.

Sirve para llevar la cola a mano (y es lo que hay mientras no exista la
camara): tocar un estudiante lo pone en la cola, la lista de abajo muestra el
orden con un boton para quitar a cada uno, y "Next student" atiende al
primero. La logica vive en HandsUpController; esta tarjeta solo avisa con
on_add(numero), on_remove(numero), on_next(), on_clear() y on_full(bool).

Usa los mismos nombres de estilo que las tarjetas de Settings (setCard,
setRow, setText, lbPrimary, lbSecondary).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interface import icons, theme
from interface.dark_widgets import Switch
from interface.fit_label import FitLabel

STUDENT_COLUMNS = 3


def _clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
        elif item.layout() is not None:
            _clear(item.layout())


class HandsUpCard(QFrame):
    def __init__(self):
        super().__init__()
        self.on_add = None      # funcion(numero)
        self.on_remove = None   # funcion(numero)
        self.on_next = None     # funcion()
        self.on_clear = None    # funcion()
        self.on_full = None     # funcion(bool): lista completa en la pantalla del aula
        self.on_camera = None   # funcion(bool): encender o apagar la camara
        self.on_camera_index = None   # funcion(int): que camara usar
        self.setObjectName("setCard")
        self.setAttribute(Qt.WA_StyledBackground, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(12)

        self.group_label = QLabel("")
        self.group_label.setObjectName("setRowTitle")
        self.group_label.setTextFormat(Qt.PlainText)
        layout.addWidget(self.group_label)

        hint = QLabel(
            "Tap a student to add them when they raise a hand. The classroom "
            "screen shows who is next. Say “next student” to attend the first "
            "one, or “clear hands up” to start over."
        )
        hint.setObjectName("setText")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        # Estudiantes del grupo
        self.students = QGridLayout()
        self.students.setSpacing(8)
        layout.addLayout(self.students)
        self.empty_students = QLabel("This group has no students yet.")
        self.empty_students.setObjectName("setText")
        layout.addWidget(self.empty_students)

        # La cola
        title = QLabel("Queue")
        title.setObjectName("setRowTitle")
        layout.addWidget(title)
        self.queue_box = QVBoxLayout()
        self.queue_box.setSpacing(6)
        layout.addLayout(self.queue_box)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        self.next_button = QPushButton("Next student")
        self.next_button.setObjectName("lbPrimary")
        self.next_button.setCursor(Qt.PointingHandCursor)
        self.next_button.clicked.connect(lambda: self.on_next and self.on_next())
        buttons.addWidget(self.next_button)
        self.clear_button = QPushButton("Clear queue")
        self.clear_button.setObjectName("lbSecondary")
        self.clear_button.setCursor(Qt.PointingHandCursor)
        self.clear_button.clicked.connect(lambda: self.on_clear and self.on_clear())
        buttons.addWidget(self.clear_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        # Camara y pantalla: ajustes que no se tocan en plena clase (plegable)
        self.more_button = QPushButton()
        self.more_button.setObjectName("lbSecondary")
        self.more_button.setCursor(Qt.PointingHandCursor)
        self.more_button.clicked.connect(self._toggle_more)
        layout.addWidget(self.more_button)
        self.more = QWidget()
        more_box = QVBoxLayout(self.more)
        more_box.setContentsMargins(0, 0, 0, 0)
        more_box.setSpacing(12)
        layout.addWidget(self.more)
        self._more_open = False

        # Camara: las tarjetas levantadas entran solas a la cola
        cam = QFrame()
        cam.setObjectName("setRow")
        cam.setAttribute(Qt.WA_StyledBackground, True)
        cam_box = QVBoxLayout(cam)
        cam_box.setContentsMargins(14, 8, 16, 10)
        cam_box.setSpacing(6)
        cam_top = QHBoxLayout()
        cam_top.setSpacing(14)
        cam_name = QLabel("Camera: raised cards join the queue")
        cam_name.setObjectName("setRowTitle")
        cam_top.addWidget(cam_name, 1)
        self.camera_choice = QComboBox()
        for index in range(4):
            self.camera_choice.addItem(f"Camera {index}", index)
        self.camera_choice.activated.connect(self._camera_chosen)
        cam_top.addWidget(self.camera_choice)
        self.camera_switch = Switch()
        self.camera_switch.setFixedWidth(120)
        self.camera_switch.setText("Off")
        self.camera_switch.toggled.connect(self._camera_toggled)
        cam_top.addWidget(self.camera_switch)
        cam_box.addLayout(cam_top)
        self.camera_note = QLabel(
            "Off by default. While it is on, students see a small “Camera on” "
            "notice. Nothing is saved or sent."
        )
        self.camera_note.setObjectName("setText")
        self.camera_note.setWordWrap(True)
        cam_box.addWidget(self.camera_note)
        more_box.addWidget(cam)

        # Lista completa en la pantalla del aula
        row = QFrame()
        row.setObjectName("setRow")
        row.setAttribute(Qt.WA_StyledBackground, True)
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(14, 8, 16, 8)
        row_layout.setSpacing(14)
        name = QLabel("Full list on the classroom screen")
        name.setObjectName("setRowTitle")
        row_layout.addWidget(name, 1)
        self.switch = Switch()
        self.switch.setFixedWidth(120)
        self.switch.setText("Off")
        self.switch.toggled.connect(self._full_toggled)
        row_layout.addWidget(self.switch)
        more_box.addWidget(row)

        self._show_more(False)
        self.set_queue([])

    # ---------- avisos hacia afuera ----------

    def _toggle_more(self):
        self._show_more(not self._more_open)

    def _show_more(self, show):
        self._more_open = bool(show)
        self.more.setVisible(self._more_open)
        self._update_more_title()

    def _update_more_title(self):
        on = self.camera_switch.isChecked()
        name = "chevron-down" if self._more_open else "chevron-right"
        self.more_button.setIcon(icons.icon(name, theme.CREAM, 16))
        self.more_button.setText(
            "  Camera & display" + ("   \u25cf Camera on" if on else "")
        )
        self.more_button.setStyleSheet("text-align: left;")

    def _camera_toggled(self, checked):
        self.camera_switch.setText("On" if checked else "Off")
        self._update_more_title()
        if self.on_camera is not None:
            self.on_camera(checked)

    def _camera_chosen(self, position):
        if self.on_camera_index is not None:
            self.on_camera_index(self.camera_choice.itemData(position))

    def _full_toggled(self, checked):
        self.switch.setText("On" if checked else "Off")
        if self.on_full is not None:
            self.on_full(checked)

    # ---------- uso desde afuera ----------

    def set_group(self, name):
        self.group_label.setText(f"Hands up in: {name}" if name else "")

    def set_students(self, students):
        """Los estudiantes del grupo activo: [(numero, nombre)]."""
        _clear(self.students)
        self.empty_students.setVisible(not students)
        for index, (number, name) in enumerate(students):
            button = QPushButton()
            button.setObjectName("lbSecondary")
            button.setCursor(Qt.PointingHandCursor)
            button.setText(f"{number}  {name}" if name else f"{number}")
            button.setToolTip(f"{number} {name}".strip())
            button.clicked.connect(lambda checked=False, n=number: self.on_add and self.on_add(n))
            self.students.addWidget(button, index // STUDENT_COLUMNS, index % STUDENT_COLUMNS)

    def set_queue(self, entries):
        """La cola en orden: [(numero, nombre)]."""
        _clear(self.queue_box)
        if not entries:
            empty = QLabel("No one has raised a hand.")
            empty.setObjectName("setText")
            self.queue_box.addWidget(empty)
        for position, (number, name) in enumerate(entries, start=1):
            row = QFrame()
            row.setObjectName("setRow")
            row.setAttribute(Qt.WA_StyledBackground, True)
            line = QHBoxLayout(row)
            line.setContentsMargins(14, 6, 8, 6)
            line.setSpacing(12)
            place = QLabel(str(position))
            place.setObjectName("setRowTitle")
            place.setFixedWidth(22)
            line.addWidget(place)
            label = FitLabel(f"{name}  #{number:02d}" if name else f"#{number:02d}", 16, 12, True)
            palette = label.palette()
            palette.setColor(label.foregroundRole(), theme.color(theme.GOLD if position == 1 else theme.CREAM))
            label.setPalette(palette)
            line.addWidget(label, 1)
            remove = QPushButton()
            remove.setObjectName("lbSecondary")
            remove.setCursor(Qt.PointingHandCursor)
            remove.setIcon(icons.icon("x", theme.CREAM, 16))
            remove.setToolTip("Remove from the queue")
            remove.setFixedWidth(40)
            remove.clicked.connect(lambda checked=False, n=number: self.on_remove and self.on_remove(n))
            line.addWidget(remove)
            self.queue_box.addWidget(row)
        self.next_button.setEnabled(bool(entries))
        self.clear_button.setEnabled(bool(entries))

    def set_camera_choice(self, index):
        position = self.camera_choice.findData(index)
        if position >= 0:
            self.camera_choice.setCurrentIndex(position)

    def set_camera_state(self, on, note=None):
        """Refleja la camara (por ejemplo, si se apago sola por un error)."""
        self.camera_switch.blockSignals(True)
        self.camera_switch.setChecked(bool(on))
        self.camera_switch.blockSignals(False)
        self.camera_switch.setText("On" if on else "Off")
        self.camera_choice.setEnabled(not on)
        if on:
            self._show_more(True)       # encendida, se ve siempre
        else:
            self._update_more_title()
        if note:
            self.camera_note.setText(note)

    def set_full(self, full):
        """Refleja la lista completa (por ejemplo, abierta por voz)."""
        self.switch.blockSignals(True)
        self.switch.setChecked(bool(full))
        self.switch.blockSignals(False)
        self.switch.setText("On" if full else "Off")
