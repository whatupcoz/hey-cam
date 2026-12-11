"""Pagina Rewards del panel del profesor (tema oscuro).

El docente ve sus premios como tarjetas (imagen, nombre, precio y cuantos
quedan), elige uno con un clic y lo marca como el premio del proximo Reward
time. Abajo, el formulario para agregar o editar premios. Solo la ve el
docente. La logica vive en core.rewards y en TrackerStore; aqui solo hay
pantalla.
"""

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QGridLayout,
)

from core.rewards import (
    IMAGE_EXTENSIONS,
    MAX_NAME_LENGTH,
    MAX_PRICE,
    MAX_QUANTITY,
    MIN_PRICE,
    RewardError,
    default_images_folder,
    image_path,
    import_image,
    price_text,
    quantity_text,
    remove_image,
)
from core.tracker_store import TrackerError
from interface import icons, theme
from interface.dark_widgets import CheckBox, Stepper
from interface.leaderboard_page import DIALOG_STYLE, LEADERBOARD_STYLE

THUMB = 60
PREVIEW = 112
SIDE_W = 250
TWO_COLUMNS_FROM = 400   # ancho de la biblioteca desde el que caben dos tarjetas
LIBRARY_H = 232          # alto de la biblioteca (con scroll si hay muchos premios)

STYLE = LEADERBOARD_STYLE + f"""
QWidget#rewardsPage {{ background: transparent; }}
QFrame#card {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#card QLabel {{ background: transparent; }}
QLabel#cardTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QLabel#info {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#fieldLabel {{ color: {theme.MUTED}; font-size: 13px; }}
QFrame#card QLabel#chip {{
    color: {theme.CREAM}; background-color: {theme.PANEL_FIELD};
    border-radius: 11px; padding: 3px 10px; font-size: 12px;
}}
QFrame#card QLabel#chipOut {{
    color: {theme.CORAL}; background-color: {theme.PANEL_FIELD};
    border-radius: 11px; padding: 3px 10px; font-size: 12px; font-weight: bold;
}}
QFrame#rewardCard {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid transparent;
    border-radius: 14px;
}}
QFrame#rewardCard:hover {{ border-color: {theme.PANEL_LINE}; }}
QFrame#rewardCard[selected="true"] {{ border-color: {theme.TEAL_BRIGHT}; }}
QFrame#rewardCard QLabel {{ background: transparent; }}
QLabel#rewardName {{ color: {theme.CREAM}; font-size: 15px; font-weight: bold; }}
QLabel#rewardPrice {{ color: {theme.MUTED}; font-size: 13px; }}
QLabel#thumb {{
    background-color: {theme.PANEL_CARD}; border-radius: 10px;
}}
QLabel#bigName {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
QLabel#nextBadge {{ color: {theme.GOLD}; font-size: 13px; font-weight: bold; }}
QPushButton#imageBox {{
    background-color: {theme.PANEL_FIELD}; color: {theme.MUTED};
    border: 2px dashed {theme.PANEL_LINE}; border-radius: 14px; font-size: 13px;
}}
QPushButton#imageBox:hover {{ border-color: {theme.TEAL_BRIGHT}; color: {theme.CREAM}; }}
QPushButton#lbDanger {{
    background-color: transparent; color: {theme.CORAL};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px 14px; font-size: 14px;
}}
QPushButton#lbDanger:hover {{ border-color: {theme.CORAL}; }}
QPushButton:disabled {{ color: {theme.PANEL_OFF}; }}
QPushButton#lbPrimary:disabled {{ background-color: #1B5E63; color: {theme.PANEL_OFF}; }}
QLineEdit#nameEdit {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 9px 12px; font-size: 15px;
}}
QLineEdit#nameEdit:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
"""


def _rounded(path, size):
    """La imagen del premio recortada con esquinas redondeadas."""
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    scaled = pixmap.scaled(
        size, size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
    )
    result = QPixmap(size, size)
    result.fill(Qt.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, size, size), 10, 10)
    painter.setClipPath(clip)
    painter.drawPixmap(
        (size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled
    )
    painter.end()
    return result


def _icon_label(name, color, size=16):
    label = QLabel()
    label.setPixmap(icons.icon(name, color, size).pixmap(size, size))
    label.setFixedSize(size, size)
    return label


def _repolish(widget):
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _card():
    frame = QFrame()
    frame.setObjectName("card")
    frame.setAttribute(Qt.WA_StyledBackground, True)
    return frame


def _thumb_label(path, size, fallback_icon="gift"):
    label = QLabel()
    label.setObjectName("thumb")
    label.setFixedSize(size, size)
    label.setAlignment(Qt.AlignCenter)
    pixmap = _rounded(path, size) if path is not None else None
    if pixmap is not None:
        label.setPixmap(pixmap)
    else:
        glyph = size // 2
        label.setPixmap(icons.icon(fallback_icon, theme.PANEL_OFF, glyph).pixmap(glyph, glyph))
    return label


class RewardCard(QFrame):
    """Un premio en la biblioteca. Un clic lo elige; doble clic lo usa de proximo."""

    chosen = Signal(int)
    activated = Signal(int)

    def __init__(self, reward, path, is_next, selected):
        super().__init__()
        self.reward_id = reward.id
        self.setObjectName("rewardCard")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setProperty("selected", selected)

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 10, 12, 10)
        row.setSpacing(12)
        row.addWidget(_thumb_label(path, THUMB))

        column = QVBoxLayout()
        column.setSpacing(3)
        title = QHBoxLayout()
        title.setSpacing(6)
        if is_next:
            title.addWidget(_icon_label("star", theme.GOLD, 16))
        name = QLabel(reward.name)
        name.setObjectName("rewardName")
        name.setTextFormat(Qt.PlainText)
        name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        title.addWidget(name, 1)
        column.addLayout(title)

        price = QHBoxLayout()
        price.setSpacing(6)
        price.addWidget(_icon_label("ticket", theme.TEAL_BRIGHT, 15))
        price_label = QLabel(price_text(reward.price))
        price_label.setObjectName("rewardPrice")
        price.addWidget(price_label)
        price.addStretch(1)
        column.addLayout(price)

        stock = QLabel(quantity_text(reward.quantity))
        stock.setObjectName("chipOut" if reward.quantity == 0 else "chip")
        stock.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        column.addWidget(stock, 0, Qt.AlignLeft)
        row.addLayout(column, 1)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.chosen.emit(self.reward_id)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.activated.emit(self.reward_id)


class RewardsPage(QWidget):
    def __init__(self, store, images_folder=None):
        super().__init__()
        self.store = store
        self.images_folder = images_folder or default_images_folder()
        self._editing = None      # id del premio que se edita; None = uno nuevo
        self._new_image = None    # imagen recien elegida, aun sin guardar (nombre ya copiado)
        self._clear_image = False  # el docente quito la imagen
        self._rewards = []
        self._cards = []
        self._columns = 0

        self.setObjectName("rewardsPage")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(STYLE)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(self._build_library(), 1)
        top.addWidget(self._build_next_card(), 0, Qt.AlignTop)
        layout.addLayout(top)
        layout.addWidget(self._build_form())
        layout.addWidget(self._build_info_bar())
        layout.addStretch(1)

        self.reload()

    # ---------- piezas ----------

    def _build_library(self):
        card = _card()
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(10)
        title = QLabel("Reward Library")
        title.setObjectName("cardTitle")
        head.addWidget(title)
        self.count_chip = QLabel("")
        self.count_chip.setObjectName("chip")
        head.addWidget(self.count_chip)
        head.addStretch(1)
        column.addLayout(head)

        self.library_scroll = QScrollArea()
        self.library_scroll.setWidgetResizable(True)
        self.library_scroll.setFrameShape(QFrame.NoFrame)
        self.library_scroll.setFixedHeight(LIBRARY_H)
        self.library_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.library_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        self.library = _LibraryGrid(self)
        self.library_scroll.setWidget(self.library)
        column.addWidget(self.library_scroll)
        return card

    def _build_next_card(self):
        card = _card()
        card.setFixedWidth(SIDE_W)
        column = QVBoxLayout(card)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(8)
        title = QLabel("Next Reward")
        title.setObjectName("cardTitle")
        column.addWidget(title)

        self.next_thumb_holder = QVBoxLayout()
        column.addLayout(self.next_thumb_holder)
        self.next_name = QLabel("")
        self.next_name.setObjectName("bigName")
        self.next_name.setWordWrap(True)
        column.addWidget(self.next_name)
        self.next_detail = QLabel("")
        self.next_detail.setObjectName("info")
        self.next_detail.setWordWrap(True)
        column.addWidget(self.next_detail)
        self.next_badge = QLabel("")
        self.next_badge.setObjectName("nextBadge")
        column.addWidget(self.next_badge)

        self.next_button = QPushButton("Set as Next Reward")
        self.next_button.setObjectName("lbPrimary")
        self.next_button.setCursor(Qt.PointingHandCursor)
        self.next_button.setIcon(icons.icon("check", theme.CREAM, 18))
        self.next_button.clicked.connect(lambda checked=False: self._use_as_next())
        column.addWidget(self.next_button)
        self.unset_button = QPushButton("Remove Selection")
        self.unset_button.setObjectName("lbSecondary")
        self.unset_button.setToolTip("Reward Time will have no reward until you choose one")
        self.unset_button.setCursor(Qt.PointingHandCursor)
        self.unset_button.setIcon(icons.icon("x", theme.CREAM, 18))
        self.unset_button.clicked.connect(lambda checked=False: self._unset_next())
        column.addWidget(self.unset_button)
        self._next_thumb = None
        return card

    def _build_form(self):
        card = _card()
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 14, 16, 14)
        row.setSpacing(16)

        left = QVBoxLayout()
        left.setSpacing(6)
        self.image_box = QPushButton()
        self.image_box.setObjectName("imageBox")
        box = QVBoxLayout(self.image_box)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(2)
        box.setAlignment(Qt.AlignCenter)
        self.box_icon = QLabel()
        self.box_icon.setAlignment(Qt.AlignCenter)
        self.box_icon.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.box_icon.setStyleSheet("background: transparent;")
        box.addWidget(self.box_icon)
        self.box_text = QLabel("Add Image\n(Optional)")
        self.box_text.setAlignment(Qt.AlignCenter)
        self.box_text.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.box_text.setStyleSheet(
            f"background: transparent; color: {theme.MUTED}; font-size: 13px;"
        )
        box.addWidget(self.box_text)
        self.image_box.setCursor(Qt.PointingHandCursor)
        self.image_box.setFixedSize(PREVIEW + 12, PREVIEW)
        self.image_box.clicked.connect(lambda checked=False: self._choose_image())
        left.addWidget(self.image_box)
        self.remove_image_button = QPushButton("Remove image")
        self.remove_image_button.setObjectName("lbQuiet")
        self.remove_image_button.setCursor(Qt.PointingHandCursor)
        self.remove_image_button.clicked.connect(lambda checked=False: self._remove_image())
        left.addWidget(self.remove_image_button)
        left.addStretch(1)
        row.addLayout(left)

        right = QVBoxLayout()
        right.setSpacing(8)
        self.form_title = QLabel("")
        self.form_title.setObjectName("cardTitle")
        right.addWidget(self.form_title)

        name_label = QLabel("Reward Name")
        name_label.setObjectName("fieldLabel")
        right.addWidget(name_label)
        self.name_edit = QLineEdit()
        self.name_edit.setObjectName("nameEdit")
        self.name_edit.setMaxLength(MAX_NAME_LENGTH)
        self.name_edit.setPlaceholderText("e.g., Chocolatina, Vocabulary Journal, Stickers")
        right.addWidget(self.name_edit)

        numbers = QHBoxLayout()
        numbers.setSpacing(20)
        cost = QVBoxLayout()
        cost.setSpacing(4)
        cost_label = QLabel("Ticket Cost")
        cost_label.setObjectName("fieldLabel")
        cost.addWidget(cost_label)
        self.price_spin = Stepper(MIN_PRICE, MAX_PRICE, 10, field_width=56)
        cost.addWidget(self.price_spin)
        numbers.addLayout(cost)

        stock = QVBoxLayout()
        stock.setSpacing(4)
        stock_label = QLabel("Quantity Available")
        stock_label.setObjectName("fieldLabel")
        stock.addWidget(stock_label)
        stock_row = QHBoxLayout()
        stock_row.setSpacing(12)
        self.quantity_spin = Stepper(0, MAX_QUANTITY, 5, field_width=56)
        stock_row.addWidget(self.quantity_spin)
        self.unlimited_check = CheckBox("Unlimited")
        self.unlimited_check.toggled.connect(self._unlimited_changed)
        stock_row.addWidget(self.unlimited_check)
        stock_row.addStretch(1)
        stock.addLayout(stock_row)
        numbers.addLayout(stock)
        numbers.addStretch(1)
        right.addLayout(numbers)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("lbDanger")
        self.delete_button.setCursor(Qt.PointingHandCursor)
        self.delete_button.setIcon(icons.icon("trash-2", theme.CORAL, 18))
        self.delete_button.clicked.connect(lambda checked=False: self._delete())
        buttons.addWidget(self.delete_button)
        buttons.addStretch(1)
        self.new_button = QPushButton("Clear")
        self.new_button.setObjectName("lbSecondary")
        self.new_button.setCursor(Qt.PointingHandCursor)
        self.new_button.setIcon(icons.icon("rotate-ccw", theme.CREAM, 18))
        self.new_button.clicked.connect(lambda checked=False: self._start_new())
        buttons.addWidget(self.new_button)
        self.save_button = QPushButton("Save Reward")
        self.save_button.setObjectName("lbPrimary")
        self.save_button.setCursor(Qt.PointingHandCursor)
        self.save_button.setIcon(icons.icon("gift", theme.CREAM, 18))
        self.save_button.clicked.connect(lambda checked=False: self._save())
        buttons.addWidget(self.save_button)
        right.addLayout(buttons)
        row.addLayout(right, 1)
        return card

    def _build_info_bar(self):
        bar = QFrame()
        bar.setObjectName("infoBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        row = QHBoxLayout(bar)
        row.setContentsMargins(14, 8, 14, 8)
        row.setSpacing(10)
        row.addWidget(_icon_label("info", theme.TEAL_BRIGHT, 20))
        self.status_label = QLabel(
            "Add your rewards once and use them anytime. Before a Reward class, "
            "select the reward for that day."
        )
        self.status_label.setObjectName("info")
        self.status_label.setWordWrap(True)
        row.addWidget(self.status_label, 1)
        return bar

    def _say(self, text):
        self.status_label.setText(text)

    # ---------- biblioteca ----------

    def reload(self, select=None):
        """Lee otra vez los premios. 'select' = id que debe quedar elegido."""
        try:
            self._rewards = self.store.rewards()
            self._next_id = self.store.next_reward_id()
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        if select is None:
            select = self._editing
        if select is not None and not any(r.id == select for r in self._rewards):
            select = None
        self._editing = select
        self._fill_library()
        if select is None:
            self._load_form(None)
        else:
            self._load_form(next(r for r in self._rewards if r.id == select))
        self._update_next_card()

    def _fill_library(self):
        self.library.set_cards([])
        for card in self._cards:
            card.hide()
            card.setParent(None)
            card.deleteLater()
        self._cards = []
        total = len(self._rewards)
        self.count_chip.setText(f"{total} reward" if total == 1 else f"{total} rewards")
        for reward in self._rewards:
            card = RewardCard(
                reward,
                image_path(self.images_folder, reward.image),
                reward.id == self._next_id,
                reward.id == self._editing,
            )
            card.chosen.connect(self._on_chosen)
            card.activated.connect(self._on_activated)
            self._cards.append(card)
        self.library.set_cards(self._cards, empty=not self._rewards)

    def _on_chosen(self, reward_id):
        reward = next((r for r in self._rewards if r.id == reward_id), None)
        if reward is None:
            return
        self._editing = reward_id
        for card in self._cards:
            card.setProperty("selected", card.reward_id == reward_id)
            _repolish(card)
        self._load_form(reward)
        self._update_next_card()

    def _on_activated(self, reward_id):
        self._on_chosen(reward_id)
        self._use_as_next()

    def _selected(self):
        return next((r for r in self._rewards if r.id == self._editing), None)

    # ---------- tarjeta "Next Reward" ----------

    def _update_next_card(self):
        selected = self._selected()
        next_reward = next((r for r in self._rewards if r.id == self._next_id), None)
        shown = selected or next_reward

        if self._next_thumb is not None:
            self._next_thumb.hide()
            self._next_thumb.setParent(None)
            self._next_thumb.deleteLater()
            self._next_thumb = None
        if shown is None:
            self.next_name.setText("Nothing selected")
            self.next_detail.setText(
                "Pick a reward in the library, then set it as the next one."
            )
            self.next_badge.setText("")
        else:
            self._next_thumb = _thumb_label(
                image_path(self.images_folder, shown.image), 96
            )
            self.next_thumb_holder.addWidget(self._next_thumb, 0, Qt.AlignLeft)
            self.next_name.setText(shown.name)
            self.next_detail.setText(
                f"{price_text(shown.price)}  ·  {quantity_text(shown.quantity)}"
            )
            self.next_badge.setText(
                "★ Next Reward" if shown.id == self._next_id else ""
            )

        can_set = (
            selected is not None
            and selected.id != self._next_id
            and selected.quantity != 0
        )
        self.next_button.setEnabled(can_set)
        if selected is not None and selected.quantity == 0:
            self.next_button.setToolTip("This reward is out of stock")
        else:
            self.next_button.setToolTip("")
        self.unset_button.setEnabled(next_reward is not None)

    def _use_as_next(self):
        reward = self._selected()
        if reward is None:
            return
        if reward.quantity == 0:
            self._say(f"⚠ {reward.name} is out of stock. Raise its quantity first.")
            return
        try:
            self.store.set_next_reward(reward.id)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._say(f"Next reward: {reward.name}.")
        self.reload(select=reward.id)

    def _unset_next(self):
        try:
            self.store.set_next_reward(None)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._say("No reward is selected for the next Reward Time.")
        self.reload()

    # ---------- formulario ----------

    def _unlimited_changed(self, unlimited):
        self.quantity_spin.setEnabled(not unlimited)

    def _load_form(self, reward):
        """Pone un premio en el formulario (o lo deja vacio si es None)."""
        self._new_image = None
        self._clear_image = False
        if reward is None:
            self._editing = None
            self.form_title.setText("Add New Reward")
            self.name_edit.clear()
            self.price_spin.setValue(10)
            self.quantity_spin.setValue(5)
            self.unlimited_check.setChecked(False)
            self.quantity_spin.setEnabled(True)
            self._show_preview("")
        else:
            self.form_title.setText("Edit Reward")
            self.name_edit.setText(reward.name)
            self.price_spin.setValue(reward.price)
            self.unlimited_check.setChecked(reward.quantity is None)
            self.quantity_spin.setValue(0 if reward.quantity is None else reward.quantity)
            self.quantity_spin.setEnabled(reward.quantity is not None)
            self._show_preview(reward.image)
        self.delete_button.setVisible(reward is not None)

    def _start_new(self):
        self._editing = None
        for card in self._cards:
            card.setProperty("selected", False)
            _repolish(card)
        self._load_form(None)
        self._update_next_card()
        self.name_edit.setFocus()

    def _show_preview(self, name):
        path = image_path(self.images_folder, name)
        pixmap = _rounded(path, PREVIEW - 8) if path is not None else None
        if pixmap is None:
            self.box_icon.setPixmap(icons.icon("image", theme.MUTED, 34).pixmap(34, 34))
            self.box_text.show()
            self.remove_image_button.setVisible(False)
            return
        self.box_icon.setPixmap(pixmap)
        self.box_text.hide()
        self.remove_image_button.setVisible(True)

    def _choose_image(self):
        patterns = " ".join(f"*{ext}" for ext in IMAGE_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose reward image", "", f"Images ({patterns})"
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
        self._say("Image ready. Press Save Reward to keep it.")

    def _remove_image(self):
        if self._new_image:
            remove_image(self.images_folder, self._new_image)
        self._new_image = None
        self._clear_image = True
        self._show_preview("")

    def _quantity_value(self):
        return None if self.unlimited_check.isChecked() else self.quantity_spin.value()

    def _save(self):
        name = self.name_edit.text()
        price = self.price_spin.value()
        quantity = self._quantity_value()
        try:
            if self._editing is None:
                saved = self.store.add_reward(
                    name, price, self._new_image or "", quantity
                )
                self._say("Reward added.")
            else:
                old = self.store.reward(self._editing).image
                if self._new_image:
                    image = self._new_image
                elif self._clear_image:
                    image = ""
                else:
                    image = None   # se queda la que tenia
                self.store.update_reward(
                    self._editing, name, price, image, quantity=quantity
                )
                if image is not None and old and old != image:
                    remove_image(self.images_folder, old)
                saved = self._editing
                self._say("Reward saved.")
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        self._new_image = None
        self._clear_image = False
        self.reload(select=saved)

    def _delete(self):
        reward = self._selected()
        if reward is None:
            return
        box = QMessageBox(self)
        box.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        box.setStyleSheet(DIALOG_STYLE)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Delete reward")
        box.setText(f"Delete the reward “{reward.name}”?")
        delete_button = box.addButton("Delete", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(delete_button)
        box.exec()
        if box.clickedButton() is not delete_button:
            return
        try:
            self.store.delete_reward(reward.id)
        except TrackerError as error:
            self._say(f"⚠ {error}")
            return
        remove_image(self.images_folder, reward.image)
        self._editing = None
        self._say("Reward deleted.")
        self.reload()


class _LibraryGrid(QWidget):
    """Las tarjetas de premios en una o dos columnas segun el ancho."""

    def __init__(self, page):
        super().__init__()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 4, 0)
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(10)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.grid.setRowStretch(50, 1)
        self._cards = []
        self._empty = QLabel("No rewards yet. Add your first one below.")
        self._empty.setObjectName("info")
        self._columns = 0

    def set_cards(self, cards, empty=False):
        for widget in self._cards:
            self.grid.removeWidget(widget)
        self._cards = list(cards)
        self._columns = 0
        self.grid.removeWidget(self._empty)
        if empty:
            self.grid.addWidget(self._empty, 0, 0, 1, 2)
            self._empty.show()
            return
        self._empty.hide()
        self._arrange()

    def _arrange(self):
        columns = 2 if self.width() >= TWO_COLUMNS_FROM else 1
        if columns == self._columns:
            return
        self._columns = columns
        for index, card in enumerate(self._cards):
            line, column = _cell(index, columns)
            self.grid.addWidget(card, line, column)
        self.grid.setColumnStretch(1, 1 if columns == 2 else 0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._arrange()


def _cell(index, columns):
    """Fila y columna de una tarjeta: se llenan de izquierda a derecha."""
    return divmod(index, columns)
