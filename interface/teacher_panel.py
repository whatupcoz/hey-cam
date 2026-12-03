"""Panel del profesor: barra lateral desplegable y área central.

Las herramientas de tipo "page" se muestran dentro del panel (por ahora el
Timer, que aloja el TimerWidget real, y Display Settings, provisional). Las
de tipo "window" abren su ventana de siempre mediante `on_open(clave)`.
El panel no contiene lógica de las herramientas: solo las presenta.
"""

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from interface import icons, theme
from interface.screens import private_screen

# (clave, texto, icono de assets/icons, tipo)
TOOLS = (
    ("timer", "Timer", "timer", "page"),
    ("classflow", "Class Flow", "layers", "window"),
    ("leaderboard", "Leaderboard", "trophy", "window"),
    ("grouping", "Smart Grouping", "users", "window"),
    ("vocabulary", "Vocabulary Flow", "book-open", "window"),
    ("display", "Display Settings", "eye", "page"),
)

FOOTER = (
    ("settings", "Settings", "settings"),
    ("help", "Help", "circle-question-mark"),
    ("minimize", "Minimize", "minimize-2"),
    ("quit", "Exit", "power"),
)

DISPLAY_TEXT = (
    "Qué widgets ven los estudiantes en la pantalla proyectada.\n\n"
    "(Provisional: aquí irán las preferencias.)"
)

EXPANDED_W = 244
COLLAPSED_W = 76
ICON_PX = 22
START_SIZE = (940, 600)
TIMER_CARD_W = 480
SETTINGS_CARD_W = 520

STYLE = f"""
#panel {{ background-color: {theme.NAVY}; }}
#sidebar {{ background-color: rgba(0, 0, 0, 46); }}
#brandTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
#brandStatus {{ font-size: 13px; }}
QPushButton#nav, QPushButton#footer, QPushButton#collapse {{
    color: {theme.CREAM};
    text-align: left;
    padding: 11px 14px;
    border: none;
    border-radius: 12px;
    font-size: 15px;
}}
QPushButton#footer {{ color: {theme.MUTED}; font-size: 14px; padding: 9px 14px; }}
QPushButton#nav:hover, QPushButton#footer:hover, QPushButton#collapse:hover {{
    background-color: {theme.NAVY_HOVER};
}}
QPushButton#nav:checked {{ background-color: {theme.TEAL}; font-weight: bold; }}
QPushButton#footer:checked {{
    background-color: {theme.NAVY_HOVER};
    color: {theme.CREAM};
}}
#pageTitle {{ color: {theme.CREAM}; font-size: 28px; font-weight: bold; }}
#pageText {{ color: {theme.MUTED}; font-size: 15px; }}
#timerCard, #settingsCard {{
    background-color: {theme.CREAM};
    border-radius: 18px;
}}
"""

# El TimerWidget se diseñó para el fondo crema del Dashboard; estas reglas
# le dan el mismo aspecto dentro de la tarjeta crema del panel.
TIMER_STYLE = f"""
#timeLabel {{ color: {theme.NAVY}; font-size: 64px; font-weight: bold; }}
#primaryButton {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; border: none;
    border-radius: 6px; padding: 10px; font-size: 15px; font-weight: bold;
}}
#primaryButton:hover {{ background-color: {theme.TEAL_HOVER}; }}
#primaryButton:disabled {{ background-color: {theme.TEAL_DISABLED}; }}
#secondaryButton {{
    background-color: {theme.BEIGE}; color: {theme.NAVY}; border: none;
    border-radius: 6px; padding: 8px; font-size: 13px;
}}
#secondaryButton:hover {{ background-color: {theme.BEIGE_HOVER}; }}
#secondaryButton:disabled {{ color: {theme.GRAY_DISABLED}; }}
#presetButton {{
    background-color: transparent; color: {theme.NAVY};
    border: 1px solid {theme.NAVY}; border-radius: 6px; padding: 6px;
    font-size: 12px;
}}
#presetButton:hover {{ background-color: {theme.NAVY}; color: {theme.CREAM}; }}
"""


class TeacherPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.on_open = None    # funcion(clave): abre una herramienta aparte
        self.setObjectName("panel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # Cerrar el panel nunca debe cerrar la aplicación
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setWindowTitle("Hey Cam - Teacher panel")
        self.resize(*START_SIZE)
        self.setStyleSheet(STYLE)
        self._collapsed = False
        self._listening = None
        self._labels = {}      # botón -> texto, para restaurarlo al expandir
        self._page_index = {}  # clave de herramienta -> página

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.pages = QStackedWidget()
        self._build_pages()
        self.sidebar = self._build_sidebar()
        root.addWidget(self.sidebar)
        root.addWidget(self.pages, 1)

        self._nav["timer"].setChecked(True)
        self.set_listening(False)

    # ---------- construcción ----------

    def _build_pages(self):
        # Timer: una tarjeta crema donde se aloja el TimerWidget
        timer_page = QWidget()
        column = QVBoxLayout(timer_page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(16)
        column.addWidget(self._heading("Timer"))
        self.timer_card = QWidget()
        self.timer_card.setObjectName("timerCard")
        self.timer_card.setAttribute(Qt.WA_StyledBackground, True)
        self.timer_card.setFixedWidth(TIMER_CARD_W)
        self.timer_card_layout = QVBoxLayout(self.timer_card)
        self.timer_card_layout.setContentsMargins(0, 12, 0, 12)
        column.addWidget(self.timer_card, 0, Qt.AlignLeft | Qt.AlignTop)
        column.addStretch(1)
        self._page_index["timer"] = self.pages.addWidget(timer_page)

        # Display Settings: provisional
        display_page = QWidget()
        column = QVBoxLayout(display_page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(10)
        column.addWidget(self._heading("Display Settings"))
        body = QLabel(DISPLAY_TEXT)
        body.setObjectName("pageText")
        body.setWordWrap(True)
        column.addWidget(body)
        column.addStretch(1)
        self._page_index["display"] = self.pages.addWidget(display_page)

        # Settings: una tarjeta crema donde se alojan la voz y el micrófono
        settings_page = QWidget()
        column = QVBoxLayout(settings_page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(16)
        column.addWidget(self._heading("Settings"))
        self.settings_card = QWidget()
        self.settings_card.setObjectName("settingsCard")
        self.settings_card.setAttribute(Qt.WA_StyledBackground, True)
        self.settings_card.setStyleSheet(TIMER_STYLE)
        self.settings_card.setFixedWidth(SETTINGS_CARD_W)
        self.settings_card_layout = QVBoxLayout(self.settings_card)
        self.settings_card_layout.setContentsMargins(0, 12, 0, 12)
        self.settings_card_layout.setSpacing(8)
        screen_button = QPushButton("Elegir pantalla del aula…")
        screen_button.setObjectName("secondaryButton")
        screen_button.clicked.connect(lambda: self._open("screen"))
        screen_row = QHBoxLayout()
        screen_row.setContentsMargins(16, 0, 16, 0)
        screen_row.addWidget(screen_button)
        self.settings_card_layout.addLayout(screen_row)
        column.addWidget(self.settings_card, 0, Qt.AlignLeft | Qt.AlignTop)
        column.addStretch(1)
        self._page_index["settings"] = self.pages.addWidget(settings_page)

    def _heading(self, text):
        label = QLabel(text)
        label.setObjectName("pageTitle")
        return label

    def _build_sidebar(self):
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WA_StyledBackground, True)
        sidebar.setFixedWidth(EXPANDED_W)
        column = QVBoxLayout(sidebar)
        column.setContentsMargins(14, 16, 14, 14)
        column.setSpacing(6)

        # Identidad y estado de la voz
        brand = QHBoxLayout()
        brand.setSpacing(10)
        self.brand_icon = QLabel()
        brand.addWidget(self.brand_icon)
        self.brand_text = QWidget()
        text_column = QVBoxLayout(self.brand_text)
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(0)
        title = QLabel("Hey Cam")
        title.setObjectName("brandTitle")
        self.brand_status = QLabel("")
        self.brand_status.setObjectName("brandStatus")
        text_column.addWidget(title)
        text_column.addWidget(self.brand_status)
        brand.addWidget(self.brand_text, 1)
        column.addLayout(brand)

        self.collapse_button = self._button(
            "collapse", "Collapse", "panel-left-close"
        )
        self.collapse_button.clicked.connect(self.toggle_collapsed)
        column.addWidget(self.collapse_button)
        column.addSpacing(8)

        # Herramientas
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._nav = {}
        for key, label, icon_name, kind in TOOLS:
            button = self._button("nav", label, icon_name)
            if kind == "page":
                button.setCheckable(True)
                self._group.addButton(button, self._page_index[key])
            else:
                button.clicked.connect(
                    lambda checked=False, k=key: self._open(k)
                )
            self._nav[key] = button
            column.addWidget(button)
        self._group.idClicked.connect(self.pages.setCurrentIndex)

        column.addStretch(1)

        # Ajustes, ayuda y minimizar
        for key, label, icon_name in FOOTER:
            button = self._button("footer", label, icon_name)
            if key == "settings":
                button.setCheckable(True)
                self._group.addButton(button, self._page_index["settings"])
            elif key == "minimize":
                button.clicked.connect(self.showMinimized)
            else:
                button.clicked.connect(
                    lambda checked=False, k=key: self._open(k)
                )
            column.addWidget(button)
        return sidebar

    def _button(self, object_name, label, icon_name):
        button = QPushButton(label)
        button.setObjectName(object_name)
        button.setIcon(icons.icon(icon_name, theme.CREAM, ICON_PX))
        button.setIconSize(QSize(ICON_PX, ICON_PX))
        button.setCursor(Qt.PointingHandCursor)
        button.setToolTip(label)
        self._labels[button] = label
        return button

    # ---------- uso desde afuera ----------

    def host_timer(self, timer_widget):
        """Aloja el TimerWidget real en la página del Timer."""
        timer_widget.setStyleSheet(TIMER_STYLE)
        self.timer_card_layout.addWidget(timer_widget)

    def host_settings(self, voice_widget, microphone_widget):
        """Aloja los controles de voz y micrófono en la página Settings."""
        self.settings_card_layout.insertWidget(0, voice_widget)
        self.settings_card_layout.insertWidget(1, microphone_widget)

    def set_listening(self, listening):
        if listening == self._listening:
            return
        self._listening = listening
        color = theme.GREEN if listening else theme.MUTED
        self.brand_icon.setPixmap(icons.pixmap("audio-lines", 30, color))
        self.brand_status.setText("Listening" if listening else "Not listening")
        self.brand_status.setStyleSheet(f"color: {color};")

    def present(self):
        """Muestra el panel, centrado en una pantalla que no sea la del aula
        si hay otra."""
        if not self.isVisible():
            area = private_screen().availableGeometry()
            self.move(
                area.x() + (area.width() - self.width()) // 2,
                area.y() + (area.height() - self.height()) // 2,
            )
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def toggle(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.present()

    # ---------- comportamiento ----------

    def _open(self, key):
        if self.on_open is not None:
            self.on_open(key)

    def toggle_collapsed(self):
        self._collapsed = not self._collapsed
        self.sidebar.setFixedWidth(COLLAPSED_W if self._collapsed else EXPANDED_W)
        self.brand_text.setVisible(not self._collapsed)
        for button, label in self._labels.items():
            button.setText("" if self._collapsed else label)