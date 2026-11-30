from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
)

from modules.vocabulary.pixabay_provider import CREDIT_TEXT

STYLE = """
QDialog { background-color: #FAF6EC; }
QLabel { color: #12263A; font-size: 13px; }
QLabel#credit { color: #5C6B7A; font-size: 12px; }
QLabel#details { background-color: #FFFFFF; border: 1px solid #D6CDB6;
                 border-radius: 6px; padding: 8px; }
QListWidget { background-color: #FFFFFF; border: 1px solid #12263A;
              border-radius: 4px; color: #12263A; }
QListWidget::item:selected { background-color: #1F8A8A; color: #FAF6EC; }
QPushButton { background-color: #E4DDCB; color: #12263A; border: none;
              border-radius: 6px; padding: 7px 12px; }
QPushButton:hover { background-color: #D6CDB6; }
QPushButton:disabled { color: #9A9484; }
QPushButton#primary { background-color: #1F8A8A; color: #FAF6EC; font-weight: bold; }
QPushButton#primary:hover { background-color: #187272; }
QPushButton#primary:disabled { background-color: #8FB9B9; }
"""

THUMB_SIZE = 150


class ImagePicker(QDialog):
    """Ventana para elegir una de las imágenes encontradas. Se abre sobre el
    panel privado del profesor: los estudiantes no ven los candidatos.

    previews: lista de Preview (candidato y bytes de su miniatura).
    """

    def __init__(self, parent, previews, word):
        super().__init__(parent)
        self._previews = list(previews)
        self.setWindowTitle(f"Elegir imagen para «{word}»")
        self.setStyleSheet(STYLE)
        self.resize(580, 470)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        layout.addWidget(
            QLabel("Elige una imagen (doble clic para usarla directamente).")
        )

        self.list = QListWidget()
        self.list.setViewMode(QListView.ViewMode.IconMode)
        self.list.setResizeMode(QListView.ResizeMode.Adjust)
        self.list.setMovement(QListView.Movement.Static)
        self.list.setIconSize(QSize(THUMB_SIZE, THUMB_SIZE))
        self.list.setSpacing(10)
        self.list.setUniformItemSizes(True)
        self.list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        layout.addWidget(self.list, 1)

        self.details = QLabel("")
        self.details.setObjectName("details")
        self.details.setTextFormat(Qt.PlainText)
        self.details.setWordWrap(True)
        layout.addWidget(self.details)

        footer = QHBoxLayout()
        credit = QLabel(CREDIT_TEXT)
        credit.setObjectName("credit")
        footer.addWidget(credit)
        footer.addStretch()
        self.use_button = QPushButton("Usar esta imagen")
        self.use_button.setObjectName("primary")
        self.use_button.setEnabled(False)
        self.use_button.clicked.connect(lambda checked=False: self.accept())
        footer.addWidget(self.use_button)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(lambda checked=False: self.reject())
        footer.addWidget(cancel)
        layout.addLayout(footer)

        self._fill()
        self.list.itemSelectionChanged.connect(self._on_selection)
        self.list.itemDoubleClicked.connect(lambda item: self.accept())

    def _fill(self):
        shown = 0
        for index, preview in enumerate(self._previews):
            pixmap = QPixmap()
            if not pixmap.loadFromData(preview.data):
                continue  # una miniatura dañada se salta
            author = preview.candidate.author
            item = QListWidgetItem(QIcon(pixmap), f"de {author}" if author else "")
            item.setData(Qt.UserRole, index)
            item.setSizeHint(QSize(THUMB_SIZE + 24, THUMB_SIZE + 40))
            self.list.addItem(item)
            shown += 1
        if shown == 0:
            self.details.setText("No se pudieron mostrar las imágenes.")

    def selected_candidate(self):
        """El candidato elegido, o None si no se eligió ninguno."""
        item = self.list.currentItem()
        if item is None:
            return None
        return self._previews[item.data(Qt.UserRole)].candidate

    def _on_selection(self):
        candidate = self.selected_candidate()
        self.use_button.setEnabled(candidate is not None)
        if candidate is None:
            return
        text = f"Foto de {candidate.author}" if candidate.author else "Foto"
        if candidate.tags:
            text += f"  ·  {candidate.tags}"
        self.details.setText(text)