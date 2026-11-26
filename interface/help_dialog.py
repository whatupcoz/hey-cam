from html import escape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
)

from core.command_processor import command_help

STYLE = """
QDialog#helpDialog { background-color: #FAF6EC; }
QDialog#helpDialog QLabel { color: #12263A; font-size: 13px; }
QScrollArea { border: none; background: transparent; }
"""


def build_help_html(wake_phrase):
    """Texto de la ayuda, armado a partir de la lista blanca de comandos."""
    parts = [
        "<p><b>Cómo hablarle a Hey Cam</b></p>",
        "<p>• Pulsa <b>F8</b> (en cualquier ventana) y di la frase.<br>"
        "• O enciende la activación por voz, di "
        f"<b>«{escape(wake_phrase)}»</b>, espera el pitido y di la frase.</p>",
        "<p>Solo funcionan estas frases, tal cual. Si no te entiende, repítela.</p>",
    ]
    for title, phrases in command_help():
        parts.append(f"<p><b>{escape(title)}</b></p><ul>")
        for phrase in phrases:
            parts.append(f"<li>{escape(phrase)}</li>")
        parts.append("</ul>")
    return "".join(parts)


class HelpDialog(QDialog):
    def __init__(self, parent, wake_phrase):
        super().__init__(parent)
        self.setObjectName("helpDialog")
        self.setWindowTitle("Hey Cam - Comandos de voz")
        self.setStyleSheet(STYLE)
        self.resize(360, 460)

        layout = QVBoxLayout(self)

        label = QLabel(build_help_html(wake_phrase))
        label.setTextFormat(Qt.RichText)
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        label.setMargin(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(label)
        layout.addWidget(scroll, 1)

        close_button = QPushButton("Cerrar")
        close_button.setObjectName("secondaryButton")
        close_button.clicked.connect(self.close)
        layout.addWidget(close_button)