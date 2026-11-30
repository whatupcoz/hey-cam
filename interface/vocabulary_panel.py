from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interface.screens import private_screen
from modules.vocabulary.vocabulary_library import LibraryError

IMAGE_FILTER = "Imágenes (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"

PHASE_TEXT = {
    "idle": "sin palabras",
    "spotlight": "tarjeta grande",
    "ambient": "widget pequeño",
}

ERROR_STYLE = "color: #7A3E00; background-color: #FFE9C7; border-radius: 6px; padding: 8px;"

STYLE = """
QWidget#vocabPanel { background-color: #FAF6EC; }
QLabel { color: #12263A; font-size: 13px; }
QLabel#message {
    background-color: #FFFFFF;
    border: 1px solid #D6CDB6;
    border-radius: 6px;
    padding: 8px;
}
QLabel#section { font-weight: bold; font-size: 14px; }
QLineEdit, QPlainTextEdit, QListWidget {
    background-color: #FFFFFF;
    color: #12263A;
    border: 1px solid #12263A;
    border-radius: 4px;
    padding: 4px;
}
QListWidget::item:selected { background-color: #1F8A8A; color: #FAF6EC; }
QPushButton {
    background-color: #E4DDCB;
    color: #12263A;
    border: none;
    border-radius: 6px;
    padding: 7px 12px;
}
QPushButton:hover { background-color: #D6CDB6; }
QPushButton#primary { background-color: #1F8A8A; color: #FAF6EC; font-weight: bold; }
QPushButton#primary:hover { background-color: #187272; }
"""


def _label_of(entry):
    return entry.word if not entry.meaning else f"{entry.word} — {entry.meaning}"


class VocabularyPanel(QWidget):
    """Panel privado del profesor para el vocabulario: buscar o agregar una
    palabra, manejar la clase de hoy y ver la biblioteca. Se abre en la
    pantalla que no es la del aula."""

    def __init__(self, library, display):
        super().__init__()
        self.library = library
        self.display = display
        self._entries = {}              # id -> entrada de la biblioteca
        self._pending = ("", "")        # palabra y sentido del formulario abierto
        self._image_source = ""         # imagen elegida en el formulario
        self._placed = False

        self.setObjectName("vocabPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Vocabulario (privado)")
        self.setStyleSheet(STYLE)
        self.resize(560, 720)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # ---- mostrar una palabra ----
        root.addWidget(self._section("Mostrar una palabra"))
        lookup = QHBoxLayout()
        self.word_edit = QLineEdit()
        self.word_edit.setPlaceholderText("Palabra, por ejemplo: crowded")
        self.word_edit.returnPressed.connect(self.lookup)
        lookup.addWidget(self.word_edit, 2)
        self.meaning_edit = QLineEdit()
        self.meaning_edit.setPlaceholderText("Sentido (opcional): river")
        self.meaning_edit.returnPressed.connect(self.lookup)
        lookup.addWidget(self.meaning_edit, 2)
        lookup.addWidget(self._button("Mostrar", self.lookup, primary=True))
        root.addLayout(lookup)

        self.message = QLabel("")
        self.message.setObjectName("message")
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.hide()
        root.addWidget(self.message)

        self.form = self._build_form()
        root.addWidget(self.form)

        # ---- la clase de hoy ----
        root.addWidget(self._section("Clase de hoy"))
        self.session_label = QLabel("")
        self.session_label.setTextFormat(Qt.PlainText)
        self.session_label.setWordWrap(True)
        root.addWidget(self.session_label)

        display = self.display
        for buttons in (
            (
                ("◀ Anterior", display.previous),
                ("Siguiente ▶", display.next),
                ("Repetir", display.repeat),
                ("Quitar la actual", display.remove),
            ),
            (
                ("Pausa", display.pause),
                ("Reanudar", display.resume),
                ("Ocultar definiciones", lambda: display.set_compact(True)),
                ("Mostrar definiciones", lambda: display.set_compact(False)),
            ),
            (("Nueva sesión", display.new_session),),
        ):
            row = QHBoxLayout()
            for text, handler in buttons:
                row.addWidget(self._button(text, handler))
            row.addStretch()
            root.addLayout(row)

        # ---- la biblioteca ----
        self.library_section = self._section("")
        root.addWidget(self.library_section)
        self.library_list = QListWidget()
        self.library_list.itemDoubleClicked.connect(
            lambda item: self.show_selected()
        )
        root.addWidget(self.library_list, 1)
        row = QHBoxLayout()
        row.addWidget(self._button("Mostrar la seleccionada", self.show_selected))
        row.addWidget(self._button("Borrar de la biblioteca", self.delete_selected))
        row.addStretch()
        root.addLayout(row)

        self._timer = QTimer(self)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._update_session)

    # ---------- construcción ----------

    def _section(self, text):
        label = QLabel(text)
        label.setObjectName("section")
        return label

    def _button(self, text, handler, primary=False):
        button = QPushButton(text)
        if primary:
            button.setObjectName("primary")
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _build_form(self):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.form_title = self._section("")
        self.form_title.setTextFormat(Qt.PlainText)
        layout.addWidget(self.form_title)

        self.definition_edit = QPlainTextEdit()
        self.definition_edit.setPlaceholderText("Definición sencilla, en inglés")
        self.definition_edit.setFixedHeight(64)
        layout.addWidget(self.definition_edit)

        self.example_edit = QPlainTextEdit()
        self.example_edit.setPlaceholderText("Oración de ejemplo, en inglés")
        self.example_edit.setFixedHeight(52)
        layout.addWidget(self.example_edit)

        image_row = QHBoxLayout()
        image_row.addWidget(self._button("Elegir imagen...", self.choose_image))
        self.image_label = QLabel("Sin imagen")
        self.image_label.setTextFormat(Qt.PlainText)
        image_row.addWidget(self.image_label, 1)
        layout.addLayout(image_row)

        buttons = QHBoxLayout()
        buttons.addWidget(
            self._button("Guardar y mostrar", self.save_form, primary=True)
        )
        buttons.addWidget(self._button("Cancelar", self._hide_form))
        buttons.addStretch()
        layout.addLayout(buttons)

        box.hide()
        return box

    # ---------- mensajes ----------

    def _say(self, text, error=False):
        self.message.setText(text)
        self.message.setStyleSheet(ERROR_STYLE if error else "")
        self.message.setVisible(bool(text))

    # ---------- buscar y mostrar ----------

    def lookup(self):
        word = " ".join(self.word_edit.text().split())
        meaning = " ".join(self.meaning_edit.text().split())
        self._hide_form()
        if not word:
            self._say("Escribe una palabra.", error=True)
            return

        if meaning:
            entry = self.library.get(word, meaning)
            matches = [entry] if entry else []
        else:
            # Sin sentido: primero la entrada "general"; si no hay, las que existan
            exact = self.library.get(word, "")
            matches = [exact] if exact else self.library.find(word)

        if not matches:
            self._open_form(word, meaning)
        elif len(matches) == 1:
            self._show_entry(matches[0])
        else:
            senses = ", ".join(entry.meaning for entry in matches)
            self._say(
                f"«{word}» tiene varios sentidos guardados: {senses}. "
                "Escribe el sentido y pulsa Mostrar."
            )

    def _show_entry(self, entry):
        self.display.add(self.library.to_session_entry(entry))
        self._say(f"Mostrando: {_label_of(entry)}")
        self.word_edit.clear()
        self.meaning_edit.clear()
        self._update_session()

    # ---------- formulario de una palabra nueva ----------

    def _open_form(self, word, meaning):
        self._pending = (word, meaning)
        self._image_source = ""
        self.image_label.setText("Sin imagen")
        self.definition_edit.clear()
        self.example_edit.clear()
        title = f"Palabra nueva: {word}"
        self.form_title.setText(f"{title} ({meaning})" if meaning else title)
        self._say(
            "Todavía no está en la biblioteca. Escribe la definición y el "
            "ejemplo, y elige una imagen."
        )
        self.form.show()
        self.definition_edit.setFocus()

    def _hide_form(self):
        self.form.hide()
        self._pending = ("", "")

    def choose_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Elegir imagen", "", IMAGE_FILTER
        )
        if path:
            self._image_source = path
            self.image_label.setText(Path(path).name)

    def save_form(self):
        word, meaning = self._pending
        if not word:
            return
        definition = " ".join(self.definition_edit.toPlainText().split())
        example = " ".join(self.example_edit.toPlainText().split())
        try:
            image_file, provider, license_info = "", "", ""
            if self._image_source:
                image_file = self.library.import_image(self._image_source, word)
                provider = "local"
                license_info = "Imagen elegida por el profesor"
            entry = self.library.save(
                word,
                meaning,
                definition,
                example,
                image_file=image_file,
                provider=provider,
                license_info=license_info,
            )
        except LibraryError as error:
            self._say(str(error), error=True)
            return
        self._hide_form()
        self._refresh_library()
        self._show_entry(entry)

    # ---------- la biblioteca ----------

    def _refresh_library(self):
        self._entries = {}
        self.library_list.clear()
        entries = sorted(
            self.library.all_entries(),
            key=lambda entry: (entry.word.lower(), entry.meaning.lower()),
        )
        for entry in entries:
            item = QListWidgetItem(_label_of(entry))
            item.setData(Qt.UserRole, entry.id)
            self.library_list.addItem(item)
            self._entries[entry.id] = entry
        self.library_section.setText(
            f"Biblioteca ({len(entries)} palabras guardadas)"
        )

    def _selected_entry(self):
        item = self.library_list.currentItem()
        if item is None:
            return None
        return self._entries.get(item.data(Qt.UserRole))

    def show_selected(self):
        entry = self._selected_entry()
        if entry is None:
            self._say("Elige una palabra de la lista.", error=True)
            return
        self._show_entry(entry)

    def delete_selected(self):
        entry = self._selected_entry()
        if entry is None:
            self._say("Elige una palabra de la lista.", error=True)
            return

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Borrar de la biblioteca")
        box.setText(f"¿Borrar «{_label_of(entry)}» de la biblioteca?")
        box.setInformativeText("Se borra también su imagen. No se puede deshacer.")
        delete_button = box.addButton("Borrar", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not delete_button:
            return

        self.library.delete(entry.id)
        self._refresh_library()
        self._say(f"Se borró «{_label_of(entry)}» de la biblioteca.")

    # ---------- la clase de hoy ----------

    def _update_session(self):
        session = self.display.session
        words = session.words()
        state = [PHASE_TEXT.get(session.phase, session.phase)]
        if session.paused:
            state.append("en pausa")
        if session.compact:
            state.append("sin definiciones")
        listing = " · ".join(words) if words else "todavía no hay palabras"
        self.session_label.setText(
            f"{len(words)} palabras ({', '.join(state)}): {listing}"
        )

    # ---------- mostrar y ocultar ----------

    def show_panel(self):
        self._refresh_library()
        if not self._placed:
            area = private_screen().availableGeometry()
            self.resize(560, min(720, area.height() - 80))
            self.move(
                area.center().x() - self.width() // 2,
                area.center().y() - self.height() // 2,
            )
            self._placed = True
        self.show()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event):
        self._update_session()
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)