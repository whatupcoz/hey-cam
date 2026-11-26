import math

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
)

from modules.timer.timer_logic import CountdownTimer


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
    PRESET_MINUTES = (1, 3, 5, 10)

    def __init__(self):
        super().__init__()
        self.timer = CountdownTimer(duration=300)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(10)

        self.time_label = QLabel("05:00")
        self.time_label.setObjectName("timeLabel")
        self.time_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.time_label)

        # Fila 1: iniciar/pausar y reiniciar
        controls = QHBoxLayout()
        self.main_button = QPushButton("Iniciar")
        self.main_button.setObjectName("primaryButton")
        self.main_button.clicked.connect(self.toggle)
        controls.addWidget(self.main_button, 2)

        reset_button = QPushButton("Reiniciar")
        reset_button.setObjectName("secondaryButton")
        reset_button.clicked.connect(self.reset)
        controls.addWidget(reset_button, 1)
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

    def set_preset(self, minutes):
        self.timer.set_duration(minutes * 60)
        self.refresh()

    def apply_custom(self):
        try:
            seconds = parse_duration(self.custom_input.text())
        except ValueError:
            self.custom_input.setStyleSheet("border: 2px solid #C0392B;")
            return
        self.timer.set_duration(seconds)
        self.custom_input.clear()
        self.refresh()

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

    def refresh(self):
        self.time_label.setText(format_time(self.timer.remaining()))

        state = self.timer.state
        if state == CountdownTimer.RUNNING:
            self.main_button.setText("Pausar")
        elif state == CountdownTimer.PAUSED:
            self.main_button.setText("Reanudar")
        else:
            self.main_button.setText("Iniciar")