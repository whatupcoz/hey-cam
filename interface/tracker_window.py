from PySide6.QtCore import QPoint, QRectF, QTimer, Qt
from PySide6.QtGui import QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.command_processor import set_tracker_students
from core.layout import strip_position
from core.placement import inside, settle
from core.sounds import play, sound_for_change
from core.tracker_backup import backup_folder, backup_if_needed, start_new_period
from core.tracker_store import MAX_AMOUNT, TrackerError, TrackerStore
from interface.celebration_popup import CelebrationPopup
from interface.leaderboard_window import LeaderboardWindow
from interface.groups_panel import GroupsPanel
from interface.screens import classroom_area, classroom_scale, classroom_screen
from interface import theme

STRIP_HEIGHT = 48
COLLAPSED_WIDTH = 440
EXPANDED_WIDTH = 560

STYLE = """
#trackerRoot { background: transparent; }
#trackerStrip { background: transparent; }
QLabel { color: #12263A; font-size: 13px; }
QLabel#trackerLast { color: #FAF6EC; font-size: 16px; font-weight: bold; }
QLabel#hint { font-size: 12px; }
QPushButton#stripButton {
    background: transparent;
    color: #FAF6EC;
    border: none;
    font-size: 18px;
    padding: 4px 10px;
}
QPushButton#stripButton:hover { background-color: #2A4A66; border-radius: 16px; }
QPushButton#action {
    background-color: #E4DDCB;
    color: #12263A;
    border: none;
    border-radius: 6px;
    padding: 7px 10px;
    font-size: 13px;
}
QPushButton#action:hover { background-color: #D6CDB6; }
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
"""

def strip_style(scale):
    """Estilo extra de la franja a la escala de la pantalla del aula (la franja
    es lo único de esta ventana que ven los estudiantes)."""

    def px(value):
        return max(1, round(value * scale))

    return (
        f"QLabel#trackerLast {{ font-size: {px(16)}px; }}"
        f"QPushButton#stripButton {{ font-size: {px(18)}px;"
        f" padding: {px(4)}px {px(10)}px; }}"
        f"QPushButton#stripButton:hover {{ border-radius: {px(16)}px; }}"
    )


DIALOG_STYLE = """
QDialog { background-color: #FAF6EC; }
QLabel { color: #12263A; }
QPlainTextEdit { background-color: #FFFFFF; color: #12263A; }
"""


def describe(result):
    """Texto corto de una acción, para la franja."""
    icon = "🎟" if result.kind == "tickets" else "❄"
    if result.applied == 0:
        return f"#{result.number} {result.name} · {icon} is already at {result.total}"
    sign = "+" if result.applied > 0 else "−"
    return (
        f"#{result.number} {result.name} · {icon} "
        f"{sign}{abs(result.applied)} → {result.total}"
    )


class AddStudentsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Agregar estudiantes")
        # El seguimiento va siempre encima, así que sus cuadros también
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(DIALOG_STYLE)
        self.resize(340, 360)

        layout = QVBoxLayout(self)
        hint = QLabel(
            "Pega los nombres, uno por línea (por ejemplo, una columna "
            "copiada de Google Sheets o Excel). Los números siguen este orden."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Student A\nStudent B\nStudent C")
        layout.addWidget(self.edit, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Agregar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def names(self):
        return self.edit.toPlainText().splitlines()


class TrackerWindow(QWidget):
    """Franja flotante con la última acción y, si se pide, la lista completa."""

    def __init__(self, store):
        super().__init__()
        self.store = store
        self.class_id = None
        self.expanded = False
        self._placed = False
        self._scale = 1.0       # escala de la pantalla del aula (core/scale.py)
        self._settling = False  # la franja se está acomodando sola

        # Medio segundo después de dejar de moverla, se pega al margen
        self._settle_timer = QTimer(self)
        self._settle_timer.setSingleShot(True)
        self._settle_timer.setInterval(500)
        self._settle_timer.timeout.connect(self._settle_position)

        # Ventanas auxiliares: el mensaje grande y el marcador para la clase
        self.celebration = CelebrationPopup()
        # Sin ranking: la tarjeta ya no lleva corona (con rank_of = self._rank_of volvería)
        self.celebration.rank_of = None
        self.sound_enabled = lambda: True  # el controlador lo conecta con el botón de sonido
        self.board = LeaderboardWindow()

        self.setObjectName("trackerRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Tracker")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_strip())
        self.body = self._build_body()  # vive en el panel del profesor (Leaderboard)

        self._ensure_class()
        self.set_expanded(False)
        self.refresh()

    def moveEvent(self, event):
        super().moveEvent(event)
        if not self._settling:
            self._settle_timer.start()

    def _settle_position(self):
        """Al soltarla cerca de un borde de la pantalla del aula, se pega al
        margen de siempre. Si la dejaron en otra pantalla, no se toca."""
        area = classroom_area()
        if not inside(area, self.x() + 60, self.y() + STRIP_HEIGHT // 2):
            return
        x, y = settle(self.x(), self.y(), self.width(), self.height(), area)
        if (x, y) != (self.x(), self.y()):
            self._settling = True
            self.move(x, y)
            self._settling = False

    def apply_scale(self):
        """Tamaño de la franja según la pantalla del aula (1.0 = 1920x1080)."""
        scale = classroom_scale()
        if scale == self._scale:
            return
        self._scale = scale
        self.setStyleSheet(STYLE + strip_style(scale))
        self._strip.setFixedHeight(round(STRIP_HEIGHT * scale))
        self._strip_row.setContentsMargins(round(22 * scale), 0, round(10 * scale), 0)
        self.setFixedWidth(round(COLLAPSED_WIDTH * scale))
        self.adjustSize()
        self.update()

    def strip_rect(self):
        """La franja (sin la lista de abajo) en pantalla: (x, y, ancho, alto).
        De ella cuelga la ayuda rápida del leaderboard."""
        return (self.x(), self.y(), self.width(), self._strip.height())

    def reset_position(self):
        """Vuelve a su sitio de siempre: arriba y al centro de la pantalla del aula
        (o más a la izquierda si la pantalla es angosta y taparía el vocabulario)."""
        self.apply_scale()
        self.move(*strip_position(classroom_area(), self.width(), self._scale))
        self._placed = True

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = theme.RADIUS_CARD if self.expanded else STRIP_HEIGHT * self._scale / 2
        shape = QPainterPath()
        shape.addRoundedRect(rect, radius, radius)

        painter.setClipPath(shape)
        if self.expanded:
            painter.fillRect(self.rect(), theme.color(theme.CREAM))
            painter.fillRect(0, 0, self.width(), STRIP_HEIGHT, theme.color(theme.NAVY))
        else:
            painter.fillRect(self.rect(), theme.color(theme.NAVY))
        painter.setClipping(False)

        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(theme.color(theme.TEAL), theme.BORDER_WIDTH))
        painter.drawRoundedRect(rect, radius, radius)

    # ---------- construcción ----------

    def _strip_button(self, text, tooltip, handler):
        button = QPushButton(text)
        button.setObjectName("stripButton")
        button.setToolTip(tooltip)
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _build_strip(self):
        strip = QWidget()
        strip.setObjectName("trackerStrip")
        strip.setAttribute(Qt.WA_StyledBackground, True)
        strip.setFixedHeight(STRIP_HEIGHT)
        self._strip = strip

        row = QHBoxLayout(strip)
        row.setContentsMargins(22, 0, 10, 0)
        self._strip_row = row
        row.setSpacing(0)

        self.last_label = QLabel("")
        self.last_label.setObjectName("trackerLast")
        self.last_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        row.addWidget(self.last_label, 1)

        row.addWidget(
            self._strip_button(
                "🏆", "Mostrar u ocultar el marcador grande", self.toggle_board
            )
        )
        row.addWidget(
            self._strip_button("➕", "Agregar estudiantes", self.add_students_dialog)
        )
        row.addWidget(self._strip_button("✕", "Ocultar", self.hide))
        return strip

    def _action_button(self, text, tooltip, handler):
        button = QPushButton(text)
        button.setObjectName("action")
        button.setToolTip(tooltip)
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _build_body(self):
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(14, 10, 14, 12)
        layout.setSpacing(10)

        show_row = QHBoxLayout()
        show_row.addWidget(
            self._action_button(
                "Franja en el aula",
                "Muestra u oculta la franja con la última acción",
                self.toggle_strip,
            )
        )
        show_row.addWidget(
            self._action_button(
                "🏆 Marcador grande",
                "Muestra u oculta el marcador grande",
                self.toggle_board,
            )
        )
        show_row.addWidget(
            self._action_button(
                "➕ Agregar estudiantes",
                "Pega una lista de nombres",
                self.add_students_dialog,
            )
        )
        show_row.addStretch()
        layout.addLayout(show_row)

        self.feedback_label = QLabel("")
        self.feedback_label.setWordWrap(True)
        layout.addWidget(self.feedback_label)

        class_row = QHBoxLayout()
        self.class_combo = QComboBox()
        self.class_combo.activated.connect(self._on_class_chosen)
        class_row.addWidget(self.class_combo, 1)
        class_row.addWidget(
            self._action_button("＋ Grupo", "Crear un grupo nuevo", self.new_class_dialog)
        )
        layout.addLayout(class_row)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(28)
        self.grid.setVerticalSpacing(4)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        layout.addLayout(self.grid)

        self.empty_hint = QLabel(
            "Aún no hay estudiantes. Pulsa ➕ y pega los nombres, uno por línea."
        )
        self.empty_hint.setObjectName("hint")
        self.empty_hint.setWordWrap(True)
        layout.addWidget(self.empty_hint)

        entry = QHBoxLayout()
        entry.addWidget(QLabel("Estudiante #"))
        self.number_spin = QSpinBox()
        self.number_spin.setRange(1, 1)
        entry.addWidget(self.number_spin)
        entry.addSpacing(12)
        entry.addWidget(QLabel("Cantidad"))
        self.amount_spin = QSpinBox()
        self.amount_spin.setRange(1, MAX_AMOUNT)
        entry.addWidget(self.amount_spin)
        entry.addStretch()
        layout.addLayout(entry)

        buttons = QHBoxLayout()
        buttons.addWidget(
            self._action_button("🎟 +", "Dar tickets", lambda: self._manual("tickets", 1))
        )
        buttons.addWidget(
            self._action_button("🎟 −", "Quitar tickets", lambda: self._manual("tickets", -1))
        )
        buttons.addWidget(
            self._action_button("❄ +", "Sumar Spanish freeze", lambda: self._manual("freezes", 1))
        )
        buttons.addWidget(
            self._action_button("❄ −", "Quitar Spanish freeze", lambda: self._manual("freezes", -1))
        )
        layout.addLayout(buttons)

        more = QHBoxLayout()
        more.addWidget(self._action_button("↶ Deshacer", "Deshace la última acción", self.undo))
        more.addWidget(
            self._action_button(
                "✏ Renombrar",
                "Cambia el nombre del estudiante elegido",
                self.rename_student_dialog,
            )
        )
        more.addWidget(
            self._action_button("🗑 Quitar", "Quita al estudiante de la lista", self.remove_student_dialog)
        )
        more.addWidget(
            self._action_button(
                "🔄 Nuevo periodo",
                "Reinicia los totales a cero (guarda una copia antes)",
                self.new_period_dialog,
            )
        )
        more.addStretch()
        layout.addLayout(more)

        body.setObjectName("trackerBody")
        body.setAttribute(Qt.WA_StyledBackground, True)
        body.setStyleSheet(STYLE + "QWidget#trackerBody { background-color: #FAF6EC; }")
        return body

    # ---------- grupo y lista ----------

    def _ensure_class(self):
        if self.store.active_class_id() is None:
            self.store.set_active_class(self.store.add_class("Group 1"))
        self.class_id = self.store.active_class_id()

    def refresh(self):
        self._refresh_classes()
        self._refresh_table()
        self._refresh_last()

    def _refresh_classes(self):
        self.class_combo.blockSignals(True)
        self.class_combo.clear()
        for info in self.store.classes():
            self.class_combo.addItem(info.name, info.id)
        position = self.class_combo.findData(self.class_id)
        if position >= 0:
            self.class_combo.setCurrentIndex(position)
        self.class_combo.blockSignals(False)

    def _refresh_table(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()

        students = self.store.students(self.class_id)
        half = (len(students) + 1) // 2  # dos columnas, la primera un poco más larga
        for index, student in enumerate(students):
            column, row = (0, index) if index < half else (1, index - half)
            label = QLabel(
                f"{student.number}  {student.name}   "
                f"🎟 {student.tickets}   ❄ {student.freezes}"
            )
            label.setSizePolicy(
                QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
            )
            self.grid.addWidget(label, row, column)

        self.empty_hint.setVisible(not students)
        self.number_spin.setRange(1, max((s.number for s in students), default=1))
        set_tracker_students([s.number for s in students])
        self.adjustSize()
        self._refresh_board()

    def _refresh_last(self):
        if not self.store.students(self.class_id):
            self._say("Add students with ➕")
            return
        result = self.store.last_event(self.class_id)
        self._say("No actions yet" if result is None else describe(result))

    def _say(self, text, error=False):
        self.last_label.setText(("⚠ " if error else "") + text)
        self.last_label.setStyleSheet("color: #FF9C8F;" if error else "")
        self.feedback_label.setText(("⚠ " if error else "") + text)
        self.feedback_label.setStyleSheet("color: #B03A2E;" if error else "")

    def _on_class_chosen(self, index):
        class_id = self.class_combo.itemData(index)
        if class_id is None:
            return
        self.store.set_active_class(class_id)
        self.class_id = class_id
        self.refresh()

    # ---------- marcador grande ----------

    def _board_title(self):
        for info in self.store.classes():
            if info.id == self.class_id:
                return info.name
        return ""

    def show_board(self):
        self.board.show_board(self._board_title(), self.store.students(self.class_id))

    def hide_board(self):
        self.board.hide()

    def toggle_board(self):
        if self.board.isVisible():
            self.hide_board()
        else:
            self.show_board()

    def _refresh_board(self):
        if self.board.isVisible():
            self.board.set_data(
                self._board_title(), self.store.students(self.class_id)
            )

    # ---------- posición y estado recordados ----------

    def apply_state(self, state):
        """Restaura dónde estaba la ventana y si estaba desplegada."""
        self.apply_scale()
        x, y = state.get("x"), state.get("y")
        if x is not None and y is not None and self._is_position_visible(x, y):
            # Entera dentro de la pantalla del aula y con el margen de siempre
            x, y = settle(x, y, self.width(), self.height(), classroom_area())
            self.move(x, y)
            self._placed = True
        self.set_expanded(bool(state.get("expanded")))

    def _is_position_visible(self, x, y):
        # Un punto de la franja debe quedar dentro de la pantalla del aula
        point = QPoint(x + 60, y + STRIP_HEIGHT // 2)
        return classroom_screen().availableGeometry().contains(point)

    # ---------- mostrar y ocultar ----------

    def set_expanded(self, expanded):
        self.expanded = False  # la lista ya no se despliega aqui
        self.setFixedWidth(round(COLLAPSED_WIDTH * self._scale))
        self.adjustSize()

    def toggle_table(self):
        self.set_expanded(not self.expanded)

    def toggle_strip(self):
        """Muestra u oculta la franja en la pantalla del aula."""
        if self.isVisible():
            self.hide()
        else:
            self.show_strip()

    def show_strip(self):
        """Muestra la franja sin quitarle el teclado a la presentación."""
        self.apply_scale()
        if not self._placed:
            self.move(*strip_position(classroom_area(), self.width(), self._scale))
            self._placed = True
        self.refresh()
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.show()
        self.raise_()

    # ---------- acciones ----------

    def give(self, number, kind, amount):
        """Suma o resta tickets o congelamientos. Devuelve el texto del resultado."""
        try:
            result = self.store.give(self.class_id, number, kind, amount)
        except TrackerError as error:
            self._say(str(error), error=True)
            return None
        text = describe(result)
        self._say(text)
        self._refresh_table()
        if result.applied != 0:
            self.celebration.show_result(result)
            sound = sound_for_change(kind, result.applied)
            if sound:
                play(sound, self.sound_enabled())
        return text

    def _rank_of(self, number):
        """Lugar del estudiante en el marcador (para la corona de la tarjeta)."""
        from core.celebration import position_of

        return position_of(self.store.students(self.class_id), number)

    def _manual(self, kind, sign):
        self.give(self.number_spin.value(), kind, sign * self.amount_spin.value())

    def undo(self):
        try:
            result = self.store.undo(self.class_id)
        except TrackerError as error:
            self._say(str(error), error=True)
            return None
        if result is None:
            self._say("Nothing to undo")
            return "Nothing to undo"
        text = "↶ " + describe(result)
        self._say(text)
        self._refresh_table()
        self.celebration.show_result(result, undone=True)
        return text

    # ---------- cuadros de diálogo ----------

    def add_students_dialog(self):
        dialog = AddStudentsDialog(self.body)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            added = self.store.add_students(self.class_id, dialog.names())
        except TrackerError as error:
            self._say(str(error), error=True)
            return
        self._say("1 student added" if added == 1 else f"{added} students added")
        self._refresh_table()

    def new_class_dialog(self):
        dialog = QInputDialog(self.body)
        dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dialog.setWindowTitle("Nuevo grupo")
        dialog.setLabelText("Nombre del grupo:")
        dialog.setOkButtonText("Crear")
        dialog.setCancelButtonText("Cancelar")
        dialog.setStyleSheet(
            DIALOG_STYLE + "QLineEdit { background-color: #FFFFFF; color: #12263A; }"
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            class_id = self.store.add_class(dialog.textValue())
            self.store.set_active_class(class_id)
        except TrackerError as error:
            self._say(str(error), error=True)
            return
        self.class_id = class_id
        self.refresh()

    def remove_student_dialog(self):
        number = self.number_spin.value()
        names = {s.number: s.name for s in self.store.students(self.class_id)}
        if number not in names:
            self._say(f"There is no student number {number}.", error=True)
            return

        box = QMessageBox(self.body)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Quitar estudiante")
        box.setText(f"¿Quitar a #{number} {names[number]} de la lista?")
        box.setInformativeText("Su historial se conserva.")
        remove_button = box.addButton("Quitar", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not remove_button:
            return

        try:
            self.store.remove_student(self.class_id, number)
        except TrackerError as error:
            self._say(str(error), error=True)
            return
        self._say(f"#{number} {names[number]} removed")
        self._refresh_table()

    def rename_student_dialog(self):
        number = self.number_spin.value()
        names = {s.number: s.name for s in self.store.students(self.class_id)}
        if number not in names:
            self._say(f"There is no student number {number}.", error=True)
            return

        dialog = QInputDialog(self.body)
        dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dialog.setWindowTitle("Renombrar estudiante")
        dialog.setLabelText(f"Nuevo nombre para #{number}:")
        dialog.setTextValue(names[number])
        dialog.setOkButtonText("Guardar")
        dialog.setCancelButtonText("Cancelar")
        dialog.setStyleSheet(
            DIALOG_STYLE + "QLineEdit { background-color: #FFFFFF; color: #12263A; }"
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            self.store.rename_student(self.class_id, number, dialog.textValue())
        except TrackerError as error:
            self._say(str(error), error=True)
            return

        self._refresh_table()  # también actualiza el marcador grande
        new_name = next(
            (s.name for s in self.store.students(self.class_id) if s.number == number),
            "",
        )
        self._say(f"#{number} is now {new_name}")

    def new_period_dialog(self):
        box = QMessageBox(self.body)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Nuevo periodo")
        box.setText("¿Empezar un periodo nuevo en este grupo?")
        box.setInformativeText(
            "Los tickets y Spanish freezes de todos vuelven a 0. "
            "Antes se guarda una copia completa en:\n" + str(backup_folder())
        )
        start_button = box.addButton(
            "Empezar de cero", QMessageBox.ButtonRole.AcceptRole
        )
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not start_button:
            return

        try:
            period, path = start_new_period(self.store, self.class_id)
        except TrackerError as error:
            self._say(f"Not reset: {error}", error=True)
            return
        self._say(f"Period {period} started. Backup: {path.name}")
        self._refresh_table()

    # ---------- cierre y mover la ventana ----------

    def closeEvent(self, event):
        set_tracker_students([])  # sin seguimiento no hay frases de tickets
        self.board.close()
        self.celebration.close()
        super().closeEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().y() <= STRIP_HEIGHT:
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)


class TrackerController:
    """Abre y cierra la ventana del seguimiento, el panel de grupos y el
    archivo de datos.

    Todo se crea la primera vez que se necesita, así que no suma nada al
    arranque de Hey Cam si no estaba abierto, y un problema con el archivo
    no afecta al timer.
    """

    def __init__(self, parent):
        self._parent = parent
        self.store = None
        self.window = None
        self.groups_panel = None
        self.on_groups_attention = None  # funcion(): llevar al profesor al panel de grupos
        self._state = {"visible": False, "expanded": False, "x": None, "y": None}
        self._seen_on_clear = None  # lo que estaba visible al despejar la pantalla

    def _ensure_store(self):
        """Abre el archivo de datos la primera vez que hace falta."""
        if self.store is None:
            try:
                self.store = TrackerStore()
            except TrackerError as error:
                QMessageBox.warning(self._parent, "Hey Cam", str(error))
                return None
        return self.store

    def _sound_enabled(self):
        """True si el botón de sonido del timer está activado."""
        timer = getattr(self._parent, "timer_widget", None)
        return True if timer is None else timer.sound_enabled

    def restore(self, state):
        """Se llama al arrancar: reabre el seguimiento si estaba abierto."""
        self._state = dict(state)
        if self._state.get("visible"):
            self.show()

    def state(self):
        """Dónde está y cómo está, para guardarlo. Si nunca se abrió en esta
        sesión, conserva lo que había guardado."""
        if self.window is not None:
            position = self.window.pos()
            self._state = {
                "visible": self.window.isVisible() or self._strip_was_visible(),
                "expanded": self.window.expanded,
                "x": position.x(),
                "y": position.y(),
            }
        return dict(self._state)

    def handle_command(self, command):
        """Ejecuta un comando de voz del seguimiento. Devuelve el mensaje que
        se muestra en el panel de voz, o None si no se pudo."""
        action = command.action

        if action == "tracker.show":
            self.show()
            return "Seguimiento visible" if self.window is not None else None

        if action == "tracker.board_show":
            self.show()  # lo abre si todavía no estaba abierto
            if self.window is None:
                return None
            self.window.show_board()
            return "Marcador visible"

        if self.window is None:
            return "El seguimiento no está abierto"

        if action == "tracker.hide":
            self.window.hide_board()
            self.window.hide()
            return "Seguimiento oculto"
        if action == "tracker.board_hide":
            self.window.hide_board()
            return "Marcador oculto"
        if action == "tracker.tickets":
            return self.window.give(command.target, "tickets", command.value) or (
                "No se pudo dar los tickets"
            )
        if action == "tracker.freeze":
            return self.window.give(command.target, "freezes", 1) or (
                "No se pudo sumar el congelamiento"
            )
        if action == "tracker.unfreeze":
            return self.window.give(command.target, "freezes", -1) or (
                "No se pudo quitar el congelamiento"
            )
        if action == "tracker.undo":
            return self.window.undo()
        return None

    def reset_position(self):
        """Devuelve la franja a su sitio de siempre en la pantalla del aula."""
        self._state = dict(self._state, x=None, y=None)
        if self.window is not None:
            self.window.reset_position()

    def toggle(self):
        if self.window is not None and self.window.isVisible():
            self.window.hide()
        else:
            self.show()

    def ensure_window(self):
        """La ventana del seguimiento (se crea la primera vez), sin mostrar
        la franja. None si no hay datos."""
        if self.window is None:
            if self._ensure_store() is None:
                return None
            self.window = TrackerWindow(self.store)
            self.window.sound_enabled = self._sound_enabled
            self.window.apply_state(self._state)
        return self.window

    def show(self):
        window = self.ensure_window()
        if window is not None:
            window.show_strip()

    def handle_groups_command(self, command):
        """Ejecuta un comando de voz de los grupos. Devuelve el mensaje que se
        muestra en el panel de voz, o None si no se pudo."""
        panel = self.ensure_groups_panel()
        if panel is None:
            return None

        action = command.action
        if action == "groups.create":
            return panel.voice_create(command.value)
        if action == "groups.reshuffle":
            return panel.voice_reshuffle()
        if action == "groups.confirm":
            return panel.voice_confirm()
        if action == "groups.show":
            return panel.voice_show()
        if action == "groups.team":
            return panel.voice_team(command.value)
        if action == "groups.hide":
            return panel.voice_hide()
        return None

    def ensure_groups_panel(self):
        """El panel de grupos (se crea la primera vez). None si no hay datos."""
        store = self._ensure_store()
        if store is None:
            return None
        if self.groups_panel is None:
            self.groups_panel = GroupsPanel(
                store, settings=getattr(self._parent, "settings", None)
            )
            self.groups_panel.on_attention = self._groups_attention
        return self.groups_panel

    def _groups_attention(self):
        if self.on_groups_attention is not None:
            self.on_groups_attention()
        elif self.groups_panel is not None:
            self.groups_panel.show_panel()

    # ---------- despejar la pantalla de los estudiantes ----------

    def _strip_was_visible(self):
        # Si la app se cierra con la pantalla despejada, la franja se
        # recuerda como visible (así vuelve en la próxima sesión)
        return bool(self._seen_on_clear and self._seen_on_clear.get("strip"))

    def clear_for_students(self):
        """Oculta la franja, el marcador grande, el mensaje de celebración y
        los grupos. No cambia ningún dato. Devuelve qué estaba visible."""
        seen = {"strip": False, "board": False, "groups": False}
        window = self.window
        if window is not None:
            seen["strip"] = window.isVisible()
            seen["board"] = window.board.isVisible()
            window.celebration.hide()
            window.board.hide()
            window.hide()
        panel = self.groups_panel
        if panel is not None and panel.display.isVisible():
            seen["groups"] = True
            panel.display.hide()
        self._seen_on_clear = seen
        return seen

    def restore_for_students(self, seen=None):
        """Vuelve a mostrar lo que estaba visible antes de despejar."""
        if seen is None:
            seen = self._seen_on_clear or {}
        self._seen_on_clear = None
        if seen.get("strip"):
            self.show()
        if seen.get("board") and self.window is not None:
            self.window.show_board()
        if seen.get("groups") and self.groups_panel is not None:
            self.groups_panel.voice_show()  # sin repetir la animación

    def open_groups_panel(self):
        """Abre el panel privado de presentes y niveles."""
        panel = self.ensure_groups_panel()
        if panel is not None:
            panel.show_panel()

    def close(self):
        if self.groups_panel is not None:
            self.groups_panel.close()
        if self.window is not None:
            self.window.close()
        if self.store is not None:
            try:
                backup_if_needed(self.store)  # copia del día, solo si hubo cambios
            except (TrackerError, OSError):
                pass  # una copia que falla nunca debe impedir cerrar
            self.store.close()
        self.window = None
        self.groups_panel = None
        self.store = None
