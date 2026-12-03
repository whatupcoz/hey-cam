"""Maqueta del panel del profesor: barra lateral desplegable y área central.

Por ahora solo es visual: no está conectada a la app ni a ninguna
herramienta. Cada herramienta tiene una página provisional. La barra lateral
se puede encoger a solo iconos con el botón de arriba.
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

# (clave, texto, icono de assets/icons, descripción provisional)
TOOLS = (
    ("timer", "Timer", "timer",
     "Temporizador de la clase: iniciar, pausar y ajustar el tiempo."),
    ("classflow", "Class Flow", "layers",
     "Etapa actual, línea de tiempo, progreso y acciones rápidas."),
    ("leaderboard", "Leaderboard", "trophy",
     "Tickets y marcador de los equipos."),
    ("grouping", "Smart Grouping", "users",
     "Presentes, niveles y grupos."),
    ("vocabulary", "Vocabulary Flow", "book-open",
     "Palabras de la clase, imágenes y ejemplos."),
    ("display", "Display Settings", "eye",
     "Qué widgets ven los estudiantes en la pantalla proyectada."),
)

FOOTER = (
    ("settings", "Settings", "settings"),
    ("help", "Help", "circle-question-mark"),
    ("minimize", "Minimize", "minimize-2"),
)

EXPANDED_W = 244
COLLAPSED_W = 76
ICON_PX = 22
START_SIZE = (940, 580)

STYLE = f"""
#panel {{ background-color: {theme.NAVY}; }}
#sidebar {{ background-color: rgba(0, 0, 0, 46); }}
#brandTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
#brandStatus {{ color: {theme.GREEN}; font-size: 13px; }}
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
#pageTitle {{ color: {theme.CREAM}; font-size: 28px; font-weight: bold; }}
#pageText {{ color: {theme.MUTED}; font-size: 15px; }}
"""


class TeacherPanel(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("panel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam - Teacher panel")
        self.resize(*START_SIZE)
        self.setStyleSheet(STYLE)
        self._collapsed = False
        self._labels = {}   # botón -> texto, para restaurarlo al expandir

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = self._build_sidebar()
        root.addWidget(self.sidebar)

        self.pages = QStackedWidget()
        for key, label, _icon, text in TOOLS:
            self.pages.addWidget(self._build_page(label, text))
        root.addWidget(self.pages, 1)
        self._group.idClicked.connect(self.pages.setCurrentIndex)

        self._nav_buttons[0].setChecked(True)

    # ---------- construcción ----------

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
        self.brand_icon.setPixmap(icons.pixmap("audio-lines", 30, theme.GREEN))
        brand.addWidget(self.brand_icon)
        self.brand_text = QWidget()
        text_column = QVBoxLayout(self.brand_text)
        text_column.setContentsMargins(0, 0, 0, 0)
        text_column.setSpacing(0)
        title = QLabel("Hey Cam")
        title.setObjectName("brandTitle")
        status = QLabel("Listening")
        status.setObjectName("brandStatus")
        text_column.addWidget(title)
        text_column.addWidget(status)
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
        self._nav_buttons = []
        for index, (key, label, icon_name, _text) in enumerate(TOOLS):
            button = self._button("nav", label, icon_name)
            button.setCheckable(True)
            self._group.addButton(button, index)
            self._nav_buttons.append(button)
            column.addWidget(button)

        column.addStretch(1)

        # Ajustes, ayuda y minimizar
        for key, label, icon_name in FOOTER:
            button = self._button("footer", label, icon_name)
            if key == "minimize":
                button.clicked.connect(self.showMinimized)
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

    def _build_page(self, title, text):
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(10)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        body = QLabel(text + "\n\n(Maqueta: aquí irá el contenido real.)")
        body.setObjectName("pageText")
        body.setWordWrap(True)
        column.addWidget(heading)
        column.addWidget(body)
        column.addStretch(1)
        return page

    # ---------- comportamiento ----------

    def toggle_collapsed(self):
        self._collapsed = not self._collapsed
        self.sidebar.setFixedWidth(COLLAPSED_W if self._collapsed else EXPANDED_W)
        self.brand_text.setVisible(not self._collapsed)
        for button, label in self._labels.items():
            button.setText("" if self._collapsed else label)