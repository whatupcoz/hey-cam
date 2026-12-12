"""Cuadro de fin de clase: ofrece enviar al correo del docente el resumen de
vocabulario (PDF) y el reporte de observaciones (EXPLORATORIO).

Solo presenta. Aparece en la pantalla del profesor SIN robar el foco (el
Reward time puede estar empezando en la pantalla del aula). No muestra
nombres de estudiantes: solo cuantas palabras y cuantas notas hubo.
Avisa con on_prepare(vocabulario, notas).
"""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from interface import theme
from interface.dark_widgets import CheckBox
from interface.screens import private_screen

STYLE = f"""
QDialog {{ background-color: {theme.NAVY}; }}
QLabel#endTitle {{ color: {theme.CREAM}; font-size: 22px; font-weight: bold; }}
QLabel#endText {{ color: {theme.MUTED}; font-size: 14px; }}
QPushButton#endPrimary {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; border: none;
    border-radius: 12px; padding: 10px 18px; font-size: 15px; font-weight: bold;
}}
QPushButton#endPrimary:hover {{ background-color: {theme.TEAL_HOVER}; }}
QPushButton#endPrimary:disabled {{ background-color: {theme.TEAL_DISABLED}; }}
QPushButton#endSecondary {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 9px 18px; font-size: 15px;
}}
QPushButton#endSecondary:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
"""


def _count(number, one, many):
    return f"{number} {one if number == 1 else many}"


class ClassEndDialog(QDialog):
    def __init__(self, word_count, note_count, parent=None):
        super().__init__(parent)
        self.on_prepare = None   # funcion(vocabulario, notas)
        self.setWindowTitle("Hey Cam - Class finished")
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        # Cerrar este cuadro nunca debe cerrar la aplicacion
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setStyleSheet(STYLE)
        self.setMinimumWidth(440)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        title = QLabel("Class finished")
        title.setObjectName("endTitle")
        layout.addWidget(title)
        text = QLabel("Your summaries are saved. Send them to your email?")
        text.setObjectName("endText")
        text.setWordWrap(True)
        layout.addWidget(text)

        self.vocab = CheckBox(
            "Vocabulary summary (PDF) \u00b7 " + _count(word_count, "word", "words")
        )
        self.vocab.setChecked(word_count > 0)
        self.vocab.setEnabled(word_count > 0)
        layout.addWidget(self.vocab)

        self.notes = CheckBox(
            "Observation notes \u00b7 " + _count(note_count, "note", "notes")
        )
        self.notes.setChecked(note_count > 0)
        self.notes.setEnabled(note_count > 0)
        layout.addWidget(self.notes)

        hint = QLabel(
            "The email opens in your browser; drag the files from the folder "
            "that opens."
        )
        hint.setObjectName("endText")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        later = QPushButton("Later")
        later.setObjectName("endSecondary")
        later.setCursor(Qt.PointingHandCursor)
        later.clicked.connect(self.close)
        buttons.addWidget(later)
        self.prepare = QPushButton("Prepare email")
        self.prepare.setObjectName("endPrimary")
        self.prepare.setCursor(Qt.PointingHandCursor)
        self.prepare.clicked.connect(self._prepare)
        buttons.addWidget(self.prepare)
        layout.addLayout(buttons)

        self.vocab.toggled.connect(self._refresh)
        self.notes.toggled.connect(self._refresh)
        self._refresh()

    def _refresh(self, *_):
        self.prepare.setEnabled(self.vocab.isChecked() or self.notes.isChecked())

    def _prepare(self):
        vocab, notes = self.vocab.isChecked(), self.notes.isChecked()
        self.close()
        if self.on_prepare is not None:
            self.on_prepare(vocab, notes)

    def present(self):
        """Lo muestra centrado en la pantalla del profesor, sin quitar el foco."""
        self.adjustSize()
        area = private_screen().availableGeometry()
        self.move(
            area.x() + (area.width() - self.width()) // 2,
            area.y() + (area.height() - self.height()) // 2,
        )
        self.show()