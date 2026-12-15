from PySide6.QtCore import QLineF, QPoint, QRectF, QSize, QTimer, Qt
from PySide6.QtGui import QFontMetricsF, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.command_processor import set_tracker_students
from core.layout import strip_position
from core.placement import inside, settle
from core.sounds import play, sound_for_change
from core.tracker_backup import backup_folder, backup_if_needed, start_new_period
from core.ticket_toast import FREEZE, GAIN, build_toast
from core.tracker_store import TrackerError, TrackerStore
from interface.celebration_popup import CelebrationPopup
from interface.leaderboard_page import DIALOG_STYLE, LEADERBOARD_STYLE, StudentActions, StudentList
from interface.leaderboard_window import LeaderboardWindow
from interface.groups_panel import GroupsPanel
from interface.screens import classroom_area, classroom_scale, classroom_screen
from interface import icons, theme

STRIP_HEIGHT = 48
COLLAPSED_WIDTH = 360
EXPANDED_WIDTH = 560
CLOSE_SIDE = 30

STYLE = """
#trackerRoot { background: transparent; }
#trackerStrip { background: transparent; }
QLabel { color: #12263A; font-size: 13px; }
QLabel#trackerLast { color: #FAF6EC; font-size: 16px; font-weight: bold; }
QLabel#hint { font-size: 12px; }
QPushButton#stripClose {
    background-color: #1B3A55;
    border: none;
    border-radius: 15px;
    padding: 0px;
}
QPushButton#stripClose:hover { background-color: #2A4A66; }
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
        f"QPushButton#stripClose {{ border-radius: {px(15)}px; }}"
    )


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


class LastEventView(QWidget):
    """Lo ultimo que paso, en la franja que ven los estudiantes: el icono, el
    nombre y lo que cambio ("+2 tickets") en una capsula. Sin numero, sin total
    y sin lugar en el marcador. Si no hay un suceso, muestra un mensaje."""

    def __init__(self):
        super().__init__()
        self._toast = None
        self._message = ""
        self._error = False
        self._scale = 1.0
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_scale(self, scale):
        self._scale = scale
        self.update()

    def set_toast(self, toast):
        self._toast, self._message, self._error = toast, "", False
        self.update()

    def set_message(self, text, error=False):
        self._toast, self._message, self._error = None, text, error
        self.update()

    def text(self):
        return self._toast.name + " " + self._toast.amount_text if self._toast else self._message

    def _font(self, pixels, bold=True):
        font = theme.font(1, bold)
        font.setPixelSize(max(8, int(pixels)))
        return font

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        area = QRectF(self.rect())
        h = area.height()
        if self._toast is None:
            font = self._font(h * 0.36, True)
            painter.setFont(font)
            painter.setPen(theme.color(theme.CORAL if self._error else theme.MUTED))
            text = QFontMetricsF(font).elidedText(
                ("⚠ " if self._error else "") + self._message,
                Qt.ElideRight, area.width(),
            )
            painter.drawText(area, Qt.AlignVCenter | Qt.AlignLeft, text)
            return

        toast = self._toast
        color = {GAIN: "#FFFFFF", FREEZE: theme.TEAL_BRIGHT}.get(toast.tone, theme.MUTED)
        edge = {GAIN: theme.TEAL, FREEZE: theme.TEAL_BRIGHT}.get(toast.tone, theme.PANEL_LINE)
        scale = self._scale

        # el icono en su cajita, a la izquierda
        side = h * 0.72
        icon_box = QRectF(area.x(), area.y() + (h - side) / 2, side, side)
        painter.setPen(Qt.NoPen)
        painter.setBrush(theme.color(theme.TEAL, 0.35))
        painter.drawEllipse(icon_box)
        inner = side * 0.23
        icon_name = "ticket-star" if toast.icon == "ticket" else toast.icon
        icons.paint_icon(painter, icon_box.adjusted(inner, inner, -inner, -inner),
                         icon_name, theme.TEAL_BRIGHT)

        # una raya fina
        line_x = icon_box.right() + 9 * scale
        line = QPen(theme.color(theme.TEAL_BRIGHT, 0.9))
        line.setWidthF(max(1.5, 2 * scale))
        line.setCapStyle(Qt.RoundCap)
        painter.setPen(line)
        painter.drawLine(QLineF(line_x, area.y() + h * 0.24, line_x, area.y() + h * 0.76))

        # la capsula de la derecha, y el nombre en lo que queda
        amount_font = self._font(h * 0.32)
        capsule_h = h * 0.58
        amount_w = QFontMetricsF(amount_font).horizontalAdvance(toast.amount_text) + h * 0.85
        capsule = QRectF(area.right() - amount_w - 3 * scale, area.y() + (h - capsule_h) / 2,
                         amount_w, capsule_h)
        name_x = line_x + 11 * scale
        name_font = self._font(h * 0.43)
        name_w = max(20.0, capsule.x() - 8 * scale - name_x)
        name = QFontMetricsF(name_font).elidedText(toast.name, Qt.ElideRight, name_w)
        painter.setFont(name_font)
        painter.setPen(theme.color("#FFFFFF"))
        painter.drawText(QRectF(name_x, area.y(), name_w, h),
                         Qt.AlignVCenter | Qt.AlignLeft, name)

        painter.setBrush(theme.color(theme.TEAL, 0.40))
        outline = QPen(theme.color(edge))
        outline.setWidthF(max(1.5, 2 * scale))
        painter.setPen(outline)
        painter.drawRoundedRect(capsule, capsule.height() / 2, capsule.height() / 2)
        painter.setFont(amount_font)
        painter.setPen(theme.color(color))
        painter.drawText(capsule, Qt.AlignCenter, toast.amount_text)


class AddStudentsDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Add students")
        # El seguimiento va siempre encima, así que sus cuadros también
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(DIALOG_STYLE)
        self.resize(340, 360)

        layout = QVBoxLayout(self)
        hint = QLabel(
            "Paste the names, one per line (for example, a column copied "
            "from Google Sheets or Excel). Numbers follow this order."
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
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Add")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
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
        self.on_group_changed = None  # funcion(): el grupo activo cambio
        self.expanded = False
        self._placed = False
        self._scale = 1.0       # escala de la pantalla del aula (core/scale.py)
        self._settling = False  # la franja se está acomodando sola
        self._press = None      # donde se pulso la franja (para distinguir clic de arrastre)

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
        self.last_label.set_scale(scale)
        for button in self._strip_buttons:
            size = max(10, round(16 * scale))
            button.setIconSize(QSize(size, size))
            button.setFixedSize(round(CLOSE_SIDE * scale), round(CLOSE_SIDE * scale))
        self._strip_row.setContentsMargins(round(9 * scale), 0, round(9 * scale), 0)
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

    def _strip_button(self, icon_name, color, tooltip, handler):
        button = QPushButton()
        button.setObjectName("stripClose")
        button.setToolTip(tooltip)
        button.setCursor(Qt.PointingHandCursor)
        button.setIcon(icons.icon(icon_name, color, 16))
        button.setIconSize(QSize(16, 16))
        button.setFixedSize(CLOSE_SIDE, CLOSE_SIDE)
        button.clicked.connect(lambda checked=False: handler())
        self._strip_buttons.append(button)
        return button

    def _build_strip(self):
        strip = QWidget()
        strip.setObjectName("trackerStrip")
        strip.setAttribute(Qt.WA_StyledBackground, True)
        strip.setFixedHeight(STRIP_HEIGHT)
        self._strip = strip
        self._strip_buttons = []

        row = QHBoxLayout(strip)
        row.setContentsMargins(9, 0, 9, 0)
        self._strip_row = row
        row.setSpacing(0)

        self.last_label = LastEventView()
        row.addWidget(self.last_label, 1)

        row.addSpacing(5)
        row.addWidget(self._strip_button("x", "#FFFFFF", "Hide", self.hide))
        return strip

    def _action_button(self, text, tooltip, handler):
        button = QPushButton(text)
        button.setObjectName("action")
        button.setToolTip(tooltip)
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _lb_button(self, kind, text, tooltip, handler, icon_name=None):
        button = QPushButton(text)
        button.setObjectName(kind)
        button.setToolTip(tooltip)
        button.setCursor(Qt.PointingHandCursor)
        if icon_name:
            color = theme.CREAM if kind != "lbQuiet" else theme.MUTED
            button.setIcon(icons.icon(icon_name, color, 18))
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _build_body(self):
        """La pagina Leaderboard del panel: lista limpia y acciones al pulsar
        un estudiante (la tarjeta vive en interface/leaderboard_page.py)."""
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        top = QHBoxLayout()
        top.setSpacing(10)
        self.class_combo = QComboBox()
        self.class_combo.activated.connect(self._on_class_chosen)
        top.addWidget(self.class_combo)
        top.addWidget(
            self._lb_button("lbIcon", "", "New group", self.new_class_dialog, "plus")
        )
        top.addStretch(1)
        top.addWidget(
            self._lb_button(
                "lbSecondary",
                "New Period",
                "Reset everyone's totals to zero (a backup is saved first)",
                self.new_period_dialog,
                "refresh-cw",
            )
        )
        top.addWidget(
            self._lb_button(
                "lbSecondary",
                "Reset Scores",
                "Set everyone's tickets and Spanish freezes to 0 (no backup)",
                self.reset_scores_dialog,
                "rotate-ccw",
            )
        )
        top.addWidget(
            self._lb_button(
                "lbPrimary",
                "Add Students",
                "Paste a list of names",
                self.add_students_dialog,
                "plus",
            )
        )
        layout.addLayout(top)

        self.feedback_label = QLabel("")
        self.feedback_label.setObjectName("feedback")
        self.feedback_label.setWordWrap(True)
        layout.addWidget(self.feedback_label)

        self.student_list = StudentList()
        self.student_list.chosen.connect(self.open_student)
        layout.addWidget(self.student_list)

        self.empty_hint = QLabel(
            "No students yet. Press Add Students and paste the names, one per line."
        )
        self.empty_hint.setObjectName("hint")
        self.empty_hint.setWordWrap(True)
        layout.addWidget(self.empty_hint)

        more = QHBoxLayout()
        more.setSpacing(4)
        more.addWidget(
            self._lb_button(
                "lbQuiet", "Undo", "Undo the last action", self.undo, "undo-2"
            )
        )
        more.addWidget(
            self._lb_button(
                "lbQuiet",
                "Classroom strip",
                "Show or hide the strip with the last action",
                self.toggle_strip,
                "eye",
            )
        )
        more.addWidget(
            self._lb_button(
                "lbQuiet",
                "Big board",
                "Show or hide the big board",
                self.toggle_board,
                "trophy",
            )
        )
        more.addStretch(1)
        layout.addLayout(more)
        layout.addStretch(1)

        body.setObjectName("trackerBody")
        body.setAttribute(Qt.WA_StyledBackground, True)
        body.setStyleSheet(LEADERBOARD_STYLE + "QWidget#trackerBody { background: transparent; }")
        self.actions = None      # la tarjeta se crea al pulsar el primer estudiante
        self.selected = None     # numero del estudiante con la tarjeta abierta
        return body

    # ---------- tarjeta de un estudiante ----------

    def _student(self, number):
        for student in self.store.students(self.class_id):
            if student.number == number:
                return student
        return None

    def _ensure_actions(self):
        if self.actions is None:
            card = StudentActions(self.body)
            card.ticket.connect(lambda sign: self._card_give("tickets", sign))
            card.freeze.connect(lambda sign: self._card_give("freezes", sign))
            card.rename.connect(self._card_rename)
            card.remove.connect(self._card_remove)
            card.closed.connect(self._card_closed)
            self.actions = card
        return self.actions

    def open_student(self, number):
        student = self._student(number)
        if student is None:
            return
        self.selected = number
        self.student_list.select(number)
        self._ensure_actions().open_for(student)

    def _card_closed(self):
        self.selected = None
        self.student_list.select(None)

    def _card_give(self, kind, sign):
        if self.selected is not None:
            self.give(self.selected, kind, sign)  # refresca la lista y la tarjeta

    def _card_rename(self):
        if self.selected is not None:
            self.rename_student_dialog(self.selected)

    def _card_remove(self):
        if self.selected is not None:
            self.remove_student_dialog(self.selected)

    def _dismiss_card(self):
        if self.actions is not None:
            self.actions.close_card()
        self.selected = None
        self.student_list.select(None)

    def _refresh_card(self):
        """Mantiene la tarjeta al dia; si el estudiante ya no esta, la cierra."""
        if self.selected is None or self.actions is None:
            return
        student = self._student(self.selected)
        if student is None:
            self.actions.close_card()
        else:
            self.actions.show_student(student)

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
        students = self.store.students(self.class_id)
        self.student_list.set_students(students)
        self.empty_hint.setVisible(not students)
        self._refresh_card()
        set_tracker_students([s.number for s in students])
        self.adjustSize()
        self._refresh_board()

    def _refresh_last(self):
        if not self.store.students(self.class_id):
            self._say("Add students to get started")
            return
        result = self.store.last_event(self.class_id)
        if result is None:
            self._say("No actions yet")
        else:
            self._say(describe(result), event=result)

    def _say(self, text, error=False, event=None, undone=False):
        """text va al aviso de la pagina del profesor; la franja de los
        estudiantes muestra el suceso (icono, nombre, cambio) o un mensaje."""
        if event is not None and not error:
            self.last_label.set_toast(build_toast(event, undone))
        else:
            self.last_label.set_message(text, error)
        self.feedback_label.setText(("⚠ " if error else "") + text)
        self.feedback_label.setStyleSheet(
            f"color: {theme.CORAL};" if error else ""
        )

    def _on_class_chosen(self, index):
        class_id = self.class_combo.itemData(index)
        if class_id is None:
            return
        self.select_class(class_id)

    def select_class(self, class_id):
        """Pone ese grupo como el activo (igual que elegirlo en la lista del
        Leaderboard): los tickets por voz y la lista pasan a ese grupo."""
        self.store.set_active_class(class_id)
        self.class_id = class_id
        self._dismiss_card()
        self.refresh()
        self._notify_group_changed()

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
        self._say(text, event=result)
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
        self._say(text, event=result, undone=True)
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
        dialog.setWindowTitle("New group")
        dialog.setLabelText("Group name:")
        dialog.setOkButtonText("Create")
        dialog.setCancelButtonText("Cancel")
        dialog.setStyleSheet(DIALOG_STYLE)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        try:
            class_id = self.store.add_class(dialog.textValue())
            self.store.set_active_class(class_id)
        except TrackerError as error:
            self._say(str(error), error=True)
            return False
        self.class_id = class_id
        self._dismiss_card()
        self.refresh()
        self._notify_group_changed()
        return True

    def _notify_group_changed(self):
        if self.on_group_changed is not None:
            self.on_group_changed()

    def remove_student_dialog(self, number):
        names = {s.number: s.name for s in self.store.students(self.class_id)}
        if number not in names:
            self._say(f"There is no student number {number}.", error=True)
            return

        box = QMessageBox(self.body)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setStyleSheet(DIALOG_STYLE)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Remove student")
        box.setText(f"Remove #{number} {names[number]} from the class?")
        box.setInformativeText("Their history is kept.")
        remove_button = box.addButton("Remove", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(remove_button)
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

    def rename_student_dialog(self, number):
        names = {s.number: s.name for s in self.store.students(self.class_id)}
        if number not in names:
            self._say(f"There is no student number {number}.", error=True)
            return

        dialog = QInputDialog(self.body)
        dialog.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dialog.setWindowTitle("Rename student")
        dialog.setLabelText(f"New name for #{number}:")
        dialog.setTextValue(names[number])
        dialog.setOkButtonText("Save")
        dialog.setCancelButtonText("Cancel")
        dialog.setStyleSheet(DIALOG_STYLE)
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
        box.setStyleSheet(DIALOG_STYLE)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("New period")
        box.setText("Start a new period for this group?")
        box.setInformativeText(
            "Everyone's tickets and Spanish freezes go back to 0. "
            "A full backup is saved first in:\n" + str(backup_folder())
        )
        start_button = box.addButton(
            "Start from zero", QMessageBox.ButtonRole.AcceptRole
        )
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(start_button)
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

    def reset_scores_dialog(self):
        """Pone los tickets y los freezes de todos en 0, sin copia de seguridad
        (el historial queda guardado, igual que con un periodo nuevo)."""
        box = QMessageBox(self.body)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setStyleSheet(DIALOG_STYLE)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Reset scores")
        box.setText("Reset all scores to 0?")
        box.setInformativeText(
            "Everyone's tickets and Spanish freezes go back to 0 "
            "for this group. No backup is made."
        )
        reset_button = box.addButton("Reset to 0", QMessageBox.ButtonRole.AcceptRole)
        cancel_button = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_button)
        box.exec()
        if box.clickedButton() is not reset_button:
            return

        try:
            self.store.new_period(self.class_id)
        except TrackerError as error:
            self._say(f"Not reset: {error}", error=True)
            return
        self._say("All scores are back to 0")
        self._refresh_table()

    # ---------- cierre y mover la ventana ----------

    def closeEvent(self, event):
        set_tracker_students([])  # sin seguimiento no hay frases de tickets
        self.board.close()
        self.celebration.close()
        super().closeEvent(event)

    def _on_strip(self, event):
        return (event.button() == Qt.LeftButton
                and event.position().y() <= self._strip.height())

    def mousePressEvent(self, event):
        # Un clic en la franja abre o cierra el leaderboard grande; si se
        # arrastra, la mueve.
        if self._on_strip(event):
            self._press = event.globalPosition().toPoint()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press is not None and event.buttons() & Qt.LeftButton:
            moved = event.globalPosition().toPoint() - self._press
            if moved.manhattanLength() > 6:
                self._press = None
                self.windowHandle().startSystemMove()
                return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._press is not None and event.button() == Qt.LeftButton:
            self._press = None
            self.toggle_board()
            event.accept()
            return
        super().mouseReleaseEvent(event)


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
        self.on_group_changed = None     # funcion(): el grupo activo cambio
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

    def _group_changed(self):
        if self.on_group_changed is not None:
            self.on_group_changed()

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
            self.window.on_group_changed = self._group_changed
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
