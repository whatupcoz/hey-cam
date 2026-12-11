from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.word_categories import CATEGORIES
from interface import icons, theme
from interface.background_task import run_in_background
from interface.dark_widgets import CheckBox
from interface.image_picker import ImagePicker
from interface.leaderboard_page import DIALOG_STYLE, LEADERBOARD_STYLE
from interface.screens import private_screen
from modules.vocabulary.choice import SENSITIVITY_LABELS, valid_sensitivity
from modules.vocabulary.class_words import ClassWordsError
from modules.vocabulary.image_download import DownloadError
from modules.vocabulary.image_search import library_fields
from modules.vocabulary.pixabay_key import KeyStoreError, mask
from modules.vocabulary.pixabay_provider import ImageSearchError
from modules.vocabulary.vocabulary_library import LibraryError

IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)"
PANEL_HEIGHT = 900
ACTIONS_W = 372       # ancho de la tarjeta Class Actions
WORDS_H = 150         # alto de la lista de palabras de hoy

PHASE_TEXT = {
    "idle": "no words yet",
    "spotlight": "big card",
    "ambient": "small widget",
}

STYLE = LEADERBOARD_STYLE + f"""
QWidget#vocabPanel {{ background: transparent; }}
QWidget#vocabContent {{ background: transparent; }}
QFrame#card {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#card QLabel {{ background: transparent; }}
QLabel#cardTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QLabel#section {{ color: {theme.CREAM}; font-size: 15px; font-weight: bold; }}
QLabel#info {{ color: {theme.MUTED}; font-size: 13px; }}
QFrame#card QLabel#chip {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border-radius: 11px; padding: 3px 10px; font-size: 12px;
}}
QLabel#message {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border-radius: 12px; padding: 9px 12px; font-size: 13px;
}}
QLabel#message[error="true"] {{
    color: {theme.GOLD}; background-color: rgba(245, 184, 46, 28);
}}
QFrame#card QLabel#wordRow {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border-radius: 12px; padding: 9px 14px; font-size: 15px; font-weight: bold;
}}
QFrame#card QLabel#wordRowNow {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border: 2px solid {theme.TEAL_BRIGHT};
    border-radius: 12px; padding: 7px 12px; font-size: 15px; font-weight: bold;
}}
QLineEdit, QPlainTextEdit {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 12px; font-size: 15px;
    selection-background-color: {theme.TEAL};
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
QListWidget {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 4px; font-size: 14px; outline: none;
}}
QListWidget::item {{ padding: 7px 10px; border-radius: 8px; }}
QListWidget::item:selected {{ background-color: {theme.TEAL}; color: {theme.CREAM}; }}
QPushButton#tab {{
    background-color: transparent; color: {theme.MUTED};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 7px 16px; font-size: 14px;
}}
QPushButton#tab:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#tab:checked {{
    background-color: {theme.TEAL}; color: {theme.CREAM};
    border-color: {theme.TEAL}; font-weight: bold;
}}
QPushButton#lbPrimary:disabled {{ background-color: #1B5E63; color: {theme.PANEL_OFF}; }}
QPushButton#lbSecondary:disabled {{ color: {theme.PANEL_OFF}; border-color: {theme.PANEL_LINE}; }}
"""


def _card():
    frame = QFrame()
    frame.setObjectName("card")
    frame.setAttribute(Qt.WA_StyledBackground, True)
    return frame


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _icon_label(name, color, size=22):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


def _title_row(icon_name, text):
    row = QHBoxLayout()
    row.setSpacing(10)
    row.addWidget(_icon_label(icon_name, theme.TEAL_BRIGHT))
    title = QLabel(text)
    title.setObjectName("cardTitle")
    row.addWidget(title)
    row.addStretch(1)
    return row, title


def _label_of(entry):
    label = entry.word if not entry.meaning else f"{entry.word} — {entry.meaning}"
    category = getattr(entry, "category", "")
    return f"{label}  [{category}]" if category else label


def _error_text(error):
    """El mensaje para el profesor. Los errores conocidos ya traen un texto
    claro; de cualquier otro no se muestra ningún detalle."""
    if isinstance(error, (ImageSearchError, DownloadError)):
        return str(error)
    return "An unexpected error happened while searching for the image."


class KeySection:
    """La sección de un servicio con clave (Pixabay, Gemini...): su estado, un
    campo para pegarla y los botones para guardarla o borrarla. Solo muestra la
    clave enmascarada."""

    def __init__(self, panel, title, store, empty_text, placeholder):
        self._panel = panel
        self._store = store
        self._empty_text = empty_text

        self.title = panel._section(title)
        self.status = QLabel("")
        self.status.setObjectName("info")
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)

        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit.setPlaceholderText(placeholder)
        self.edit.returnPressed.connect(self.save)

        self.row = QHBoxLayout()
        self.row.setSpacing(8)
        self.row.addWidget(self.edit, 1)
        self.row.addWidget(panel._button("Save key", self.save))
        self.row.addWidget(panel._button("Delete key", self.clear))
        self.update_status()

    def update_status(self):
        source = self._store.source()
        key = self._store.get()
        if source == "file":
            text = f"Key saved on this computer: {mask(key)}"
        elif source == "environment":
            text = f"Using the key from an environment variable: {mask(key)}"
        else:
            text = self._empty_text
        self.status.setText(text)

    def save(self):
        try:
            self._store.save(self.edit.text())
        except KeyStoreError as error:
            self._panel._say(str(error), error=True)
            return
        self.edit.clear()
        self.update_status()
        self._panel._say("Key saved on this computer.")

    def clear(self):
        try:
            self._store.clear()
        except KeyStoreError as error:
            self._panel._say(str(error), error=True)
            return
        self.edit.clear()
        self.update_status()
        self._panel._say("The saved key was deleted.")


class VocabularyPanel(QWidget):
    """Panel privado del profesor para el vocabulario: agregar o mostrar una
    palabra, manejar la clase de hoy, el resumen en PDF y la biblioteca. Vive
    en la pagina Vocabulary Flow, en tres pestañas para que todo quepa.

    Todo lo que sigue es opcional:
        key_store, search, fetch: la búsqueda de imágenes en Pixabay
            search(palabra, sentido) -> lista de Preview
            fetch(candidato) -> (bytes, extensión)
        gemini_key_store: la sección de la clave de Gemini
        flow: el modo automático (una palabra nueva se arma sola); sin él, el
            panel funciona con el formulario de siempre
        voice: las palabras que se pueden pedir por voz (VoiceVocabulary); sin
            ella no aparece la sección de la lista de la clase
    """

    def __init__(
        self,
        library,
        display,
        key_store=None,
        search=None,
        fetch=None,
        flow=None,
        gemini_key_store=None,
        voice=None,
        confirmation=None,
        summary=None,
    ):
        super().__init__()
        self.summary = summary
        self._confirmation = confirmation  # (leer, guardar) de "palabras parecidas"
        self.library = library
        self.display = display
        self.key_store = key_store
        self.gemini_key_store = gemini_key_store
        self.flow = flow
        self.voice = voice
        self._search = search
        self._fetch = fetch
        self._entries = {}              # id -> entrada de la biblioteca
        self._pending = ("", "")        # palabra y sentido del formulario abierto
        self._pending_category = ""     # tipo de la palabra del formulario abierto
        self._image_source = ""         # imagen del computador elegida
        self._pixabay_choice = None     # (bytes, extensión, candidato) de Pixabay
        self._busy = False              # buscando o descargando en el formulario
        self._token = 0                 # para ignorar resultados que llegan tarde
        self._placed = False
        self._session_key = None        # para redibujar la lista solo si cambia
        self.key_sections = []

        self.setObjectName("vocabPanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Vocabulario (privado)")
        self.setStyleSheet(STYLE)
        self.resize(900, PANEL_HEIGHT)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        outer.addLayout(self._build_tabs())
        self.message = QLabel("")
        self.message.setObjectName("message")
        self.message.setTextFormat(Qt.PlainText)
        self.message.setWordWrap(True)
        self.message.hide()
        outer.addWidget(self.message)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        content = QWidget()
        content.setObjectName("vocabContent")
        scroll.setWidget(content)
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 6, 0)
        column.setSpacing(0)
        self.class_view = self._build_class_view()
        self.summary_view = self._build_summary_view()
        self.library_view = self._build_library_view()
        for view in (self.class_view, self.summary_view, self.library_view):
            column.addWidget(view)
        column.addStretch(1)
        outer.addWidget(scroll, 1)
        self.show_tab("class")

        self._timer = QTimer(self)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._update_session)

    # ---------- pestañas ----------

    def _build_tabs(self):
        row = QHBoxLayout()
        row.setSpacing(8)
        self.tabs = {}
        for name, text, icon_name in (
            ("class", "Class", "book-open"),
            ("summary", "Summary PDF", "file-text"),
            ("library", "Library & Settings", "settings"),
        ):
            button = QPushButton(text)
            button.setObjectName("tab")
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setFocusPolicy(Qt.NoFocus)
            button.setIcon(icons.icon(icon_name, theme.CREAM, 18))
            button.clicked.connect(lambda checked=False, n=name: self.show_tab(n))
            row.addWidget(button)
            self.tabs[name] = button
        row.addStretch(1)
        return row

    def show_tab(self, name):
        views = {
            "class": self.class_view,
            "summary": self.summary_view,
            "library": self.library_view,
        }
        for key, view in views.items():
            view.setVisible(key == name)
            self.tabs[key].setChecked(key == name)

    # ---------- construcción ----------

    def _section(self, text):
        label = QLabel(text)
        label.setObjectName("section")
        return label

    def _button(self, text, handler, primary=False):
        button = QPushButton(text)
        button.setObjectName("lbPrimary" if primary else "lbSecondary")
        button.setCursor(Qt.PointingHandCursor)
        button.clicked.connect(lambda checked=False: handler())
        return button

    def _add_key_section(self, layout, title, store, empty_text, placeholder):
        section = KeySection(self, title, store, empty_text, placeholder)
        layout.addWidget(section.title)
        layout.addWidget(section.status)
        layout.addLayout(section.row)
        self.key_sections.append(section)

    def _build_class_view(self):
        view = QWidget()
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addWidget(self._build_add_card())
        middle = QHBoxLayout()
        middle.setSpacing(12)
        middle.addWidget(self._build_today_card(), 1)
        middle.addWidget(self._build_actions_card(), 0, Qt.AlignTop)
        layout.addLayout(middle)
        return view

    def _build_add_card(self):
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)
        title_row, _ = _title_row("plus", "Add a Word")
        column.addLayout(title_row)

        lookup = QHBoxLayout()
        lookup.setSpacing(10)
        self.word_edit = QLineEdit()
        self.word_edit.setPlaceholderText("Word (e.g., crowded)")
        self.word_edit.returnPressed.connect(self.lookup)
        lookup.addWidget(self.word_edit, 3)
        self.meaning_edit = QLineEdit()
        self.meaning_edit.setPlaceholderText("Meaning (optional)")
        self.meaning_edit.returnPressed.connect(self.lookup)
        lookup.addWidget(self.meaning_edit, 3)
        self.category_combo = QComboBox()
        self.category_combo.addItem("Type (optional)", "")
        for name in CATEGORIES:
            self.category_combo.addItem(name, name)
        lookup.addWidget(self.category_combo, 2)
        display_button = self._button("Display", self.lookup, primary=True)
        display_button.setIcon(icons.icon("plus", theme.CREAM, 18))
        lookup.addWidget(display_button)
        column.addLayout(lookup)

        self.auto_check = CheckBox(
            "Automatic mode: build image, definition and example automatically"
        )
        self.auto_check.setChecked(True)
        self.auto_check.setVisible(self.flow is not None)
        column.addWidget(self.auto_check)

        self.form = self._build_form()
        column.addWidget(self.form)
        return card

    def _build_form(self):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.form_title = self._section("")
        self.form_title.setTextFormat(Qt.PlainText)
        layout.addWidget(self.form_title)

        self.definition_edit = QPlainTextEdit()
        self.definition_edit.setPlaceholderText("Simple definition, in English")
        self.definition_edit.setFixedHeight(64)
        layout.addWidget(self.definition_edit)

        self.example_edit = QPlainTextEdit()
        self.example_edit.setPlaceholderText("Example sentence, in English")
        self.example_edit.setFixedHeight(52)
        layout.addWidget(self.example_edit)

        image_row = QHBoxLayout()
        image_row.setSpacing(8)
        self.pixabay_button = self._button("Search Pixabay", self.search_images)
        self.pixabay_button.setVisible(
            self._search is not None and self._fetch is not None
        )
        image_row.addWidget(self.pixabay_button)
        image_row.addWidget(self._button("Choose image...", self.choose_image))
        self.image_label = QLabel("No image")
        self.image_label.setObjectName("info")
        self.image_label.setTextFormat(Qt.PlainText)
        image_row.addWidget(self.image_label, 1)
        layout.addLayout(image_row)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addWidget(
            self._button("Save and Display", self.save_form, primary=True)
        )
        buttons.addWidget(self._button("Cancel", self._hide_form))
        buttons.addStretch()
        layout.addLayout(buttons)

        box.hide()
        return box

    def _build_today_card(self):
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)
        head, _ = _title_row("layers", "Today's Class")
        self.count_chip = QLabel("0 words")
        self.count_chip.setObjectName("chip")
        head.addWidget(self.count_chip)
        column.addLayout(head)

        self.words_scroll = QScrollArea()
        self.words_scroll.setWidgetResizable(True)
        self.words_scroll.setFrameShape(QFrame.NoFrame)
        self.words_scroll.setFixedHeight(WORDS_H)
        self.words_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.words_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        holder = QWidget()
        self.words_box = QVBoxLayout(holder)
        self.words_box.setContentsMargins(0, 0, 4, 0)
        self.words_box.setSpacing(6)
        self.words_box.addStretch(1)
        self.words_scroll.setWidget(holder)
        column.addWidget(self.words_scroll)

        self.session_label = QLabel("")
        self.session_label.setObjectName("info")
        self.session_label.setTextFormat(Qt.PlainText)
        self.session_label.setWordWrap(True)
        column.addWidget(self.session_label)
        return card

    def _build_actions_card(self):
        card = _card()
        card.setFixedWidth(ACTIONS_W)
        column = QVBoxLayout(card)
        column.setContentsMargins(14, 14, 14, 14)
        column.setSpacing(8)
        head, _ = _title_row("settings", "Class Actions")
        column.addLayout(head)

        display = self.display
        remove = self.remove_word if self.flow is not None else display.remove
        actions = [
            [
                ("Previous", "arrow-left", display.previous, "Go to the previous word"),
                ("Next", "arrow-right", display.next, "Go to the next word"),
                ("Repeat", "rotate-ccw", display.repeat, "Repeat the current word"),
            ],
            [
                ("Pause", "pause", display.pause, "Pause the automatic rotation"),
                ("Resume", "play", display.resume, "Resume the automatic rotation"),
                (
                    "Image", "image",
                    self.change_image if self.flow is not None else None,
                    "Change the image of the current word",
                ),
            ],
            [
                ("Hide defs", "eye-off", lambda: display.set_compact(True),
                 "Hide definitions on the cards"),
                ("Show defs", "eye", lambda: display.set_compact(False),
                 "Show definitions on the cards"),
                ("Remove", "trash-2", remove, "Remove the current word from today's class"),
            ],
            [
                ("Show list", "list", display.show_word_list,
                 "Show the vocabulary list to the students"),
                ("Hide list", "x", display.hide_word_list,
                 "Hide the vocabulary list"),
                ("New session", "refresh-cw", display.new_session,
                 "Start a new session (clears today's words)"),
            ],
        ]
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for row, line in enumerate(actions):
            for col, (text, icon_name, handler, tip) in enumerate(line):
                if handler is None:
                    continue
                button = QPushButton(text)
                button.setObjectName("lbSecondary")
                button.setToolTip(tip)
                button.setCursor(Qt.PointingHandCursor)
                button.setIcon(icons.icon(icon_name, theme.CREAM, 15))
                button.setStyleSheet("padding: 9px 4px; font-size: 13px;")
                button.clicked.connect(lambda checked=False, h=handler: h())
                grid.addWidget(button, row, col)
        column.addLayout(grid)
        return card

    def _build_summary_view(self):
        view = QWidget()
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)
        head, _ = _title_row("file-text", "Q10 Summary (PDF)")
        column.addLayout(head)
        if self.summary is not None:
            column.addWidget(self.summary)
        else:
            note = QLabel("The summary is not available.")
            note.setObjectName("info")
            column.addWidget(note)
        layout.addWidget(card)
        return view

    def _build_library_view(self):
        view = QWidget()
        layout = QVBoxLayout(view)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        # ---- la biblioteca ----
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)
        head, self.library_section = _title_row("book-open", "Library")
        column.addLayout(head)
        self.library_list = QListWidget()
        self.library_list.setFixedHeight(190)
        self.library_list.itemDoubleClicked.connect(lambda item: self.show_selected())
        column.addWidget(self.library_list)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(self._button("Display selected", self.show_selected, primary=True))
        row.addWidget(self._button("Delete from library", self.delete_selected))
        row.addStretch()
        column.addLayout(row)
        layout.addWidget(card)

        # ---- las palabras para pedir por voz ----
        if self.voice is not None:
            card = _card()
            column = QVBoxLayout(card)
            column.setContentsMargins(16, 14, 16, 14)
            column.setSpacing(8)
            head, _ = _title_row("audio-lines", "Class words (voice)")
            column.addLayout(head)
            hint = QLabel(
                "Paste the class words, one per line, so you can ask for any of "
                "them by voice (the library words work too). Phrases are fine, "
                "and a type can go first: “phrasal verb: pick up”. Types: "
                + ", ".join(CATEGORIES)
                + "."
            )
            hint.setObjectName("info")
            hint.setWordWrap(True)
            column.addWidget(hint)
            self.class_words_edit = QPlainTextEdit()
            self.class_words_edit.setPlaceholderText(
                "harbor\nphrasal verb: pick up\nadjective: crowded"
            )
            self.class_words_edit.setFixedHeight(90)
            self.class_words_edit.setPlainText(self.voice.load_class_text())
            column.addWidget(self.class_words_edit)
            row = QHBoxLayout()
            row.addWidget(self._button("Save list", self.save_class_words, primary=True))
            row.addStretch()
            column.addLayout(row)
            self.voice_label = QLabel("")
            self.voice_label.setObjectName("info")
            self.voice_label.setTextFormat(Qt.PlainText)
            self.voice_label.setWordWrap(True)
            column.addWidget(self.voice_label)
            layout.addWidget(card)

        # ---- palabras parecidas ----
        if self._confirmation is not None:
            read_value, write_value = self._confirmation
            card = _card()
            column = QVBoxLayout(card)
            column.setContentsMargins(16, 14, 16, 14)
            column.setSpacing(8)
            head, _ = _title_row("message-circle-more", "Similar words")
            column.addLayout(head)
            hint = QLabel(
                "When the recognizer is unsure (it heard a different word, like "
                "wake / work) or the word looks like another one, numbered "
                "options appear on screen and you choose with “option one”, "
                "“option two”..."
            )
            hint.setObjectName("info")
            hint.setWordWrap(True)
            column.addWidget(hint)
            self.confirm_combo = QComboBox()
            for value, text in SENSITIVITY_LABELS:
                self.confirm_combo.addItem(text, value)
            position = self.confirm_combo.findData(valid_sensitivity(read_value()))
            self.confirm_combo.setCurrentIndex(max(0, position))
            self.confirm_combo.currentIndexChanged.connect(
                lambda _index: write_value(self.confirm_combo.currentData())
            )
            column.addWidget(self.confirm_combo)
            layout.addWidget(card)

        # ---- las claves ----
        if self.key_store is not None or self.gemini_key_store is not None:
            card = _card()
            column = QVBoxLayout(card)
            column.setContentsMargins(16, 14, 16, 14)
            column.setSpacing(8)
            head, _ = _title_row("lock", "API keys")
            column.addLayout(head)
            if self.key_store is not None:
                self._add_key_section(
                    column,
                    "Pixabay key (images)",
                    self.key_store,
                    "No key yet: images cannot be searched without it.",
                    "Paste your Pixabay key here",
                )
            if self.gemini_key_store is not None:
                self._add_key_section(
                    column,
                    "Gemini key (definitions and examples)",
                    self.gemini_key_store,
                    "No key yet: definitions cannot be built automatically without it.",
                    "Paste your Gemini key here",
                )
            layout.addWidget(card)
        return view

    # ---------- mensajes ----------

    def _say(self, text, error=False):
        self.message.setText(text)
        self.message.setProperty("error", bool(error))
        _repolish(self.message)
        self.message.setVisible(bool(text))

    def report(self, text, error=False):
        """Aviso de algo que terminó más tarde (por ejemplo, una palabra que se
        armó sola). También pone al día la lista de la biblioteca, por si se
        guardó o se borró algo."""
        self._say(text, error)
        self._refresh_library()

    # ---------- modo automático ----------

    def change_image(self):
        if self.flow is not None:
            self._say(self.flow.change_image())

    def remove_word(self):
        if self.flow is not None:
            self._say(self.flow.remove_word())
            self._refresh_library()

    # ---------- buscar y mostrar ----------

    def lookup(self):
        word = " ".join(self.word_edit.text().split())
        meaning = " ".join(self.meaning_edit.text().split())
        category = self.category_combo.currentData() or ""
        self._hide_form()
        if not word:
            self._say("Type a word first.", error=True)
            return

        if meaning:
            entry = self.library.get(word, meaning)
            matches = [entry] if entry else []
        else:
            # Sin sentido: primero la entrada "general"; si no hay, las que existan
            exact = self.library.get(word, "")
            matches = [exact] if exact else self.library.find(word)

        if not matches:
            if self.flow is not None and self.auto_check.isChecked():
                self._say(self.flow.show_word(word, meaning, category))
                if self.flow.busy:  # empezó a armarse: se vacían los campos
                    self.word_edit.clear()
                    self.meaning_edit.clear()
                    self.category_combo.setCurrentIndex(0)
            else:
                self._open_form(word, meaning, category)
        elif len(matches) == 1:
            self._show_entry(matches[0])
        else:
            senses = ", ".join(entry.meaning for entry in matches)
            self._say(
                f"“{word}” has several saved meanings: {senses}. "
                "Type the meaning and press Display."
            )

    def _show_entry(self, entry):
        # update, no add: si la palabra ya estaba en la clase de hoy con la
        # imagen o la definicion de antes, se cambia por la de la biblioteca
        self.display.update(self.library.to_session_entry(entry))
        self._say(f"Showing: {_label_of(entry)}")
        self.word_edit.clear()
        self.meaning_edit.clear()
        self.category_combo.setCurrentIndex(0)
        self._update_session()

    # ---------- formulario de una palabra nueva ----------

    def _open_form(self, word, meaning, category=""):
        self._pending = (word, meaning)
        self._pending_category = category
        self._image_source = ""
        self._pixabay_choice = None
        self.image_label.setText("No image")
        self.definition_edit.clear()
        self.example_edit.clear()
        title = f"New word: {word}"
        self.form_title.setText(f"{title} ({meaning})" if meaning else title)
        self._say(
            "Not in the library yet. Write the definition and the "
            "example, and choose an image."
        )
        self.form.show()
        self.definition_edit.setFocus()

    def _hide_form(self):
        self.form.hide()
        self._pending = ("", "")
        self._pending_category = ""
        self._pixabay_choice = None
        # Lo que esté buscándose o descargándose ya no importa
        self._token += 1
        self._finish_busy()

    def _finish_busy(self):
        self._busy = False
        self.pixabay_button.setEnabled(True)

    def choose_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose image", "", IMAGE_FILTER
        )
        if path:
            self._image_source = path
            self._pixabay_choice = None
            self.image_label.setText(Path(path).name)

    # ---------- buscar la imagen en Pixabay (formulario manual) ----------

    def search_images(self):
        word, meaning = self._pending
        if not word or self._busy or self._search is None or self._fetch is None:
            return
        self._busy = True
        self._token += 1
        token = self._token
        self.pixabay_button.setEnabled(False)
        self._say(f"Searching images for “{word}”...")
        search = self._search
        run_in_background(
            lambda: search(word, meaning),
            lambda result, error: self._on_search_done(token, word, result, error),
        )

    def _on_search_done(self, token, word, result, error):
        if token != self._token:
            return  # se canceló el formulario o se empezó otra cosa
        self._finish_busy()
        if error is not None:
            self._say(_error_text(error), error=True)
            return
        if not result:
            self._say(
                f"No images found for “{word}”. Try another word or "
                "choose an image from your computer."
            )
            return

        picker = ImagePicker(self, result, word)
        accepted = picker.exec() == QDialog.DialogCode.Accepted
        candidate = picker.selected_candidate() if accepted else None
        if candidate is None:
            self._say("No image was chosen.")
            return
        self._download(candidate)

    def _download(self, candidate):
        self._busy = True
        self._token += 1
        token = self._token
        self.pixabay_button.setEnabled(False)
        self._say("Downloading the image...")
        fetch = self._fetch
        run_in_background(
            lambda: fetch(candidate),
            lambda result, error: self._on_download_done(
                token, candidate, result, error
            ),
        )

    def _on_download_done(self, token, candidate, result, error):
        if token != self._token:
            return
        self._finish_busy()
        if error is not None:
            self._say(_error_text(error), error=True)
            return
        data, extension = result
        self._pixabay_choice = (data, extension, candidate)
        self._image_source = ""
        author = candidate.author
        self.image_label.setText(
            f"Pixabay · photo by {author}" if author else "Pixabay"
        )
        self._say(
            "Image ready. Check the definition and the example, then press "
            "Save and Display."
        )

    # ---------- guardar la palabra nueva (formulario manual) ----------

    def save_form(self):
        word, meaning = self._pending
        if not word:
            return
        if self._busy:
            self._say("Wait for the search or download to finish.", error=True)
            return
        definition = " ".join(self.definition_edit.toPlainText().split())
        example = " ".join(self.example_edit.toPlainText().split())
        try:
            image_file, fields = "", {}
            if self._pixabay_choice is not None:
                data, extension, candidate = self._pixabay_choice
                image_file = self.library.import_image_data(data, extension, word)
                fields = library_fields(candidate)
            elif self._image_source:
                image_file = self.library.import_image(self._image_source, word)
                fields = {
                    "provider": "local",
                    "license_info": "Imagen elegida por el profesor",
                }
            entry = self.library.save(
                word, meaning, definition, example, image_file=image_file,
                category=self._pending_category or None, **fields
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
            f"Library ({len(entries)} saved words)"
        )
        self.refresh_voice()  # las palabras de la biblioteca también se piden por voz

    def _selected_entry(self):
        item = self.library_list.currentItem()
        if item is None:
            return None
        return self._entries.get(item.data(Qt.UserRole))

    def show_selected(self):
        entry = self._selected_entry()
        if entry is None:
            self._say("Choose a word from the list.", error=True)
            return
        self._show_entry(entry)

    def delete_selected(self):
        entry = self._selected_entry()
        if entry is None:
            self._say("Choose a word from the list.", error=True)
            return

        box = QMessageBox(self)
        box.setStyleSheet(DIALOG_STYLE)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Delete from library")
        box.setText(f"Delete “{_label_of(entry)}” from the library?")
        box.setInformativeText("Its image is deleted too. This cannot be undone.")
        delete_button = box.addButton("Delete", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is not delete_button:
            return

        self.library.delete(entry.id)
        self._refresh_library()
        self._say(f"Deleted “{_label_of(entry)}” from the library.")

    # ---------- las palabras para pedir por voz ----------

    def save_class_words(self):
        if self.voice is None:
            return
        try:
            summary = self.voice.save_class_text(self.class_words_edit.toPlainText())
        except ClassWordsError as error:
            self._say(str(error), error=True)
            return
        self.voice_label.setText(summary)
        self._say("Class list saved.")

    def refresh_voice(self):
        """Vuelve a calcular qué palabras se pueden pedir por voz y muestra el
        resumen."""
        if self.voice is not None:
            self.voice_label.setText(self.voice.refresh())

    # ---------- la clase de hoy ----------

    def _update_session(self, force=False):
        session = self.display.session
        words = list(session.words())
        state = [PHASE_TEXT.get(session.phase, session.phase)]
        if session.paused:
            state.append("paused")
        if session.compact:
            state.append("definitions hidden")
        key = (tuple(words), tuple(state))
        if key == self._session_key and not force:
            return
        self._session_key = key
        self.count_chip.setText("1 word" if len(words) == 1 else f"{len(words)} words")
        self.session_label.setText(" · ".join(state).capitalize())

        # Una fila por palabra (la ultima agregada va resaltada)
        while self.words_box.count() > 1:
            item = self.words_box.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        if not words:
            empty = QLabel("No words yet. Add one above.")
            empty.setObjectName("info")
            self.words_box.insertWidget(0, empty)
            return
        for position, word in enumerate(words):
            row = QLabel(word)
            row.setObjectName("wordRowNow" if position == len(words) - 1 else "wordRow")
            row.setTextFormat(Qt.PlainText)
            self.words_box.insertWidget(position, row)

    # ---------- mostrar y ocultar ----------

    def show_panel(self):
        self._refresh_library()
        for section in self.key_sections:
            section.update_status()
        if self.parent() is not None:  # dentro del panel del profesor
            return
        self.setStyleSheet(STYLE + f"QWidget#vocabPanel {{ background-color: {theme.NAVY}; }}")
        if not self._placed:
            area = private_screen().availableGeometry()
            self.resize(900, min(PANEL_HEIGHT, area.height() - 80))
            self.move(
                area.center().x() - self.width() // 2,
                area.center().y() - self.height() // 2,
            )
            self._placed = True
        self.show()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event):
        self._update_session(force=True)
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)
