"""Ventana para cuidar un grupo: su nombre, sus estudiantes y, si hace falta,
quitarlo. Se abre desde las tarjetas "Your groups" de Class Flow.

Todo se guarda al momento (no hay boton de guardar). La ventana recuerda si
algo cambio (`changed`) y si el grupo se elimino (`deleted`) para que quien la
abrio ponga al dia el resto de Hey Cam.
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.tracker_store import TrackerError
from interface import icons, theme
from interface.leaderboard_page import LEADERBOARD_STYLE

STYLE = LEADERBOARD_STYLE + f"""
QDialog, QMessageBox {{ background-color: {theme.NAVY}; }}
QLabel {{ color: {theme.CREAM}; font-size: 14px; background: transparent; }}
QLabel#editorTitle {{ font-size: 20px; font-weight: bold; }}
QLabel#editorSection {{ font-size: 15px; font-weight: bold; }}
QLabel#editorHint {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#editorNumber {{ color: {theme.MUTED}; font-size: 14px; font-weight: bold; }}
QLabel#editorMessage {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#editorMessage[kind="error"] {{ color: {theme.CORAL}; }}
QLabel#editorMessage[kind="ok"] {{ color: {theme.GREEN}; }}
QLineEdit, QPlainTextEdit {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 6px 10px; font-size: 15px;
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
QScrollArea {{ border: none; background: transparent; }}
QWidget#editorList {{ background: transparent; }}
QPushButton#rowIcon {{
    background-color: transparent; border: 2px solid {theme.PANEL_LINE};
    border-radius: 12px;
}}
QPushButton#rowIcon:hover {{ border-color: {theme.CORAL}; }}
QPushButton#dangerButton {{
    background-color: transparent; color: {theme.CORAL};
    border: 2px solid {theme.CORAL}; border-radius: 14px;
    padding: 8px 16px; font-size: 14px; font-weight: bold;
}}
QPushButton#dangerButton:disabled {{ color: {theme.PANEL_OFF}; border-color: {theme.PANEL_LINE}; }}
"""


def _button(text, name="lbSecondary"):
    button = QPushButton(text)
    button.setObjectName(name)
    button.setCursor(Qt.PointingHandCursor)
    button.setAutoDefault(False)
    return button


class GroupEditor(QDialog):
    def __init__(self, store, class_id, parent=None):
        super().__init__(parent)
        self.store = store
        self.class_id = class_id
        self.changed = False
        self.deleted = False
        self.setWindowTitle("Edit group")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(STYLE)
        self.setMinimumSize(520, 640)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(10)

        layout.addWidget(self._label("Group", "editorTitle"))
        name_row = QHBoxLayout()
        name_row.setSpacing(10)
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(40)
        self.name_edit.returnPressed.connect(self._rename_group)
        name_row.addWidget(self.name_edit, 1)
        rename = _button("Rename")
        rename.clicked.connect(lambda checked=False: self._rename_group())
        name_row.addWidget(rename)
        layout.addLayout(name_row)

        self.students_title = self._label("", "editorSection")
        layout.addWidget(self.students_title)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_body = QWidget()
        self.list_body.setObjectName("editorList")
        self.list_layout = QVBoxLayout(self.list_body)
        self.list_layout.setContentsMargins(0, 0, 8, 0)
        self.list_layout.setSpacing(6)
        self.scroll.setWidget(self.list_body)
        layout.addWidget(self.scroll, 1)

        layout.addWidget(self._label("Add students", "editorSection"))
        layout.addWidget(
            self._label(
                "Paste the names, one per line (for example, a column copied "
                "from Google Sheets or Excel). Numbers follow this order.",
                "editorHint",
                wrap=True,
            )
        )
        self.paste = QPlainTextEdit()
        self.paste.setPlaceholderText("Student A\nStudent B\nStudent C")
        self.paste.setFixedHeight(92)
        layout.addWidget(self.paste)
        add_row = QHBoxLayout()
        add = _button("Add", "lbPrimary")
        add.clicked.connect(lambda checked=False: self._add_students())
        add_row.addWidget(add)
        add_row.addStretch(1)
        layout.addLayout(add_row)

        self.message = self._label("", "editorMessage", wrap=True)
        layout.addWidget(self.message)

        bottom = QHBoxLayout()
        self.delete_button = QPushButton("Delete group")
        self.delete_button.setObjectName("dangerButton")
        self.delete_button.setCursor(Qt.PointingHandCursor)
        self.delete_button.setAutoDefault(False)
        self.delete_button.clicked.connect(lambda checked=False: self._delete_group())
        bottom.addWidget(self.delete_button)
        bottom.addStretch(1)
        close = _button("Done", "lbPrimary")
        close.clicked.connect(self.accept)
        bottom.addWidget(close)
        layout.addLayout(bottom)

        self._load()

    # ---------- piezas ----------

    @staticmethod
    def _label(text, name=None, wrap=False):
        label = QLabel(text)
        if name:
            label.setObjectName(name)
        label.setWordWrap(wrap)
        label.setTextFormat(Qt.PlainText)
        return label

    def _say(self, text, kind=""):
        self.message.setText(text)
        self.message.setProperty("kind", kind)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)

    def _group_name(self):
        return next(
            (c.name for c in self.store.classes() if c.id == self.class_id), ""
        )

    # ---------- datos ----------

    def _load(self):
        self.name_edit.setText(self._group_name())
        self.setWindowTitle(f"Edit group  ·  {self._group_name()}")
        students = self.store.students(self.class_id)
        count = len(students)
        self.students_title.setText(
            "Students" if count == 0 else f"Students ({count})"
        )
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not students:
            self.list_layout.addWidget(
                self._label("No students yet. Add some below.", "editorHint")
            )
        for student in students:
            self.list_layout.addWidget(self._row(student))
        self.list_layout.addStretch(1)
        self.delete_button.setEnabled(len(self.store.classes()) > 1)
        self.delete_button.setToolTip(
            "" if self.delete_button.isEnabled() else "You need at least one group."
        )

    def _row(self, student):
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        number = self._label(f"{student.number}.", "editorNumber")
        number.setFixedWidth(34)
        number.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(number)
        edit = QLineEdit(student.name)
        edit.setMaxLength(40)
        edit.editingFinished.connect(
            lambda n=student.number, e=edit, old=student.name: self._rename_student(n, e, old)
        )
        layout.addWidget(edit, 1)
        remove = QPushButton()
        remove.setObjectName("rowIcon")
        remove.setFixedSize(36, 36)
        remove.setCursor(Qt.PointingHandCursor)
        remove.setAutoDefault(False)
        remove.setIcon(icons.icon("trash-2", theme.CREAM, 16))
        remove.setToolTip("Remove student")
        remove.clicked.connect(
            lambda checked=False, n=student.number, name=student.name: self._remove_student(n, name)
        )
        layout.addWidget(remove)
        return row

    # ---------- acciones ----------

    def _rename_group(self):
        try:
            self.store.rename_class(self.class_id, self.name_edit.text())
        except TrackerError as error:
            self._say(str(error), "error")
            self.name_edit.setText(self._group_name())
            return
        self.changed = True
        self.name_edit.setText(self._group_name())
        self.setWindowTitle(f"Edit group  ·  {self._group_name()}")
        self._say("Group renamed.", "ok")

    def _rename_student(self, number, edit, old):
        text = edit.text()
        if text.strip() == old:
            return
        try:
            self.store.rename_student(self.class_id, number, text)
        except TrackerError as error:
            self._say(str(error), "error")
            edit.setText(old)
            return
        self.changed = True
        self._load()
        self._say(f"#{number} renamed.", "ok")

    def _remove_student(self, number, name):
        box = QMessageBox(self)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Remove student")
        box.setText(f"Remove #{number} {name} from the group?")
        box.setInformativeText("Their history is kept.")
        remove = box.addButton("Remove", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not remove:
            return
        try:
            self.store.remove_student(self.class_id, number)
        except TrackerError as error:
            self._say(str(error), "error")
            return
        self.changed = True
        self._load()
        self._say(f"#{number} {name} removed.", "ok")

    def _add_students(self):
        names = self.paste.toPlainText().splitlines()
        try:
            added = self.store.add_students(self.class_id, names)
        except TrackerError as error:
            self._say(str(error), "error")
            return
        if added == 0:
            self._say("Write at least one name.", "error")
            return
        self.paste.clear()
        self.changed = True
        self._load()
        self._say("1 student added." if added == 1 else f"{added} students added.", "ok")
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _delete_group(self):
        name = self._group_name()
        box = QMessageBox(self)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Delete group")
        box.setText(f"Delete the group “{name}”?")
        box.setInformativeText(
            "It disappears from Hey Cam, with its students. "
            "Its history stays in the data file."
        )
        delete = box.addButton("Delete group", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.exec()
        if box.clickedButton() is not delete:
            return
        try:
            self.store.delete_class(self.class_id)
        except TrackerError as error:
            self._say(str(error), "error")
            return
        self.changed = True
        self.deleted = True
        self.accept()
