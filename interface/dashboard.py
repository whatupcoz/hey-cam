import ctypes
from ctypes import wintypes

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QPainter
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from interface.command_actions import execute_timer_command
from interface.help_dialog import HelpDialog
from interface.screens import classroom_screen, set_classroom_screen
from interface.tracker_window import TrackerController
from interface.vocabulary_controller import VocabularyController
from interface.class_flow_controller import ClassFlowController
from interface.microphone_widget import MicrophoneWidget
from interface.timer_widget import TimerWidget
from interface.voice_widget import WAKE_PHRASE, VoiceWidget
from interface import theme

STYLE = """
#root { background: transparent; }
#titleBar { background-color: #12263A; }
#titleLabel { color: #FAF6EC; font-size: 14px; font-weight: bold; }
#wakeDot { color: #FF6B5E; font-size: 18px; padding-right: 6px; }

#winButton, #closeButton, #pinButton, #screenButton {
    background: transparent;
    color: #FAF6EC;
    border: none;
    font-size: 16px;
    padding: 6px 14px;
}
#winButton:hover, #pinButton:hover, #screenButton:hover {
    background-color: #2A4A66;
}
#pinButton:checked { background-color: #1F8A8A; }
#closeButton:hover { background-color: #C0392B; }

#timeLabel {
    color: #12263A;
    font-size: 64px;
    font-weight: bold;
}
#primaryButton {
    background-color: #1F8A8A;
    color: #FAF6EC;
    border: none;
    border-radius: 6px;
    padding: 10px;
    font-size: 15px;
    font-weight: bold;
}
#primaryButton:hover { background-color: #187272; }
#primaryButton:disabled { background-color: #8FB9B9; }
#secondaryButton {
    background-color: #E4DDCB;
    color: #12263A;
    border: none;
    border-radius: 6px;
    padding: 8px;
    font-size: 13px;
}
#secondaryButton:hover { background-color: #D6CDB6; }
#secondaryButton:disabled { color: #9A9484; }
#presetButton {
    background-color: transparent;
    color: #12263A;
    border: 1px solid #12263A;
    border-radius: 6px;
    padding: 6px;
    font-size: 12px;
}
#presetButton:hover { background-color: #12263A; color: #FAF6EC; }
"""
COMPACT_STYLE = f"""

#titleBar {{ background-color: transparent; }}
#timeLabel {{ color: {theme.CREAM}; }}
#winButton:hover {{ border-radius: 10px; }}
"""

def _foreground_window():
    """La ventana que tiene el teclado ahora mismo (por ejemplo, la presentación)."""
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        return user32.GetForegroundWindow()
    except Exception:
        return None


def _give_focus_back(hwnd, own_hwnd):
    """Devuelve el teclado a la ventana que lo tenía antes."""
    if not hwnd or hwnd == own_hwnd:
        return
    try:
        user32 = ctypes.windll.user32
        user32.IsWindow.argtypes = [wintypes.HWND]
        user32.SetForegroundWindow.argtypes = [wintypes.HWND]
        if user32.IsWindow(hwnd):
            user32.SetForegroundWindow(hwnd)
    except Exception:
        pass  # si Windows no lo permite, la ventana queda restaurada sin más


QWIDGETSIZE_MAX = 16777215


class Dashboard(QWidget):
    TITLE_BAR_HEIGHT = 40
    COMPACT_BAR_HEIGHT = 36
    COMPACT_SIZE = (240, 140)
    MIN_WIDTH = 480
    MIN_HEIGHT = 590
    DEFAULT_SIZE = (480, 620)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.compact = False
        self.tracker = TrackerController(self)
        self.vocabulary = VocabularyController(self, self.settings)
        self.classflow = ClassFlowController(self, lambda: self.tracker._ensure_store())
        self._full_size = self.DEFAULT_SIZE  # tamaño al salir del modo compacto

        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam")
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)  # esquinas redondeadas en compacto
        self.resize(*self.DEFAULT_SIZE)
        self.setMinimumSize(self.MIN_WIDTH, self.MIN_HEIGHT)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.title_bar = self._build_title_bar()
        layout.addWidget(self.title_bar)

        self.timer_widget = TimerWidget()
        layout.addWidget(self.timer_widget, 1)
        self.timer_widget.finished.connect(self.on_timer_finished)

        self.microphone_widget = MicrophoneWidget()
        self.voice_widget = VoiceWidget(self.microphone_widget, self.timer_widget)
        self.voice_widget.router.register("timer", self.handle_timer_command)
        self.voice_widget.router.register("window", self.handle_window_command)
        self.voice_widget.router.register("tracker", self.tracker.handle_command)
        self.voice_widget.router.register("groups", self.tracker.handle_groups_command)
        self.voice_widget.router.register("vocabulary", self.vocabulary.handle_command)
        self.voice_widget.router.register("classflow", self.classflow.handle_command)
        self.vocabulary.attach_voice(self.voice_widget)
        self.classflow.attach_voice(self.voice_widget)
        self.voice_widget.loader.loaded.connect(self.on_voice_model_loaded)
        layout.addWidget(self.voice_widget)
        layout.addWidget(self.microphone_widget)

        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 2, 2)
        grip_row.addStretch()
        self.size_grip = QSizeGrip(self)
        grip_row.addWidget(self.size_grip)
        layout.addLayout(grip_row)

        # El micrófono se guarda en el momento en que el profesor lo elige
        self.microphone_widget.device_combo.activated.connect(
            self.on_microphone_chosen
        )

        # El punto rojo del modo compacto sigue a la activación por voz
        self._dot_timer = QTimer(self)
        self._dot_timer.setInterval(300)
        self._dot_timer.timeout.connect(self._update_wake_dot)
        self._dot_timer.start()

        self.restore_settings()
        self.tracker.restore(self.settings.get("tracker"))

    def _build_title_bar(self):
        bar = QWidget()
        bar.setObjectName("titleBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(self.TITLE_BAR_HEIGHT)

        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 0, 0, 0)
        row.setSpacing(0)

        # Punto rojo: solo se ve en modo compacto con la activación encendida
        self.wake_dot = QLabel("●")
        self.wake_dot.setObjectName("wakeDot")
        self.wake_dot.setToolTip(
            "Micrófono abierto: la activación por voz está encendida"
        )
        self.wake_dot.hide()
        row.addWidget(self.wake_dot)

        self.title_label = QLabel("Hey Cam")
        self.title_label.setObjectName("titleLabel")
        row.addWidget(self.title_label)
        row.addStretch()

        self.compact_btn = QPushButton("▭")
        self.compact_btn.setObjectName("winButton")
        self.compact_btn.setToolTip("Modo compacto: solo los números")
        self.compact_btn.clicked.connect(lambda: self.set_compact(not self.compact))
        row.addWidget(self.compact_btn)

        self.screen_btn = QPushButton("🖥")
        self.screen_btn.setObjectName("screenButton")
        self.screen_btn.setToolTip("Elegir pantalla")
        self.screen_btn.clicked.connect(self.show_screen_menu)
        row.addWidget(self.screen_btn)

        self.groups_btn = QPushButton("👥")
        self.groups_btn.setObjectName("winButton")
        self.groups_btn.setToolTip("Grupos: presentes y niveles (privado del profesor)")
        self.groups_btn.clicked.connect(self.tracker.open_groups_panel)
        row.addWidget(self.groups_btn)

        self.vocabulary_btn = QPushButton("📖")
        self.vocabulary_btn.setObjectName("winButton")
        self.vocabulary_btn.setToolTip("Vocabulario: palabras de la clase (privado del profesor)")
        self.vocabulary_btn.clicked.connect(self.vocabulary.open_panel)
        row.addWidget(self.vocabulary_btn)
        self.classflow_btn = QPushButton("📋")
        self.classflow_btn.setObjectName("winButton")
        self.classflow_btn.setToolTip("Preparar la clase y empezar Class Flow")
        self.classflow_btn.clicked.connect(self.classflow.open_setup)
        row.addWidget(self.classflow_btn)

        self.tracker_btn = QPushButton("🎟")
        self.tracker_btn.setObjectName("winButton")
        self.tracker_btn.setToolTip("Seguimiento de tickets y Spanish freezes")
        self.tracker_btn.clicked.connect(self.tracker.toggle)
        row.addWidget(self.tracker_btn)

        self.help_btn = QPushButton("❓")
        self.help_btn.setObjectName("winButton")
        self.help_btn.setToolTip("Comandos de voz")
        self.help_btn.clicked.connect(self.show_help)
        row.addWidget(self.help_btn)

        self.pin_btn = QPushButton("📌")
        self.pin_btn.setObjectName("pinButton")
        self.pin_btn.setCheckable(True)
        self.pin_btn.setToolTip("Mantener siempre visible")
        self.pin_btn.toggled.connect(self.set_always_on_top)
        row.addWidget(self.pin_btn)

        self.minimize_btn = QPushButton("–")
        self.minimize_btn.setObjectName("winButton")
        self.minimize_btn.clicked.connect(self.showMinimized)
        row.addWidget(self.minimize_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("closeButton")
        self.close_btn.clicked.connect(self.close)
        row.addWidget(self.close_btn)

        # Estos elementos de la barra se ocultan en el modo compacto
        self._full_only_title_widgets = [
            self.title_label,
            self.screen_btn,
            self.help_btn,
            self.tracker_btn,
            self.groups_btn,
            self.vocabulary_btn,
            self.classflow_btn,
            self.pin_btn,
            self.minimize_btn,
            self.close_btn,
        ]
        return bar

    # ---------- modo compacto ----------

    def set_compact(self, compact):
        """Compacto: solo los números. Todo lo demás sigue funcionando."""
        if compact == self.compact:
            return
        if compact:
            self._full_size = (self.width(), self.height())
        self.compact = compact
        self._apply_compact()

    def _apply_compact(self):
        compact = self.compact
        self.setStyleSheet(STYLE + (COMPACT_STYLE if compact else ""))
        self.timer_widget.set_dark(compact)

        self.title_bar.setFixedHeight(
            self.COMPACT_BAR_HEIGHT if compact else self.TITLE_BAR_HEIGHT
        )
        for widget in self._full_only_title_widgets:
            widget.setVisible(not compact)
        if compact:
            self.compact_btn.setText("⤢")
            self.compact_btn.setToolTip("Mostrar los controles")
        else:
            self.compact_btn.setText("▭")
            self.compact_btn.setToolTip("Modo compacto: solo los números")

        # Se ocultan los botones y el campo del timer; los números se quedan
        for child in self.timer_widget.findChildren(QPushButton):
            child.setVisible(not compact)
        for child in self.timer_widget.findChildren(QLineEdit):
            child.setVisible(not compact)
        self.voice_widget.setVisible(not compact)
        self.microphone_widget.setVisible(not compact)
        self.size_grip.setVisible(not compact)
        self._update_wake_dot()

        if compact:
            self.setFixedSize(*self.COMPACT_SIZE)
        else:
            self.setMinimumSize(self.MIN_WIDTH, self.MIN_HEIGHT)
            self.setMaximumSize(QWIDGETSIZE_MAX, QWIDGETSIZE_MAX)
            self.resize(*self._full_size)
            self._keep_on_screen()

    def _update_wake_dot(self):
        self.wake_dot.setVisible(self.compact and self.voice_widget.wake_enabled)

    def _keep_on_screen(self):
        """Al expandir, evita que la ventana quede fuera de la pantalla."""
        area = self.screen().availableGeometry()
        x = min(self.x(), area.right() - self.width() + 1)
        y = min(self.y(), area.bottom() - self.height() + 1)
        self.move(max(x, area.x()), max(y, area.y()))

    # ---------- configuración guardada ----------

    def restore_settings(self):
        window = self.settings.get("window")

        # El tamaño nunca puede ser menor al mínimo ni mayor que la pantalla
        screen_area = QGuiApplication.primaryScreen().availableGeometry()
        width = min(max(window["width"], self.MIN_WIDTH), screen_area.width())
        height = min(max(window["height"], self.MIN_HEIGHT), screen_area.height())
        self._full_size = (width, height)
        self.resize(width, height)

        # La posición solo se usa si todavía cae dentro de alguna pantalla
        # (puede haberse guardado en un televisor que ya no está conectado)
        if (
            window["x"] is not None
            and window["y"] is not None
            and self._is_position_visible(window["x"], window["y"])
        ):
            self.move(window["x"], window["y"])

        if self.settings.get("always_on_top"):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            self.pin_btn.blockSignals(True)
            self.pin_btn.setChecked(True)
            self.pin_btn.blockSignals(False)

        self.timer_widget.sound_button.setChecked(self.settings.get("sound_enabled"))
        set_classroom_screen(self.settings.get("classroom_screen"))

        saved_microphone = self.settings.get("microphone")
        if saved_microphone:
            combo = self.microphone_widget.device_combo
            position = combo.findData(saved_microphone)
            if position >= 0:
                combo.setCurrentIndex(position)

        if self.settings.get("compact"):
            self.set_compact(True)

    def _is_position_visible(self, x, y):
        # Un punto de la barra de título debe quedar dentro de alguna pantalla
        point = QPoint(x + 60, y + self.TITLE_BAR_HEIGHT // 2)
        return any(
            screen.availableGeometry().contains(point)
            for screen in QGuiApplication.screens()
        )

    def on_microphone_chosen(self, index):
        name = self.microphone_widget.device_combo.itemData(index)
        if name:
            self.settings.set("microphone", name)
            self.settings.save()

    def save_settings(self):
        geometry = self.normalGeometry()  # sirve aunque esté minimizada
        # En modo compacto se guarda el tamaño completo, no el pequeño
        if self.compact:
            width, height = self._full_size
        else:
            width, height = geometry.width(), geometry.height()
        self.settings.set(
            "window",
            {"x": geometry.x(), "y": geometry.y(), "width": width, "height": height},
        )
        self.settings.set("compact", self.compact)
        self.settings.set("always_on_top", self.pin_btn.isChecked())
        self.settings.set("sound_enabled", self.timer_widget.sound_enabled)
        if not self.settings.save():
            print(self.settings.problem)

    # ---------- ventana ----------

    def on_timer_finished(self):
        """Si el timer termina con la ventana minimizada, la trae de vuelta
        sin quitarle el teclado a la ventana que lo tenía (la presentación)."""
        if not self.isMinimized():
            return
        previous = _foreground_window()
        self.showNormal()
        self.raise_()
        if previous:
            own = int(self.winId())
            # Un instante después, cuando Windows ya terminó de activar la ventana
            QTimer.singleShot(150, lambda: _give_focus_back(previous, own))

    def on_voice_model_loaded(self, recognizer):
        """Cuando el modelo de voz termina de cargar, el vocabulario revisa
        cuáles de sus palabras se pueden decir."""
        self.vocabulary.on_voice_model_ready()

    def handle_timer_command(self, command):
        return execute_timer_command(self.timer_widget, command)

    def handle_window_command(self, command):
        action = command.action
        if action == "window.hide":
            self.showMinimized()
            return "Ventana minimizada"
        if action == "window.show":
            self.showNormal()
            self.raise_()
            self.activateWindow()
            return "Ventana visible"
        if action == "window.compact":
            self.set_compact(True)
            return "Modo compacto"
        if action == "window.full":
            if self.isMinimized():
                self.showNormal()
            self.set_compact(False)
            return "Controles visibles"
        return None

    def choose_classroom_screen(self, screen):
        set_classroom_screen(screen.name())
        self.settings.set("classroom_screen", screen.name())
        self.settings.save()

    def show_help(self):
        # La ventana de ayuda se crea una vez y se reutiliza
        if not hasattr(self, "help_dialog"):
            self.help_dialog = HelpDialog(self, WAKE_PHRASE)
        self.help_dialog.show()
        self.help_dialog.raise_()
        self.help_dialog.activateWindow()

    def set_always_on_top(self, enabled):
        # Cambiar este flag oculta la ventana, por eso hay que mostrarla de nuevo
        self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
        self.show()

    def show_screen_menu(self):
        # Se lee la lista de pantallas cada vez, por si el usuario
        # conectó o desconectó un televisor mientras la app estaba abierta
        menu = QMenu(self)
        header = menu.addAction("Mover Hey Cam a:")
        header.setEnabled(False)  # solo es un título, en gris
        screens = QGuiApplication.screens()
        primary = QGuiApplication.primaryScreen()
        current = self.screen()

        for number, screen in enumerate(screens, start=1):
            size = screen.size()
            label = f"Pantalla {number}"
            if screen == primary:
                label += " (principal)"
            label += f" - {size.width()}x{size.height()}"

            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(screen == current)
            action.triggered.connect(
                lambda checked=False, target=screen: self.move_to_screen(target)
            )

        menu.addSeparator()
        classroom_menu = menu.addMenu("Pantalla del aula (marcador, mensajes y grupos)")
        current_classroom = classroom_screen()
        for number, screen in enumerate(screens, start=1):
            size = screen.size()
            action = classroom_menu.addAction(
                f"Pantalla {number} - {size.width()}x{size.height()}"
            )
            action.setCheckable(True)
            action.setChecked(screen.name() == current_classroom.name())
            action.triggered.connect(
                lambda checked=False, target=screen: self.choose_classroom_screen(target)
            )

        below_button = QPoint(0, self.screen_btn.height())
        menu.exec(self.screen_btn.mapToGlobal(below_button))

    def move_to_screen(self, screen):
        # Centra la ventana en la pantalla elegida
        area = screen.availableGeometry()
        x = area.x() + (area.width() - self.width()) // 2
        y = area.y() + (area.height() - self.height()) // 2
        self.move(x, y)

    def closeEvent(self, event):
        # Guarda la configuración, suelta el micrófono y espera a los hilos
        self.settings.set("tracker", self.tracker.state())
        self.classflow.close()
        self.tracker.close()
        self.vocabulary.close()
        self.save_settings()
        self.voice_widget.shutdown()
        self.microphone_widget.shutdown()
        super().closeEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        if self.compact:
            theme.paint_card(painter, self.rect())  # navy, borde teal, redondeado
        else:
            painter.fillRect(self.rect(), theme.color(theme.CREAM))

    def mousePressEvent(self, event):
        # Arrastrar la ventana: desde la barra de título, o desde cualquier
        # parte (los números) en modo compacto
        if event.button() == Qt.LeftButton and (
            self.compact or event.position().y() <= self.TITLE_BAR_HEIGHT
        ):
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)