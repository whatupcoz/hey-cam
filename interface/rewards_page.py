"""Pagina Rewards del panel del profesor: los premios del Reward time.

El docente agrega premios (imagen, nombre y precio en tickets), los edita o
borra, y con UN clic elige el premio del proximo Reward time. Solo la ve el
docente; el texto es en espanol. La logica vive en core.rewards y en
TrackerStore; aqui solo hay pantalla.
"""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from core.rewards import (
    IMAGE_EXTENSIONS,
    MAX_NAME_LENGTH,
    MAX_PRICE,
    MIN_PRICE,
    RewardError,
    default_images_folder,
    image_path,
    import_image,
    price_text,
    remove_image,
)
from core.tracker_store import TrackerError
from interface import theme

THUMB = 56
PREVIEW = (170, 120)

STYLE = f"""
QWidget#rewardsPage {{ background-color: {theme.CREAM}; border-radius: 18px; }}
QLabel {{ color: {theme.NAVY}; font-size: 13px; }}
QLabel#section {{ font-size: 14px; font-weight: bold; }}
QLabel#hint {{ color: {theme.NAVY_HOVER}; }}
QLabel#preview {{
    background-color: #FFFFFF; border: 1px solid {theme.BEIGE_HOVER};
    border-radius: 8px; color: {theme.NAVY_HOVER};
}}
QLineEdit, QSpinBox {{
    background-color: #FFFFFF; color: {theme.NAVY};
    border: 1px solid {theme.NAVY}; border-radius: 4px; padding: 3px;
}}
QListWidget {{
    background-color: #FFFFFF; color: {theme.NAVY};
    border: 1px solid {theme.NAVY}; border-radius: 6px; font-size: 14px;
}}
QListWidget::item {{ padding: 4px; }}
QListWidget::item:selected {{ background-color: {theme.TEAL}; color: {theme.CREAM}; }}
QPushButton {{
    background-color: {theme.BEIGE}; color: {theme.NAVY}; border: none;
    border-radius: 6px; padding: 7px 12px;
}}
QPushButton:hover {{ background-color: {theme.BEIGE_HOVER}; }}
QPushButton:disabled {{ color: #9A9484; }}
QPushButton#primary {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; font-weight: bold;
}}
QPushButton#primary:hover {{ background-color: {theme.TEAL_HOVER}; }}
QPushButton#primary:disabled {{ background-color: {theme.TEAL_DISABLED}; }}
"""

NEXT_MARK = "★ "


def _label(text, name=None, wrap=False):
    label = QLabel(text)
    if name:
        label.setObjectName(name)
    if wrap:
        label.setWordWrap(True)
    return label


class RewardsPage(QWidget):
    def __init__(self, store, images_folder=None):
        super().__init__()
        self.store = store
        self.images_folder = images_folder or default_images_folder()
        self._editing = None      # id del premio que se edita; None = uno nuevo
        self._new_image = None    # imagen recien elegida, aun sin guardar (nombre ya copiado)
        self._clear_image = False  # el docente quito la imagen
        self._rewards = []

        self.setObjectName("rewardsPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        layout.addWidget(_label("Premios del Reward time", "section"))
        layout.addWidget(_label(
            "Agrega tus premios una vez y úsalos cuando quieras. Antes de la "
            "clase de Reward time, elige el premio de ese día con un clic: "
            "selecciónalo y pulsa «Usar como próximo premio».",
            "hint", wrap=True,
        ))

        self.list = QListWidget()
        self.list.setIconSize(QSize(THUMB, THUMB))
        self.list.setMinimumHeight(190)
        self.list.currentRowChanged.connect(self._on_row)
        self.list.itemDoubleClicked.connect(lambda item: self._use_as_next())
        layout.addWidget(self.list, 1)

        self.next_label = _label("", "hint", wrap=True)
        layout.addWidget(self.next_label)

        list_buttons = QHBoxLayout()
        self.next_button = QPushButton("Usar como próximo premio")
        self.next_button.setObjectName("primary")
        self.next_button.clicked.connect(lambda checked=False: self._use_as_next())
        list_buttons.addWidget(self.next_button)
        self.delete_button = QPushButton("Borrar premio")
        self.delete_button.clicked.connect(lambda checked=False: self._delete())
        list_buttons.addWidget(self.delete_button)
        list_buttons.addStretch()
        layout.addLayout(list_buttons)

        self.form_title = _label("", "section")
        layout.addWidget(self.form_title)

        form = QHBoxLayout()
        form.setSpacing(12)
        self.preview = QLabel("Sin imagen")
        self.preview.setObjectName("preview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setFixedSize(*PREVIEW)
        form.addWidget(self.preview)

        fields = QVBoxLayout()
        fields.setSpacing(6)
        fields.addWidget(_label("Nombre"))
        self.name_edit = QLineEdit()
        self.name_edit.setMaxLength(MAX_NAME_LENGTH)
        self.name_edit.setPlaceholderText("Por ejemplo: Chocolatina")
        fields.addWidget(self.name_edit)
        price_row = QHBoxLayout()
        price_row.addWidget(_label("Precio en tickets"))
        self.price_spin = QSpinBox()
        self.price_spin.setRange(MIN_PRICE, MAX_PRICE)
        self.price_spin.setValue(10)
        price_row.addWidget(self.price_spin)
        price_row.addStretch()
        fields.addLayout(price_row)
        image_row = QHBoxLayout()
        self.image_button = QPushButton("Elegir imagen...")
        self.image_button.clicked.connect(lambda checked=False: self._choose_image())
        image_row.addWidget(self.image_button)
        self.remove_image_button = QPushButton("Quitar imagen")
        self.remove_image_button.clicked.connect(
            lambda checked=False: self._remove_image()
        )
        image_row.addWidget(self.remove_image_button)
        image_row.addStretch()
        fields.addLayout(image_row)
        form.addLayout(fields, 1)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Guardar premio")
        self.save_button.setObjectName("primary")
        self.save_button.clicked.connect(lambda checked=False: self._save())
        buttons.addWidget(self.save_button)
        self.new_button = QPushButton("Premio nuevo")
        self.new_button.clicked.connect(lambda checked=False: self._start_new())
        buttons.addWidget(self.new_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.status_label = _label("", "hint", wrap=True)
        layout.addWidget(self.status_label)

        self.reload()

    # ---------- lista ----------

    def reload(self, select=None):
        """Lee otra vez los premios. 'select' = id que debe quedar seleccionado."""
        try:
            self._rewards = self.store.rewards()
            next_id = self.store.next_reward_id()
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self.list.blockSignals(True)
        self.list.clear()
        for reward in self._rewards:
            mark = NEXT_MARK if reward.id == next_id else ""
            item = QListWidgetItem(
                f"{mark}{reward.name}  ·  {price_text(reward.price)}"
            )
            item.setData(Qt.UserRole, reward.id)
            item.setIcon(self._thumb(reward.image))
            self.list.addItem(item)
        self.list.blockSignals(False)
        if select is not None:
            for row, reward in enumerate(self._rewards):
                if reward.id == select:
                    self.list.setCurrentRow(row)
                    break
        if self.list.currentRow() < 0:
            self._start_new()
        else:
            self._on_row(self.list.currentRow())
        self._update_next_label(next_id)

    def _thumb(self, name):
        path = image_path(self.images_folder, name)
        if path is None:
            return QIcon()
        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return QIcon()
        return QIcon(pixmap.scaled(
            THUMB, THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation
        ))

    def _update_next_label(self, next_id):
        chosen = next((r for r in self._rewards if r.id == next_id), None)
        if chosen is None:
            self.next_label.setText("Todavía no elegiste el premio del próximo Reward time.")
        else:
            self.next_label.setText(
                f"Próximo premio: {chosen.name} ({price_text(chosen.price)})"
            )
        has_selection = self.list.currentRow() >= 0
        self.next_button.setEnabled(has_selection)
        self.delete_button.setEnabled(has_selection)

    def _selected(self):
        row = self.list.currentRow()
        if 0 <= row < len(self._rewards):
            return self._rewards[row]
        return None

    def _on_row(self, row):
        reward = self._selected()
        if reward is None:
            return
        self._editing = reward.id
        self._new_image = None
        self._clear_image = False
        self.form_title.setText("Editar premio")
        self.name_edit.setText(reward.name)
        self.price_spin.setValue(reward.price)
        self._show_preview(reward.image)
        self.next_button.setEnabled(True)
        self.delete_button.setEnabled(True)

    # ---------- formulario ----------

    def _start_new(self):
        self._editing = None
        self._new_image = None
        self._clear_image = False
        self.list.blockSignals(True)
        self.list.clearSelection()
        self.list.setCurrentRow(-1)
        self.list.blockSignals(False)
        self.form_title.setText("Premio nuevo")
        self.name_edit.clear()
        self.price_spin.setValue(10)
        self._show_preview("")
        self.next_button.setEnabled(False)
        self.delete_button.setEnabled(False)
        self.name_edit.setFocus()

    def _show_preview(self, name):
        path = image_path(self.images_folder, name)
        pixmap = QPixmap(str(path)) if path is not None else QPixmap()
        if pixmap.isNull():
            self.preview.setPixmap(QPixmap())
            self.preview.setText("Sin imagen")
            return
        self.preview.setText("")
        self.preview.setPixmap(pixmap.scaled(
            PREVIEW[0] - 8, PREVIEW[1] - 8, Qt.KeepAspectRatio, Qt.SmoothTransformation
        ))

    def _choose_image(self):
        patterns = " ".join(f"*{ext}" for ext in IMAGE_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(
            self, "Elegir imagen del premio", "", f"Imágenes ({patterns})"
        )
        if not path:
            return
        try:
            name = import_image(path, self.images_folder)
        except RewardError as error:
            self._say(f"⚠ {error}")
            return
        if self._new_image:
            remove_image(self.images_folder, self._new_image)  # la que se descarto
        self._new_image = name
        self._clear_image = False
        self._show_preview(name)
        self._say("Imagen lista. Pulsa «Guardar premio» para conservarla.")

    def _remove_image(self):
        if self._new_image:
            remove_image(self.images_folder, self._new_image)
        self._new_image = None
        self._clear_image = True
        self._show_preview("")

    def _save(self):
        name = self.name_edit.text()
        price = self.price_spin.value()
        try:
            if self._editing is None:
                saved = self.store.add_reward(name, price, self._new_image or "")
                self._say("Premio agregado.")
            else:
                old = self.store.reward(self._editing).image
                if self._new_image:
                    image = self._new_image
                elif self._clear_image:
                    image = ""
                else:
                    image = None   # se queda la que tenia
                self.store.update_reward(self._editing, name, price, image)
                if image is not None and old and old != image:
                    remove_image(self.images_folder, old)
                saved = self._editing
                self._say("Premio guardado.")
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._new_image = None
        self._clear_image = False
        self.reload(select=saved)

    def _use_as_next(self):
        reward = self._selected()
        if reward is None:
            return
        try:
            self.store.set_next_reward(reward.id)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._say(f"Próximo premio: {reward.name}.")
        self.reload(select=reward.id)

    def _delete(self):
        reward = self._selected()
        if reward is None:
            return
        answer = QMessageBox.question(
            self, "Hey Cam", f"¿Borrar el premio «{reward.name}»?"
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.store.delete_reward(reward.id)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        remove_image(self.images_folder, reward.image)
        self._say("Premio borrado.")
        self.reload()

    def _say(self, text):
        self.status_label.setText(text)
