import math
import time

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
)

from interface import icons, theme
from modules.timer.timer_logic import CountdownTimer

try:
    import winsound  # solo existe en Windows
except ImportError:
    winsound = None


def format_time(seconds):
    # math.ceil hace que 5:00 se vea hasta que pase el primer segundo
    total = math.ceil(seconds)
    return f"{total // 60:02d}:{total % 60:02d}"


def parse_duration(text):
    """Convierte lo que escribe el profesor en segundos.

    "5"    -> 5 minutos
    "7:30" -> 7 minutos y 30 segundos
    "0:45" -> 45 segundos
    Lanza ValueError si el texto no es válido.
    """
    text = text.strip()
    if ":" in text:
        minutes_text, seconds_text = text.split(":", 1)
        minutes = int(minutes_text) if minutes_text.strip() else 0
        seconds = int(seconds_text)
        if not 0 <= seconds <= 59:
            raise ValueError("Los segundos deben estar entre 0 y 59.")
    else:
        minutes = int(text)
        seconds = 0

    total = minutes * 60 + seconds
    if minutes < 0 or total <= 0:
        raise ValueError("La duración debe ser mayor que cero.")
    return total


class TimerWidget(QWidget):
    finished = Signal()  # se emite una vez cuando el timer llega a cero
    time_set = Signal()  # el profesor fijó o ajustó el tiempo
    cleared = Signal()   # el profesor reinició el timer
    PRESET_MINUTES = (1, 3, 5, 10)
    SOUND_ICON_PX = 20
    ALERT_COLOR = "#C0392B"
    NORMAL_COLOR = "#12263A"

    def __init__(self):
        super().__init__()
        self.timer = CountdownTimer(duration=300)
        self.sound_enabled = True
        self._finished_notified = False  # para avisar solo una vez
        self.normal_color = self.NORMAL_COLOR
        self.alert_color = self.ALERT_COLOR
        self._label_color = None         # color actual del número

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        self.time_label = QLabel("05:00")
        self.time_label.setObjectName("timeLabel")
        self.time_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.time_label)

        # Fila 1: iniciar/pausar, reiniciar y sonido
        controls = QHBoxLayout()
        self.main_button = QPushButton("Iniciar")
        self.main_button.setObjectName("primaryButton")
        self.main_button.clicked.connect(self.toggle)
        controls.addWidget(self.main_button, 2)

        reset_button = QPushButton("Reiniciar")
        reset_button.setObjectName("secondaryButton")
        reset_button.clicked.connect(self.reset)
        controls.addWidget(reset_button, 1)

        self.sound_button = QPushButton()
        self.sound_button.setIconSize(
            QSize(self.SOUND_ICON_PX, self.SOUND_ICON_PX)
        )
        self.sound_button.setObjectName("secondaryButton")
        self.sound_button.setCheckable(True)
        self.sound_button.setChecked(True)
        self.sound_button.setFixedWidth(46)
        self.sound_button.setToolTip("Sonido al terminar (activado)")
        self._update_sound_icon(True)
        self.sound_button.toggled.connect(self.set_sound_enabled)
        controls.addWidget(self.sound_button)
        layout.addLayout(controls)

        # Fila 2: sumar y restar tiempo (minutos y segundos)
        adjust = QHBoxLayout()
        for label, delta in (
            ("− 1 min", -60),
            ("− 10 s", -10),
            ("+ 10 s", 10),
            ("+ 1 min", 60),
        ):
            button = QPushButton(label)
            button.setObjectName("secondaryButton")
            button.clicked.connect(
                lambda checked=False, d=delta: self.change_time(d)
            )
            adjust.addWidget(button)
        layout.addLayout(adjust)

        # Fila 3: presets
        presets = QHBoxLayout()
        for minutes in self.PRESET_MINUTES:
            button = QPushButton(f"{minutes} min")
            button.setObjectName("presetButton")
            button.clicked.connect(
                lambda checked=False, m=minutes: self.set_preset(m)
            )
            presets.addWidget(button)
        layout.addLayout(presets)

        # Fila 4: duración personalizada
        custom = QHBoxLayout()
        self.custom_input = QLineEdit()
        self.custom_input.setPlaceholderText("Personalizada: 7:30")
        self.custom_input.setToolTip(
            "Escribe minutos (5) o minutos:segundos (7:30)"
        )
        self.custom_input.returnPressed.connect(self.apply_custom)
        self.custom_input.textChanged.connect(self.clear_input_error)
        custom.addWidget(self.custom_input, 2)

        set_button = QPushButton("Fijar")
        set_button.setObjectName("secondaryButton")
        set_button.clicked.connect(self.apply_custom)
        custom.addWidget(set_button, 1)
        layout.addLayout(custom)

        # Actualiza la pantalla 10 veces por segundo.
        # El tiempo real lo calcula CountdownTimer, no este contador.
        self.ticker = QTimer(self)
        self.ticker.setInterval(100)
        self.ticker.timeout.connect(self.refresh)
        self.ticker.start()

        self.refresh()

    # ---------- acciones ----------

    def toggle(self):
        state = self.timer.state
        if state == CountdownTimer.RUNNING:
            self.timer.pause()
        elif state == CountdownTimer.PAUSED:
            self.timer.resume()
        else:
            self.timer.start()
        self.refresh()

    def reset(self):
        self.timer.reset()
        self.refresh()
        self.cleared.emit()

    def set_preset(self, minutes):
        self.timer.set_duration(minutes * 60)
        self.refresh()
        self.time_set.emit()

    def apply_custom(self):
        try:
            seconds = parse_duration(self.custom_input.text())
        except ValueError:
            self.custom_input.setStyleSheet("border: 2px solid #C0392B;")
            return
        self.timer.set_duration(seconds)
        self.custom_input.clear()
        self.refresh()
        self.time_set.emit()

    def clear_input_error(self):
        self.custom_input.setStyleSheet("")

    def change_time(self, delta_seconds):
        if self.timer.state == CountdownTimer.IDLE:
            # Antes de iniciar, ajustamos la duración del timer
            new_duration = self.timer.duration + delta_seconds
            if new_duration > 0:
                self.timer.set_duration(new_duration)
        elif delta_seconds > 0:
            self.timer.add_time(delta_seconds)
        else:
            self.timer.subtract_time(-delta_seconds)
        self.refresh()
        self.time_set.emit()

    # ---------- sonido ----------

    def set_sound_enabled(self, enabled):
        self.sound_enabled = enabled
        self._update_sound_icon(enabled)
        self.sound_button.setToolTip(
            "Sonido al terminar (activado)"
            if enabled
            else "Sonido al terminar (desactivado)"
        )
        if enabled:
            self.play_alarm()  # suena una vez para comprobar el volumen

    def _update_sound_icon(self, enabled):
        name = "bell" if enabled else "bell-off"
        color = theme.NAVY if enabled else theme.PENDING
        self.sound_button.setIcon(
            icons.icon(name, color, self.SOUND_ICON_PX)
        )

    def play_alarm(self):
        if not self.sound_enabled:
            return
        if winsound is not None:
            # SND_ASYNC: suena sin congelar la interfaz
            winsound.PlaySound(
                "SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC
            )
        else:
            QApplication.beep()

    # ---------- pantalla ----------

    def set_label_color(self, color):
        # Solo se toca el estilo cuando el color cambia de verdad
        if color != self._label_color:
            self._label_color = color
            self.time_label.setStyleSheet(f"color: {color};" if color else "")

    def set_dark(self, dark):
        """Colores del parpadeo final cuando el fondo es navy (modo compacto)."""
        self.normal_color = "#FAF6EC" if dark else self.NORMAL_COLOR
        self.alert_color = "#FF6B5E" if dark else self.ALERT_COLOR

    def refresh(self):
        self.time_label.setText(format_time(self.timer.remaining()))

        state = self.timer.state
        if state == CountdownTimer.RUNNING:
            self.main_button.setText("Pausar")
        elif state == CountdownTimer.PAUSED:
            self.main_button.setText("Reanudar")
        else:
            self.main_button.setText("Iniciar")

        if state == CountdownTimer.FINISHED:
            if not self._finished_notified:
                self._finished_notified = True
                self.finished.emit()
                self.play_alarm()
            # Parpadeo: cambia de color dos veces por segundo
            blink_on = int(time.monotonic() * 2) % 2 == 0
            self.set_label_color(
                self.alert_color if blink_on else self.normal_color
            )
        else:
            self._finished_notified = False
            self.set_label_color(None)