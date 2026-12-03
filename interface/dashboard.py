import ctypes
import time
from ctypes import wintypes

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from interface.command_actions import execute_timer_command
from interface.help_dialog import HelpDialog
from interface.hey_cam_badge import HeyCamBadge
from interface.screens import classroom_screen, set_classroom_screen
from interface.tracker_window import TrackerController
from interface.vocabulary_controller import VocabularyController
from interface.class_flow_controller import ClassFlowController
from interface.microphone_widget import MicrophoneWidget
from interface.pill_bar import PillBar
from interface.teacher_panel import TeacherPanel
from interface.timer_widget import TimerWidget, format_time
from interface.voice_widget import WAKE_PHRASE, VoiceWidget
from core import pill_bar as pb
from modules.timer.timer_logic import CountdownTimer

STYLE = """
#root { background-color: #FAF6EC; }
#titleBar { background-color: #12263A; }
#titleLabel { color: #FAF6EC; font-size: 14px; font-weight: bold; }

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
    MIN_WIDTH = 480
    MIN_HEIGHT = 590
    DEFAULT_SIZE = (480, 620)
    SWAP_SECONDS = 0.28   # fundido entre la insignia y el timer
    SWAP_FRAME_MS = 16

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.tracker = TrackerController(self)
        self.vocabulary = VocabularyController(self, self.settings)
        self.classflow = ClassFlowController(self, lambda: self.tracker._ensure_store())

        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowTitle("Hey Cam")
        self.setWindowFlags(Qt.FramelessWindowHint)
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

        self.restore_settings()
        self.tracker.restore(self.settings.get("tracker"))
        self._build_pill_bar()

    def _build_title_bar(self):
        bar = QWidget()
        bar.setObjectName("titleBar")
        bar.setAttribute(Qt.WA_StyledBackground, True)
        bar.setFixedHeight(self.TITLE_BAR_HEIGHT)

        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 0, 0, 0)
        row.setSpacing(0)

        self.title_label = QLabel("Hey Cam")
        self.title_label.setObjectName("titleLabel")
        row.addWidget(self.title_label)
        row.addStretch()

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

        return bar

    # ---------- barra de píldoras ----------

    def _build_pill_bar(self):
        self._ui_hidden = False  # ocultado con la voz (hide)
        self._swap = 0.0         # 0 = se ve la insignia, 1 = se ve el timer
        self._swap_target = 0.0
        self._swap_last = time.monotonic()
        self._swap_timer = QTimer(self)
        self._swap_timer.setInterval(self.SWAP_FRAME_MS)
        self._swap_timer.timeout.connect(self._swap_tick)
        self.badge = HeyCamBadge()
        self.teacher_panel = TeacherPanel()
        self.layout().removeWidget(self.timer_widget)
        self.teacher_panel.host_timer(self.timer_widget)
        self.layout().removeWidget(self.voice_widget)
        self.layout().removeWidget(self.microphone_widget)
        self.teacher_panel.host_settings(
            self.voice_widget, self.microphone_widget
        )
        self.teacher_panel.on_open = self._on_panel_open
        self.teacher_panel.on_classflow_action = self._on_classflow_action
        self.classflow.on_view = self.teacher_panel.set_class_flow
        self._show_timer = self.settings.get("show_timer_to_students")
        self.teacher_panel.set_display_options(
            {
                "show_timer_to_students": self._show_timer,
                "show_vocabulary_to_students": self.settings.get(
                    "show_vocabulary_to_students"
                ),
                "show_class_flow_to_students": self.settings.get(
                    "show_class_flow_to_students"
                ),
            }
        )
        self.teacher_panel.on_display_changed = self._on_display_changed
        self.vocabulary.set_presenting(
            self.settings.get("show_vocabulary_to_students")
        )
        self.classflow.set_presenting(
            self.settings.get("show_class_flow_to_students")
        )
        self.badge.on_click = self.teacher_panel.toggle
        self.pill_mode = pb.TimerPillMode()
        self._pill_duration = self.timer_widget.timer.duration
        self.pill_bar = PillBar()
        self.pill_bar.set_tools_visible(False)
        self.pill_bar.on_click = self._on_pill_click
        self.timer_widget.time_set.connect(self.pill_mode.arm)
        self.timer_widget.cleared.connect(self.pill_mode.disarm)

        self._pill_timer = QTimer(self)
        self._pill_timer.setInterval(100)
        self._pill_timer.timeout.connect(self._update_pill_bar)
        self._pill_timer.start()

        self.badge.reposition()
        self.pill_bar.reposition()  # mismo sitio que la insignia: se turnan
        self._update_pill_bar()

    def _update_pill_bar(self):
        timer = self.timer_widget.timer
        if timer.duration != self._pill_duration:  # tiempo fijado con la voz
            self._pill_duration = timer.duration
            self.pill_mode.arm()
        state = timer.state
        mode = self.pill_mode.update(state, time.monotonic())
        low = state == CountdownTimer.RUNNING and timer.remaining() <= 60
        # El timer solo se ve cuando hay un tiempo puesto o corriendo
        want = (
            not self._ui_hidden and self._show_timer and mode == pb.LARGE
        )
        self._swap_target = 1.0 if want else 0.0
        if self._swap != self._swap_target and not self._swap_timer.isActive():
            self._swap_last = time.monotonic()
            self._swap_timer.start()
        # Mientras se desvanece, conserva su tamaño grande (no se encoge)
        bar_mode = pb.LARGE if (want or self._swap > 0.0) else pb.SMALL
        self.pill_bar.set_timer(format_time(timer.remaining()), bar_mode, state, low)
        listening = self.voice_widget.wake_enabled
        self.badge.set_listening(listening)
        self.teacher_panel.set_listening(listening)
        self._apply_swap()

    def _swap_tick(self):
        now = time.monotonic()
        step = max(0.0, now - self._swap_last) / self.SWAP_SECONDS
        self._swap_last = now
        if self._swap < self._swap_target:
            self._swap = min(self._swap_target, self._swap + step)
        else:
            self._swap = max(self._swap_target, self._swap - step)
        self._apply_swap()
        if self._swap == self._swap_target:
            self._swap_timer.stop()
            if self._swap == 0.0:
                self.pill_bar.collapse_now()  # listo para la próxima vez

    def _apply_swap(self):
        """Fundido cruzado: la insignia sale mientras el timer entra."""
        if self._ui_hidden:
            for widget in (self.badge, self.pill_bar):
                if widget.isVisible():
                    widget.hide()
            return
        t = pb.ease(self._swap)
        self.pill_bar.setWindowOpacity(t)
        self.badge.setWindowOpacity(1.0 - t)
        if (t > 0.0) != self.pill_bar.isVisible():
            self.pill_bar.setVisible(t > 0.0)
        if (t < 1.0) != self.badge.isVisible():
            self.badge.setVisible(t < 1.0)

    def _on_display_changed(self, key, value):
        """Display Settings: qué ven los estudiantes. Se recuerda."""
        self.settings.set(key, value)
        self.settings.save()
        if key == "show_timer_to_students":
            self._show_timer = value
        elif key == "show_vocabulary_to_students":
            self.vocabulary.set_presenting(value)
        elif key == "show_class_flow_to_students":
            self.classflow.set_presenting(value)

    def _on_classflow_action(self, name):
        """Botones de la página de Class Flow del panel."""
        if name == "pause":
            self.classflow.toggle_pause()
        elif name == "skip":
            self.classflow.skip_stage()
        elif name == "end":
            self.classflow.end_class()
        elif name == "setup":
            self.classflow.open_setup()

    def _on_panel_open(self, key):
        """Herramientas del panel que todavía abren su ventana de siempre."""
        if key == "classflow":
            self.classflow.open_setup()
        elif key == "quit":
            self.close()  # guarda y suelta todo, como la ✕ de antes
            QGuiApplication.quit()
        elif key == "screen":
            self.show_screen_menu()
        elif key == "help":
            self.show_help()
        else:
            name = {"leaderboard": "tickets", "grouping": "groups"}.get(key, key)
            self._on_pill_click(name)

    def _on_pill_click(self, name):
        if name == "timer":
            self.timer_widget.toggle()
        elif name == "tickets":
            self.tracker.toggle()
        elif name == "groups":
            panel = self.tracker.groups_panel
            if panel is not None and panel.isVisible():
                panel.hide()
            else:
                self.tracker.open_groups_panel()
        elif name == "vocabulary":
            panel = self.vocabulary.panel
            if panel is not None and panel.isVisible():
                panel.hide()
            else:
                self.vocabulary.open_panel()
        elif name == "settings":
            self.toggle_settings()

    def toggle_settings(self):
        """El panel con todos los controles: se abre y se cierra desde el ⚙."""
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show_settings()

    def show_settings(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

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
        self.settings.set(
            "window",
            {
                "x": geometry.x(),
                "y": geometry.y(),
                "width": geometry.width(),
                "height": geometry.height(),
            },
        )
        self.settings.set("always_on_top", self.pin_btn.isChecked())
        self.settings.set("sound_enabled", self.timer_widget.sound_enabled)
        if not self.settings.save():
            print(self.settings.problem)

    # ---------- ventana ----------

    def on_timer_finished(self):
        """Si el tiempo termina con la barra oculta (hide timer), la trae de
        vuelta; el parpadeo se ve sin quitarle el teclado a nadie."""
        self._ui_hidden = False
        self._update_pill_bar()

    def on_voice_model_loaded(self, recognizer):
        """Cuando el modelo de voz termina de cargar, el vocabulario revisa
        cuáles de sus palabras se pueden decir."""
        self.vocabulary.on_voice_model_ready()

    def handle_timer_command(self, command):
        return execute_timer_command(self.timer_widget, command)

    def handle_window_command(self, command):
        action = command.action
        if action == "window.hide":
            self._ui_hidden = True
            self.teacher_panel.hide()
            self.badge.hide()
            self.pill_bar.hide()
            self.hide()
            return "Barra oculta"
        if action == "window.show":
            self._ui_hidden = False
            self._update_pill_bar()
            return "Barra visible"
        if action == "window.compact":
            self.hide()
            return "Ajustes ocultos"
        if action == "window.full":
            self.show_settings()
            return "Ajustes visibles"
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

        menu.exec(QCursor.pos())

    def move_to_screen(self, screen):
        # Centra la ventana en la pantalla elegida
        area = screen.availableGeometry()
        x = area.x() + (area.width() - self.width()) // 2
        y = area.y() + (area.height() - self.height()) // 2
        self.move(x, y)

    def closeEvent(self, event):
        # Guarda la configuración, suelta el micrófono y espera a los hilos
        self._pill_timer.stop()
        self._swap_timer.stop()
        self.teacher_panel.close()
        self.pill_bar.close()
        self.badge.close()
        self.settings.set("tracker", self.tracker.state())
        self.classflow.close()
        self.tracker.close()
        self.vocabulary.close()
        self.save_settings()
        self.voice_widget.shutdown()
        self.microphone_widget.shutdown()
        super().closeEvent(event)

    def mousePressEvent(self, event):
        # Arrastrar la ventana: desde la barra de título
        if (
            event.button() == Qt.LeftButton
            and event.position().y() <= self.TITLE_BAR_HEIGHT
        ):
            self.windowHandle().startSystemMove()
        super().mousePressEvent(event)