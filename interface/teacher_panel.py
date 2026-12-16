"""Panel del profesor: barra lateral desplegable y área central.

Las herramientas de tipo "page" se muestran dentro del panel (por ahora el
Timer, que aloja el TimerWidget real, y Display Settings, provisional). Las
de tipo "window" abren su ventana de siempre mediante `on_open(clave)`.
El panel no contiene lógica de las herramientas: solo las presenta.
"""

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.layout import panel_rect, strip_band
from interface import icons, theme
from interface.class_flow_page import ClassFlowPage
from interface.dark_widgets import Switch
from interface.fit_label import fit_text
from interface.help_page import HelpPage
from interface.leaderboard_page import LEADERBOARD_STYLE
from interface.screens import classroom_scale, has_private_screen, private_screen

# (clave, texto, icono de assets/icons, tipo)
TOOLS = (
    ("timer", "Timer", "timer", "page"),
    ("classflow", "Class Flow", "layers", "page"),
    ("leaderboard", "Leaderboard", "trophy", "page"),
    ("grouping", "Smart Grouping", "users", "page"),
    ("vocabulary", "Vocabulary Flow", "book-open", "page"),
    ("handsup", "Hands Up", "hand", "page"),
)

# Subsecciones del menú lateral (hoy ninguna): Rewards ya no es una fila propia,
# es una pestaña de Leaderboard (ver _page_tabs).
SUB_TOOLS = ()

# Paginas que viven dentro de otra: el menu lateral marca a la de arriba
PARENT_PAGE = {"rewards": "leaderboard"}

FOOTER = (
    ("settings", "Settings", "settings"),
    ("help", "Help", "circle-question-mark"),
    ("minimize", "Minimize", "minimize-2"),
    ("quit", "Exit", "power"),
)

# (clave en la configuración, título, explicación, bloqueado, icono)
DISPLAY_ROWS = (
    ("badge", "Hey Cam badge",
     "Identity and voice status. Always visible.", True, "audio-lines"),
    ("show_timer_to_students", "Timer",
     "Shown to students when you set a time. Hidden: only you see it here "
     "(the alarm still rings).", False, "timer"),
    ("show_class_flow_to_students", "Class Flow",
     "Shows the class stages and the current objective. Hidden: the class "
     "keeps going and only you control it.", False, "layers"),
    ("show_vocabulary_to_students", "Vocabulary Flow",
     "Projects the word and its card. Hidden: it keeps working, but it is "
     "not shown in the classroom.", False, "book-open"),
    ("show_hands_up_to_students", "Hands Up",
     "Shows who raised a hand. Hidden: the queue and the report keep working "
     "and only you see them here. The camera stays off while it is hidden.",
     False, "hand"),
)

EXPANDED_W = 244
COLLAPSED_W = 76
ICON_PX = 22
CHEVRON_PX = 18
HEADER_ICON_PX = 40
SUB_INDENT = 18
START_SIZE = (1040, 720)
MIN_SIZE = (560, 380)
TIMER_CARD_W = 560   # ancho maximo de la tarjeta del Timer

STYLE = f"""
#panel {{ background-color: {theme.NAVY}; }}
#sidebar {{ background-color: rgba(0, 0, 0, 46); }}
#brandTitle {{ color: {theme.CREAM}; font-size: 18px; font-weight: bold; }}
#brandStatus {{ font-size: 13px; }}
QPushButton#nav, QPushButton#subnav, QPushButton#footer, QPushButton#collapse {{
    color: {theme.CREAM};
    text-align: left;
    padding: 11px 14px;
    border: none;
    border-radius: 12px;
    font-size: 15px;
}}
QPushButton#footer {{ color: {theme.MUTED}; font-size: 14px; padding: 9px 14px; }}
QPushButton#subnav {{ font-size: 14px; padding: 9px 14px; }}
QPushButton#chevron {{
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 0px;
}}
QPushButton#chevron:hover {{ background-color: {theme.NAVY_HOVER}; }}
QPushButton#nav:hover, QPushButton#subnav:hover, QPushButton#footer:hover,
QPushButton#collapse:hover {{
    background-color: {theme.NAVY_HOVER};
}}
QPushButton#nav:checked, QPushButton#subnav:checked {{
    background-color: {theme.TEAL};
    font-weight: bold;
}}
QPushButton#collapse {{ padding: 8px; }}
QFrame#sideLine {{ background-color: {theme.PANEL_LINE}; border: none; }}
QLabel#groupCaption {{
    color: {theme.MUTED}; font-size: 12px; padding-left: 4px; background: transparent;
}}
QPushButton#groupChip {{
    background-color: rgba(31, 138, 138, 70); color: {theme.CREAM};
    border: 2px solid {theme.TEAL}; border-radius: 12px;
    padding: 8px 40px 8px 12px; font-size: 15px; font-weight: bold; text-align: left;
}}
QPushButton#groupChip:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#chipPencil {{
    background-color: transparent; border: none; border-radius: 9px;
    margin-right: 6px;
}}
QPushButton#chipPencil:hover {{ background-color: {theme.NAVY_HOVER}; }}
QPushButton#groupChip:disabled {{
    background-color: transparent; border-color: {theme.PANEL_LINE};
    color: {theme.MUTED};
}}
QPushButton#groupChip[collapsed="true"] {{
    text-align: center; padding-left: 0px; padding-right: 0px;
}}
QMenu {{
    background-color: {theme.PANEL_CARD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 10px; padding: 6px;
}}
QMenu::item {{ padding: 8px 22px 8px 14px; border-radius: 8px; font-size: 14px; }}
QMenu::item:selected {{ background-color: {theme.TEAL}; }}
QMenu::separator {{ height: 1px; background: {theme.PANEL_LINE}; margin: 4px 8px; }}
QPushButton#nav[collapsed="true"], QPushButton#subnav[collapsed="true"],
QPushButton#footer[collapsed="true"] {{
    text-align: center;
    padding-left: 0px;
    padding-right: 0px;
}}
QPushButton#footer:checked {{
    background-color: {theme.NAVY_HOVER};
    color: {theme.CREAM};
}}
#pageTitle {{ color: {theme.CREAM}; font-size: 28px; font-weight: bold; }}
#pageSubtitle {{ color: {theme.MUTED}; font-size: 15px; }}
#sectionTitle {{ color: {theme.CREAM}; font-size: 20px; font-weight: bold; }}
#pageText {{ color: {theme.MUTED}; font-size: 15px; }}
#rowTitle {{ color: {theme.CREAM}; font-size: 17px; font-weight: bold; }}
#rowText {{ color: {theme.MUTED}; font-size: 13px; }}
QPushButton#toggle {{
    background-color: {theme.NAVY_HOVER};
    color: {theme.MUTED};
    border: none;
    border-radius: 12px;
    padding: 10px;
    font-size: 14px;
}}
QPushButton#toggle:checked {{
    background-color: {theme.TEAL};
    color: {theme.CREAM};
    font-weight: bold;
}}
QPushButton#action {{
    background-color: {theme.NAVY_HOVER};
    color: {theme.CREAM};
    border: none;
    border-radius: 12px;
    padding: 10px 16px;
    font-size: 14px;
}}
QPushButton#action:hover {{ background-color: {theme.TEAL}; }}
QPushButton#action:disabled {{ color: {theme.PENDING}; }}
#cfStage {{ color: {theme.CREAM}; font-size: 26px; font-weight: bold; }}
#cfClock {{ font-size: 44px; font-weight: bold; }}
QProgressBar#cfProgress {{
    background-color: {theme.NAVY_HOVER};
    border: none;
    border-radius: 5px;
    min-height: 10px;
    max-height: 10px;
}}
QProgressBar#cfProgress::chunk {{
    background-color: {theme.TEAL_BRIGHT};
    border-radius: 5px;
}}
QPushButton#toggle:checked:disabled {{
    background-color: {theme.TEAL_DISABLED};
    color: {theme.NAVY};
}}
#timerCard {{
    background-color: {theme.PANEL_CARD};
    border: 1px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
#settingsCard {{
    background-color: {theme.CREAM};
    border: 1px solid {theme.BEIGE_HOVER};
    border-radius: 18px;
}}
"""

SETTINGS_STYLE = LEADERBOARD_STYLE + f"""
QWidget#settingsBody {{ background: transparent; }}
QFrame#setCard {{
    background-color: {theme.PANEL_CARD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 18px;
}}
QFrame#setCard QLabel {{ background: transparent; }}
QLabel#setCardTitle {{ color: {theme.CREAM}; font-size: 20px; font-weight: bold; }}
QLabel#setText {{ color: {theme.MUTED}; font-size: 13px; }}
QFrame#setRow {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 14px;
}}
QFrame#setRow QLabel {{ background: transparent; }}
QLabel#setRowTitle {{ color: {theme.CREAM}; font-size: 16px; font-weight: bold; }}
QLabel#voiceStatus, QLabel#micStatus {{ color: {theme.MUTED}; font-size: 13px; background: transparent; }}
QLabel#voiceStatus[error="true"], QLabel#micStatus[error="true"] {{ color: {theme.GOLD}; }}
QPushButton#wakeButton {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 9px 16px; font-size: 14px;
}}
QPushButton#wakeButton:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#wakeButton:checked {{
    background-color: rgba(255, 107, 94, 50); border-color: {theme.CORAL};
    font-weight: bold;
}}
QPushButton#wakeButton:disabled {{ color: {theme.PANEL_OFF}; }}
QPushButton#lbPrimary:disabled {{ background-color: #1B5E63; color: {theme.PANEL_OFF}; }}
QPushButton#lbSecondary:disabled {{ color: {theme.PANEL_OFF}; }}
QProgressBar#levelBar {{
    background-color: {theme.PANEL_FIELD}; border: 2px solid {theme.PANEL_LINE};
    border-radius: 8px;
}}
QProgressBar#levelBar::chunk {{ background-color: {theme.TEAL_BRIGHT}; border-radius: 5px; }}
"""

# El TimerWidget se diseñó para el fondo crema del Dashboard; estas reglas
# le dan el mismo aspecto dentro de la tarjeta crema del panel.
TIMER_STYLE = f"""
#timeLabel {{ color: {theme.CREAM}; font-size: 60px; font-weight: bold; }}
#timerStatus {{ color: {theme.MUTED}; font-size: 14px; }}
QPushButton#timerStart {{
    background-color: {theme.TEAL}; color: {theme.CREAM}; border: none;
    border-radius: 14px; padding: 14px; font-size: 18px; font-weight: bold;
}}
QPushButton#timerStart:hover {{ background-color: {theme.TEAL_HOVER}; }}
QPushButton#timerAction {{
    background-color: {theme.PANEL_LINE}; color: {theme.CREAM}; border: none;
    border-radius: 14px; padding: 14px; font-size: 16px;
}}
QPushButton#timerAction:hover {{ background-color: {theme.NAVY_HOVER}; }}
QPushButton#timerChip {{
    background-color: {theme.PANEL_LINE}; color: {theme.CREAM}; border: none;
    border-radius: 12px; padding: 10px; font-size: 14px; font-weight: bold;
}}
QPushButton#timerChip:hover {{ background-color: #35597A; }}
QPushButton#timerPreset {{
    background-color: transparent; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 8px; font-size: 14px;
}}
QPushButton#timerPreset:hover {{ border-color: {theme.TEAL_BRIGHT}; }}
QPushButton#timerPreset[active="true"] {{
    background-color: rgba(31, 200, 180, 40); color: {theme.TEAL_BRIGHT};
    border: 2px solid {theme.TEAL_BRIGHT}; font-weight: bold;
}}
QLineEdit#timerInput {{
    background-color: {theme.PANEL_FIELD}; color: {theme.CREAM};
    border: 2px solid {theme.PANEL_LINE}; border-radius: 12px;
    padding: 9px 10px; font-size: 15px;
}}
QLineEdit#timerInput:focus {{ border-color: {theme.TEAL_BRIGHT}; }}
QLineEdit#timerInput[invalid="true"] {{ border-color: {theme.CORAL}; }}
QPushButton#timerSet {{
    background-color: transparent; color: {theme.TEAL_BRIGHT};
    border: 2px solid {theme.TEAL_BRIGHT}; border-radius: 12px;
    padding: 9px; font-size: 15px; font-weight: bold;
}}
QPushButton#timerSet:hover {{ background-color: {theme.TEAL}; color: {theme.CREAM}; border-color: {theme.TEAL}; }}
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
        self.on_display_changed = None  # funcion(clave, valor)
        self.on_classflow_action = None  # funcion(pause, skip, end, setup)
        self.on_page_shown = None  # funcion(clave): se eligio una pagina
        self.on_groups_needed = None  # funcion() -> ([(id, nombre)], activo, bloqueado)
        self.on_group_chosen = None   # funcion(id): se eligio otro grupo
        self.on_new_group = None      # funcion(): crear un grupo nuevo
        self.on_edit_group = None     # funcion(): editar el grupo activo
        self._chip_name = ""
        self._chip_names = {}
        self.phone_card = None
        self.on_reset_positions = None  # funcion(): restablecer posiciones
        self._grouping_hosted = False
        self._vocabulary_hosted = False
        self._leaderboard_hosted = False
        self._rewards_hosted = False
        self._toggles = {}     # clave de Display Settings -> botón
        self._open_groups = set()  # herramientas con su subsección desplegada
        self._chevrons = {}    # clave de herramienta -> botón de la flecha
        self._sub_rows = {}    # clave de subsección -> (fila, margen)
        self.setObjectName("panel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # Cerrar el panel nunca debe cerrar la aplicación
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setWindowTitle("Hey Cam - Teacher panel")
        self.resize(*START_SIZE)
        # Sin esto el panel no podría achicarse para caber en pantallas bajas
        self.setMinimumSize(*MIN_SIZE)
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
        # Timer: una tarjeta crema donde se aloja el TimerWidget. Va dentro de un
        # área con scroll por si el panel se achica mucho
        timer_page = QScrollArea()
        timer_page.setWidgetResizable(True)
        timer_page.setFrameShape(QFrame.NoFrame)
        timer_page.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        timer_body = QWidget()
        column = QVBoxLayout(timer_body)
        column.setContentsMargins(36, 28, 36, 32)
        column.setSpacing(18)
        column.addLayout(
            self._page_header("timer", "Timer", "Manage your class time")
        )
        self.timer_card = QWidget()
        self.timer_card.setObjectName("timerCard")
        self.timer_card.setAttribute(Qt.WA_StyledBackground, True)
        self.timer_card.setMaximumWidth(TIMER_CARD_W)
        self.timer_card_layout = QVBoxLayout(self.timer_card)
        self.timer_card_layout.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.timer_card, 0, Qt.AlignTop)
        column.addStretch(1)
        timer_page.setWidget(timer_body)
        self._page_index["timer"] = self.pages.addWidget(timer_page)

        # Phone Notes: la tarjeta (interruptor, QR, reporte) la pone AppController
        phone_page = QScrollArea()
        phone_page.setWidgetResizable(True)
        phone_page.setFrameShape(QFrame.NoFrame)
        phone_page.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        phone_body = QWidget()
        phone_body.setObjectName("settingsBody")
        phone_body.setStyleSheet(SETTINGS_STYLE)   # las tarjetas usan el estilo de Settings
        column = QVBoxLayout(phone_body)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(14)
        column.addLayout(
            self._page_header(
                "notebook-text", "Phone Notes",
                "Take observation notes from your phone.",
            )
        )
        self.phone_host = QVBoxLayout()
        self.phone_host.setSpacing(14)
        column.addLayout(self.phone_host)
        column.addStretch(1)
        phone_page.setWidget(phone_body)
        self.phone_page = phone_page   # va como pestana dentro de Class Flow

        # Hands Up: la tarjeta (estudiantes, cola, lista) la pone AppController
        hands_page = QScrollArea()
        hands_page.setWidgetResizable(True)
        hands_page.setFrameShape(QFrame.NoFrame)
        hands_page.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        hands_body = QWidget()
        hands_body.setObjectName("settingsBody")
        hands_body.setStyleSheet(SETTINGS_STYLE)
        column = QVBoxLayout(hands_body)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(14)
        column.addLayout(
            self._page_header(
                "hand", "Hands Up",
                "See who raised a hand, in order.",
            )
        )
        self.hands_host = QVBoxLayout()
        self.hands_host.setSpacing(14)
        column.addLayout(self.hands_host)
        column.addStretch(1)
        hands_page.setWidget(hands_body)
        self._page_index["handsup"] = self.pages.addWidget(hands_page)

        # Help: el selector de funciones y sus comandos de voz
        help_page = QWidget()
        column = QVBoxLayout(help_page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(12)
        column.addLayout(
            self._page_header(
                "circle-question-mark", "Help",
                "Learn how to talk to Hey Cam and use each feature.",
            )
        )
        self.help_page = HelpPage()
        column.addWidget(self.help_page, 1)
        self._page_index["help"] = self.pages.addWidget(help_page)

        # Smart Grouping: aloja el panel privado de grupos
        grouping_page = QWidget()
        column = QVBoxLayout(grouping_page)
        column.setContentsMargins(36, 24, 36, 20)
        column.setSpacing(12)
        column.addLayout(
            self._page_header(
                "users", "Smart Grouping", "Create balanced groups based on student levels."
            )
        )
        self.grouping_host = QVBoxLayout()
        column.addLayout(self.grouping_host, 1)
        self._page_index["grouping"] = self.pages.addWidget(grouping_page)

        # Vocabulary Flow: aloja el panel privado del vocabulario (largo,
        # por eso va dentro de un area con scroll)
        vocabulary_page = QWidget()
        column = QVBoxLayout(vocabulary_page)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(12)
        column.addLayout(
            self._page_header(
                "book-open", "Vocabulary Flow",
                "Manage vocabulary, practice options and your Q10 summary.",
            )
        )
        self.vocabulary_scroll = QScrollArea()
        self.vocabulary_scroll.setWidgetResizable(True)
        self.vocabulary_scroll.setFrameShape(QFrame.NoFrame)
        self.vocabulary_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        column.addWidget(self.vocabulary_scroll, 1)
        self._page_index["vocabulary"] = self.pages.addWidget(vocabulary_page)

        # Leaderboard: aloja la lista y los controles del seguimiento
        leaderboard_page = QWidget()
        column = QVBoxLayout(leaderboard_page)
        column.setContentsMargins(36, 28, 36, 32)
        column.setSpacing(18)
        column.addLayout(self._page_tabs("leaderboard"))
        column.addLayout(
            self._page_header(
                "trophy", "Leaderboard", "Track participation and manage your class."
            )
        )
        self.leaderboard_scroll = QScrollArea()
        self.leaderboard_scroll.setWidgetResizable(True)
        self.leaderboard_scroll.setFrameShape(QFrame.NoFrame)
        self.leaderboard_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        column.addWidget(self.leaderboard_scroll, 1)
        self._page_index["leaderboard"] = self.pages.addWidget(leaderboard_page)

        # Rewards: los premios del Reward time (solo para el profesor)
        rewards_page = QWidget()
        column = QVBoxLayout(rewards_page)
        column.setContentsMargins(36, 24, 36, 20)
        column.setSpacing(12)
        column.addLayout(self._page_tabs("rewards"))
        column.addLayout(
            self._page_header(
                "gift", "Rewards",
                "Manage your reward options and choose the next class reward.",
            )
        )
        self.rewards_scroll = QScrollArea()
        self.rewards_scroll.setWidgetResizable(True)
        self.rewards_scroll.setFrameShape(QFrame.NoFrame)
        self.rewards_scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        column.addWidget(self.rewards_scroll, 1)
        self._page_index["rewards"] = self.pages.addWidget(rewards_page)

        # Class Flow: la clase en marcha, solo para el profesor
        self.class_page = ClassFlowPage()
        self.class_page.on_action = self._on_class_action
        self.class_page.on_show_toggle = self._flip_class_flow_shown
        self._page_index["classflow"] = self.pages.addWidget(
            self._class_flow_with_tabs(self.class_page, self.phone_page)
        )

        # Settings: dos tarjetas (voz y audio / lo que ven los estudiantes);
        # es largo, por eso va dentro de un área con scroll
        settings_page = QScrollArea()
        settings_page.setWidgetResizable(True)
        settings_page.setFrameShape(QFrame.NoFrame)
        settings_page.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        settings_page.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QScrollArea > QWidget > QWidget { background: transparent; }"
        )
        settings_body = QWidget()
        settings_body.setObjectName("settingsBody")
        settings_body.setStyleSheet(SETTINGS_STYLE)
        column = QVBoxLayout(settings_body)
        column.setContentsMargins(36, 32, 36, 32)
        column.setSpacing(14)
        column.addLayout(
            self._page_header(
                "settings", "Settings",
                "Configure voice, audio and what is shown to students.",
            )
        )

        voice_card = self._settings_card(
            "mic", "Voice & Audio", "Set up the voice recognition and audio options."
        )
        self.settings_card_layout = voice_card.layout()
        screen_button = QPushButton("Choose Classroom Display...")
        screen_button.setObjectName("lbSecondary")
        screen_button.setCursor(Qt.PointingHandCursor)
        screen_button.setIcon(icons.icon("monitor", theme.CREAM, 18))
        screen_button.clicked.connect(lambda: self._open("screen"))
        screen_row = QHBoxLayout()
        screen_row.addStretch(1)
        screen_row.addWidget(screen_button)
        self.settings_card_layout.addLayout(screen_row)
        column.addWidget(voice_card)
        # Espacio para tarjetas que se agregan desde afuera (Phone Notes)
        self.extra_settings = QVBoxLayout()
        self.extra_settings.setSpacing(14)
        column.addLayout(self.extra_settings)

        display_card = self._settings_card(
            "monitor", "Display Settings",
            "Choose what students see on the projected screen. Hiding an "
            "option won't stop it from working.",
        )
        card_layout = display_card.layout()
        for key, title, text, locked, icon_name in DISPLAY_ROWS:
            card_layout.addWidget(self._display_row(key, title, text, locked, icon_name))
        reset_row = QHBoxLayout()
        reset_row.setSpacing(12)
        reset_button = QPushButton("Reset positions")
        reset_button.setObjectName("lbSecondary")
        reset_button.setCursor(Qt.PointingHandCursor)
        reset_button.setIcon(icons.icon("refresh-cw", theme.CREAM, 16))
        reset_button.clicked.connect(self._on_reset_positions)
        reset_row.addWidget(reset_button)
        self.reset_note = QLabel(
            "Puts the ticket strip and the vocabulary widget back in their "
            "usual place on the classroom screen."
        )
        self.reset_note.setObjectName("setText")
        self.reset_note.setWordWrap(True)
        reset_row.addWidget(self.reset_note, 1)
        card_layout.addLayout(reset_row)
        column.addWidget(display_card)
        column.addStretch(1)
        settings_page.setWidget(settings_body)
        self._page_index["settings"] = self.pages.addWidget(settings_page)

    def _settings_card(self, icon_name, title, subtitle):
        """Una tarjeta de Settings con su encabezado: icono, titulo y una
        linea que explica. El contenido se agrega a su layout."""
        card = QFrame()
        card.setObjectName("setCard")
        card.setAttribute(Qt.WA_StyledBackground, True)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(12)
        icon = QLabel()
        icon.setPixmap(icons.icon(icon_name, theme.TEAL_BRIGHT, 28).pixmap(28, 28))
        icon.setFixedSize(28, 28)
        head.addWidget(icon, 0, Qt.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        name = QLabel(title)
        name.setObjectName("setCardTitle")
        texts.addWidget(name)
        sub = QLabel(subtitle)
        sub.setObjectName("setText")
        sub.setWordWrap(True)
        texts.addWidget(sub)
        head.addLayout(texts, 1)
        layout.addLayout(head)
        return card

    def _display_row(self, key, title, text, locked, icon_name):
        row = QFrame()
        row.setObjectName("setRow")
        row.setAttribute(Qt.WA_StyledBackground, True)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(14, 8, 16, 8)
        layout.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(icons.icon(icon_name, theme.CREAM, 24).pixmap(24, 24))
        icon.setFixedSize(24, 24)
        layout.addWidget(icon)
        labels = QVBoxLayout()
        labels.setSpacing(0)
        name = QLabel(title)
        name.setObjectName("setRowTitle")
        detail = QLabel(text)
        detail.setObjectName("setText")
        detail.setWordWrap(True)
        labels.addWidget(name)
        labels.addWidget(detail)
        layout.addLayout(labels, 1)

        toggle = Switch()
        toggle.setChecked(True)
        toggle.setEnabled(not locked)
        toggle.setFixedWidth(120)
        self._refresh_toggle(toggle)
        toggle.toggled.connect(
            lambda checked, k=key, b=toggle: self._on_toggled(k, b, checked)
        )
        self._toggles[key] = toggle
        layout.addWidget(toggle)
        return row

    def _refresh_toggle(self, toggle):
        toggle.setText("Visible" if toggle.isChecked() else "Hidden")

    def _on_toggled(self, key, toggle, checked):
        self._refresh_toggle(toggle)
        if key == "show_class_flow_to_students":
            self.class_page.set_shown(checked)
        if self.on_display_changed is not None:
            self.on_display_changed(key, checked)

    def _on_reset_positions(self):
        if self.on_reset_positions is not None:
            self.on_reset_positions()
        self.reset_note.setText(
            "Done: the ticket strip and the vocabulary widget are back in "
            "their place."
        )

    def _page_header(self, icon_name, title, subtitle):
        """El encabezado de una página: icono, título y una línea que explica."""
        row = QHBoxLayout()
        row.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(
            icons.icon(icon_name, theme.TEAL_BRIGHT, HEADER_ICON_PX).pixmap(
                HEADER_ICON_PX, HEADER_ICON_PX
            )
        )
        icon.setFixedSize(HEADER_ICON_PX, HEADER_ICON_PX)
        row.addWidget(icon, 0, Qt.AlignVCenter)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(self._heading(title))
        note = QLabel(subtitle)
        note.setObjectName("pageSubtitle")
        texts.addWidget(note)
        row.addLayout(texts, 1)
        return row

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
        self.brand_icon.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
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
        self._labels.pop(self.collapse_button, None)  # solo icono
        self.collapse_button.setText("")
        self.collapse_button.setFixedSize(44, 40)
        self.collapse_button.clicked.connect(self.toggle_collapsed)
        column.addWidget(self.collapse_button, 0, Qt.AlignRight)

        # El grupo con el que se trabaja: se ve desde cualquier pagina
        self.group_caption = QLabel("Group selection")
        self.group_caption.setObjectName("groupCaption")
        column.addWidget(self.group_caption)
        self.group_chip = QPushButton()
        self.group_chip.clicked.connect(self._open_group_menu)
        self.group_chip.setObjectName("groupChip")
        self.group_chip.setCursor(Qt.PointingHandCursor)
        self.group_chip.setFocusPolicy(Qt.NoFocus)
        self.group_chip.setIcon(icons.icon("users", theme.CREAM, ICON_PX))
        self.group_chip.setIconSize(QSize(ICON_PX, ICON_PX))
        # El lapiz va dentro del boton, a la derecha: edita el grupo activo
        self.chip_pencil = QPushButton()
        self.chip_pencil.setObjectName("chipPencil")
        self.chip_pencil.setFixedSize(30, 30)
        self.chip_pencil.setCursor(Qt.PointingHandCursor)
        self.chip_pencil.setFocusPolicy(Qt.NoFocus)
        self.chip_pencil.setIcon(icons.icon("pencil", theme.CREAM, 15))
        self.chip_pencil.setToolTip("Edit this group and its students")
        self.chip_pencil.clicked.connect(self._edit_active_group)
        chip_holder = QWidget()
        chip_grid = QGridLayout(chip_holder)
        chip_grid.setContentsMargins(0, 0, 0, 0)
        chip_grid.addWidget(self.group_chip, 0, 0)
        chip_grid.addWidget(
            self.chip_pencil, 0, 0, Qt.AlignRight | Qt.AlignVCenter
        )
        chip_grid.setColumnMinimumWidth(0, 0)
        column.addWidget(chip_holder)
        column.addSpacing(4)
        column.addWidget(self._divider())
        column.addSpacing(4)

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
            subs = [sub for sub in SUB_TOOLS if sub[0] == key]
            if subs:
                column.addWidget(self._with_chevron(key, button))
            else:
                column.addWidget(button)
            for parent, sub_key, sub_label, sub_icon in subs:
                column.addWidget(self._sub_row(parent, sub_key, sub_label, sub_icon))
        self._group.idClicked.connect(self.pages.setCurrentIndex)
        self._group.idClicked.connect(self._on_page_chosen)

        column.addStretch(1)
        column.addWidget(self._divider())
        column.addSpacing(4)

        # Ajustes, ayuda y minimizar
        for key, label, icon_name in FOOTER:
            button = self._button("footer", label, icon_name)
            if key in ("settings", "help"):
                button.setCheckable(True)
                self._group.addButton(button, self._page_index[key])
                self._nav[key] = button
            elif key == "minimize":
                button.clicked.connect(self.showMinimized)
            else:
                button.clicked.connect(
                    lambda checked=False, k=key: self._open(k)
                )
            column.addWidget(button)
        return sidebar

    def _divider(self):
        """Una linea fina que separa el grupo, las herramientas y los ajustes."""
        line = QFrame()
        line.setObjectName("sideLine")
        line.setAttribute(Qt.WA_StyledBackground, True)
        line.setFixedHeight(2)
        return line

    def _with_chevron(self, key, button):
        """El botón de una herramienta con una flecha encima, a la derecha, que
        despliega o recoge su subsección."""
        holder = QWidget()
        grid = QGridLayout(holder)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(button, 0, 0)
        arrow = QPushButton()
        arrow.setObjectName("chevron")
        arrow.setFixedSize(32, 32)
        arrow.setCursor(Qt.PointingHandCursor)
        arrow.setFocusPolicy(Qt.NoFocus)
        arrow.clicked.connect(lambda checked=False, k=key: self._toggle_group(k))
        grid.addWidget(arrow, 0, 0, Qt.AlignRight | Qt.AlignVCenter)
        grid.setColumnMinimumWidth(0, 0)
        self._chevrons[key] = arrow
        self._refresh_chevron(key)
        return holder

    def _sub_row(self, parent, key, label, icon_name):
        """El botón de una subsección, un poco hacia la derecha. Empieza oculto."""
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(SUB_INDENT, 0, 0, 0)
        layout.setSpacing(0)
        button = self._button("subnav", label, icon_name)
        button.setCheckable(True)
        self._group.addButton(button, self._page_index[key])
        self._nav[key] = button
        layout.addWidget(button)
        row.setVisible(False)
        self._sub_rows[key] = (parent, row, layout)
        return row

    def _refresh_chevron(self, key):
        arrow = self._chevrons[key]
        name = "chevron-down" if key in self._open_groups else "chevron-right"
        arrow.setIcon(icons.icon(name, theme.CREAM, CHEVRON_PX))
        arrow.setIconSize(QSize(CHEVRON_PX, CHEVRON_PX))
        arrow.setToolTip("Hide" if key in self._open_groups else "Show more")

    def _toggle_group(self, key, open_=None):
        """Despliega o recoge las subsecciones de una herramienta."""
        if open_ is None:
            open_ = key not in self._open_groups
        if open_:
            self._open_groups.add(key)
        else:
            self._open_groups.discard(key)
        for _sub, (parent, row, _layout) in self._sub_rows.items():
            if parent == key:
                row.setVisible(open_)
        self._refresh_chevron(key)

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
        self.settings_card_layout.insertWidget(1, voice_widget)
        self.settings_card_layout.insertWidget(2, microphone_widget)

    def _page_tabs(self, active):
        """Pestanas Leaderboard | Rewards, arriba de cada una de esas paginas."""
        row = QHBoxLayout()
        row.setSpacing(8)
        for label, key in (("Leaderboard", "leaderboard"), ("Rewards", "rewards")):
            button = QPushButton(label)
            button.setCursor(Qt.PointingHandCursor)
            button.setProperty("active", key == active)
            button.setStyleSheet(
                f"QPushButton {{ color: {theme.CREAM}; background: {theme.PANEL_CARD};"
                f" border: 2px solid {theme.PANEL_LINE}; border-radius: 16px;"
                " padding: 6px 18px; font-size: 14px; font-weight: bold; }"
                f"QPushButton[active=\"true\"] {{ background: {theme.TEAL};"
                f" border-color: {theme.TEAL_BRIGHT}; }}"
            )
            button.clicked.connect(lambda checked=False, k=key: self.show_page(k))
            row.addWidget(button)
        row.addStretch(1)
        return row

    def _class_flow_with_tabs(self, class_page, phone_page):
        """Class Flow con dos pestanas: la clase y Phone Notes (las notas de
        observacion son parte de la clase)."""
        wrapper = QWidget()
        outer = QVBoxLayout(wrapper)
        outer.setContentsMargins(0, 18, 0, 0)
        outer.setSpacing(0)
        tabs = QHBoxLayout()
        tabs.setContentsMargins(36, 0, 36, 0)
        tabs.setSpacing(8)
        self.class_tabs = QStackedWidget()
        self.class_tabs.addWidget(class_page)
        self.class_tabs.addWidget(phone_page)
        group = QButtonGroup(wrapper)
        group.setExclusive(True)
        self._class_tab_buttons = {}
        for position, (key, label) in enumerate(
            (("class", "Class"), ("phone", "Phone Notes"))
        ):
            button = QPushButton(label)
            button.setCheckable(True)
            button.setCursor(Qt.PointingHandCursor)
            button.setStyleSheet(
                f"QPushButton {{ color: {theme.CREAM}; background: {theme.PANEL_CARD};"
                f" border: 2px solid {theme.PANEL_LINE}; border-radius: 16px;"
                " padding: 6px 18px; font-size: 14px; font-weight: bold; }"
                f"QPushButton:checked {{ background: {theme.TEAL}; border-color: {theme.TEAL_BRIGHT}; }}"
            )
            button.clicked.connect(
                lambda checked=False, p=position: self.class_tabs.setCurrentIndex(p)
            )
            group.addButton(button)
            tabs.addWidget(button)
            self._class_tab_buttons[key] = button
        self._class_tab_buttons["class"].setChecked(True)
        tabs.addStretch(1)
        outer.addLayout(tabs)
        outer.addWidget(self.class_tabs, 1)   # las paginas traen su propio margen
        return wrapper

    def show_class_tab(self, key):
        """Abre Class Flow en su pestana 'class' o 'phone'."""
        position = {"class": 0, "phone": 1}.get(key, 0)
        self.class_tabs.setCurrentIndex(position)
        button = self._class_tab_buttons.get(key)
        if button is not None:
            button.setChecked(True)
        self.show_page("classflow")

    def host_phone_notes(self, card):
        """Aloja la tarjeta de Phone Notes en su pagina (una sola vez)."""
        self.phone_card = card
        card.set_header_visible(False)   # el titulo ya esta en la pagina
        self.phone_host.addWidget(card)
        self.refresh_group_chip()

    def host_hands_up(self, card):
        """Aloja la tarjeta de Hands Up en su pagina (una sola vez)."""
        self.hands_host.addWidget(card)

    def host_settings_card(self, card):
        """Agrega una tarjeta a Settings, debajo de Voice & Audio."""
        self.extra_settings.addWidget(card)

    def set_display_options(self, values):
        """Pone los interruptores de Display Settings sin avisar al exterior."""
        for key, value in values.items():
            toggle = self._toggles.get(key)
            if toggle is None:
                continue
            toggle.blockSignals(True)
            toggle.setChecked(bool(value))
            toggle.blockSignals(False)
            self._refresh_toggle(toggle)
        shown = self._toggles.get("show_class_flow_to_students")
        if shown is not None:
            self.class_page.set_shown(shown.isChecked())

    def _reveal(self, key):
        """Si se va a una subsección, su herramienta se despliega para verla."""
        entry = self._sub_rows.get(key)
        if entry is not None and not self._collapsed:
            self._toggle_group(entry[0], True)

    # ---------- grupo activo ----------

    def refresh_group_chip(self):
        """Pone en el boton el grupo activo (y lo bloquea con una clase en
        marcha: esa clase es de su grupo)."""
        data = self.on_groups_needed() if self.on_groups_needed is not None else None
        groups, active, locked = data if data else ([], None, False)
        names = dict(groups)
        self._chip_names = names
        self._set_chip_name(names.get(active, "No group"))
        if self.phone_card is not None:
            self.phone_card.set_group(names.get(active, ""))
        self.group_chip.setProperty("collapsed", self._collapsed)
        self.group_chip.style().unpolish(self.group_chip)
        self.group_chip.style().polish(self.group_chip)
        self.group_chip.setEnabled(not locked)
        self.chip_pencil.setEnabled(not locked)
        self.chip_pencil.setVisible(not self._collapsed)
        self.group_caption.setVisible(not self._collapsed)
        if locked:
            self.group_chip.setToolTip(
                f"{self._chip_name}: a class is running. End it to switch groups."
            )
        else:
            self.group_chip.setToolTip(f"Working group: {self._chip_name}")
        return groups, active, locked

    def _set_chip_name(self, name):
        """Pone el nombre en el boton; si es largo, achica la letra para que
        quepa completo (y corta con ... solo si ni asi cabe)."""
        self._chip_name = name
        if self._collapsed:
            self.group_chip.setText("")
            return
        room = max(self.group_chip.width() - 22 - 8 - 56, 90)
        size, shown = fit_text(self.group_chip.font(), name, room, 15, 11, bold=True)
        self.group_chip.setStyleSheet(f"font-size: {size}px;")
        self.group_chip.setText(shown)

    def _open_group_menu(self):
        groups, active, locked = self.refresh_group_chip()
        if locked:
            return
        menu = QMenu(self)
        for class_id, name in groups:
            action = menu.addAction(name)
            action.setCheckable(True)
            action.setChecked(class_id == active)
            action.triggered.connect(
                lambda checked=False, i=class_id: self._choose_group(i)
            )
        if groups:
            menu.addSeparator()
        new = menu.addAction("+ New group")
        new.triggered.connect(lambda checked=False: self._new_group())
        edit = menu.addAction("Edit this group\u2026")
        edit.triggered.connect(lambda checked=False: self._edit_active_group())
        menu.exec(self.group_chip.mapToGlobal(self.group_chip.rect().bottomLeft()))

    def _edit_active_group(self):
        if self.on_edit_group is not None:
            self.on_edit_group()
        self.refresh_group_chip()

    def _choose_group(self, class_id):
        # El boton cambia al instante; el resto de la app se pone al dia justo despues
        name = self._chip_names.get(class_id)
        if name is not None:
            self._set_chip_name(name)
        QTimer.singleShot(0, lambda: self._apply_group(class_id))

    def _apply_group(self, class_id):
        if self.on_group_chosen is not None:
            self.on_group_chosen(class_id)
        self.refresh_group_chip()
        # Elegir grupo es el primer paso de la clase: se sigue en Class Flow
        self.show_page("classflow")

    def _new_group(self):
        created = self.on_new_group() if self.on_new_group is not None else False
        self.refresh_group_chip()
        if created:
            self.show_page("classflow")

    def current_page_key(self):
        index = self.pages.currentIndex()
        return next((k for k, i in self._page_index.items() if i == index), None)

    def _on_page_chosen(self, index):
        self.refresh_group_chip()
        key = next((k for k, i in self._page_index.items() if i == index), None)
        if key is not None:
            self._reveal(key)
        if key is not None and self.on_page_shown is not None:
            self.on_page_shown(key)

    def show_page(self, key):
        """Muestra el panel en una de sus paginas (por ejemplo, desde la voz)."""
        index = self._page_index.get(key)
        if index is None:
            return
        self._reveal(key)
        button = self._nav.get(PARENT_PAGE.get(key, key))
        if button is not None:
            button.setChecked(True)
        self.pages.setCurrentIndex(index)
        self._on_page_chosen(index)
        self.present()

    def host_grouping(self, widget):
        """Aloja el panel de grupos en su pagina (una sola vez)."""
        if self._grouping_hosted:
            return
        self.grouping_host.addWidget(widget)
        widget.show()
        self._grouping_hosted = True

    def set_help_categories(self, categories):
        """Las categorias de comandos de voz que muestra la pagina Help."""
        self.help_page.set_categories(categories)

    def show_help(self, key=None):
        """Abre la pagina Help (en una funcion, si se indica)."""
        if key is not None:
            self.help_page.show_category(key)
        self.show_page("help")

    def host_leaderboard(self, widget):
        """Aloja la lista del seguimiento en su pagina (una sola vez)."""
        if self._leaderboard_hosted:
            return
        self.leaderboard_scroll.setWidget(widget)
        widget.show()
        self._leaderboard_hosted = True

    def host_rewards(self, widget):
        """Aloja la pagina de premios (una sola vez)."""
        if self._rewards_hosted:
            return
        self.rewards_scroll.setWidget(widget)
        widget.show()
        self._rewards_hosted = True

    def host_vocabulary(self, widget):
        """Aloja el panel de vocabulario en su pagina (una sola vez)."""
        if self._vocabulary_hosted:
            return
        self.vocabulary_scroll.setWidget(widget)
        widget.show()
        self._vocabulary_hosted = True

    def host_class_setup(self, view):
        """Aloja la preparacion de la clase en la pagina Class Flow."""
        self.class_page.host_setup(view)

    def show_class_setup(self):
        """Abre el panel en Class Flow, en la vista de preparacion."""
        self.class_page.show_setup(True)
        self.show_page("classflow")

    def set_class_flow(self, view, rows, fraction):
        """La clase en marcha (view None = no hay clase)."""
        self.class_page.set_class(view, rows, fraction)

    def _on_class_action(self, name):
        if self.on_classflow_action is not None:
            self.on_classflow_action(name)

    def _flip_class_flow_shown(self):
        toggle = self._toggles["show_class_flow_to_students"]
        toggle.setChecked(not toggle.isChecked())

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
        self.refresh_group_chip()
        if not self.isVisible():
            # Se ajusta a la pantalla donde aparece: sin tapar la barra de tareas
            area = private_screen().availableGeometry()
            # Con una sola pantalla el panel comparte espacio con la franja de
            # tickets: se coloca debajo de ella para no taparla.
            reserve = 0 if has_private_screen() else strip_band(classroom_scale())
            x, y, width, height = panel_rect(
                (area.x(), area.y(), area.width(), area.height()),
                START_SIZE,
                reserve,
            )
            self.resize(max(width, MIN_SIZE[0]), max(height, MIN_SIZE[1]))
            self.move(x, y)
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
        self.refresh_group_chip()
        self.brand_icon.setAlignment(
            Qt.AlignHCenter if self._collapsed else Qt.AlignLeft
        )
        self.collapse_button.setIcon(
            icons.icon(
                "chevron-right" if self._collapsed else "panel-left-close",
                theme.CREAM,
                ICON_PX,
            )
        )
        self.collapse_button.setToolTip(
            "Expand" if self._collapsed else "Collapse"
        )
        self.sidebar.layout().setAlignment(
            self.collapse_button,
            Qt.AlignHCenter if self._collapsed else Qt.AlignRight,
        )
        for arrow in self._chevrons.values():
            arrow.setVisible(not self._collapsed)  # sin espacio para la flecha
        for _key, (_parent, row, layout) in self._sub_rows.items():
            layout.setContentsMargins(0 if self._collapsed else SUB_INDENT, 0, 0, 0)
        for button, label in self._labels.items():
            button.setText("" if self._collapsed else label)
            button.setProperty("collapsed", self._collapsed)
            button.style().unpolish(button)
            button.style().polish(button)
