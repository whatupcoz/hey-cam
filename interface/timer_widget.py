import math
import time

from PySide6.QtCore import (
    QEasingCurve,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core import timer_ring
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


class TimerRing(QWidget):
    """El anillo detras de la hora: un arco que se va vaciando con el tiempo.
    Lleva la hora y el estado en el centro (los pone TimerWidget)."""

    HEIGHT = 250
    PEN = 14
    GLIDE_MS = 260   # lo que tarda el arco en deslizarse a un valor nuevo

    def __init__(self, time_label, status_label):
        super().__init__()
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._fraction = 1.0   # lo que se ve ahora
        self._target = 1.0     # adonde va
        self._running = False
        self._alert = False
        self._glide = QVariantAnimation(self)
        self._glide.setDuration(self.GLIDE_MS)
        self._glide.setEasingCurve(QEasingCurve.OutCubic)
        self._glide.valueChanged.connect(self._on_glide)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(1)
        layout.addWidget(time_label)
        layout.addWidget(status_label)
        layout.addStretch(1)

    def set_progress(self, fraction, running, alert):
        """Pone el anillo. Mientras cuenta se sigue el tiempo fotograma a
        fotograma; si el cambio lo hizo el profesor (un preset, +1 min, reiniciar)
        el arco se desliza en un momento en vez de saltar."""
        flags_changed = (running, alert) != (self._running, self._alert)
        self._running, self._alert = running, alert
        if running or alert:
            self._glide.stop()
            moved = (
                round(fraction * timer_ring.SWEEP_DEGREES * 16)
                != round(self._fraction * timer_ring.SWEEP_DEGREES * 16)
            )
            self._fraction = self._target = fraction
            if moved or flags_changed:
                self.update()
            return
        if flags_changed:
            self.update()   # por ejemplo, el halo se apaga al pausar
        if abs(fraction - self._target) < 0.0005:
            return
        self._target = fraction
        self._glide.stop()
        self._glide.setStartValue(self._fraction)
        self._glide.setEndValue(fraction)
        self._glide.start()

    def _on_glide(self, value):
        self._fraction = float(value)
        self.update()

    def paintEvent(self, event):
        side = min(self.width(), self.height()) - 2 * self.PEN
        if side <= 0:
            return
        rect = QRectF(
            (self.width() - side) / 2, (self.height() - side) / 2, side, side
        )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        track = QColor(theme.CORAL if self._alert else theme.PANEL_LINE)
        pen = QPen(track, self.PEN)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        start, span = timer_ring.track_arc()
        painter.drawArc(rect, start, span)

        if self._fraction > 0.0:
            start, span = timer_ring.progress_arc(self._fraction)
            if self._running:  # un halo suave solo mientras cuenta
                halo = QColor(theme.TEAL_BRIGHT)
                halo.setAlpha(45)
                halo_pen = QPen(halo, self.PEN + 10)
                halo_pen.setCapStyle(Qt.RoundCap)
                painter.setPen(halo_pen)
                painter.drawArc(rect, start, span)
            bar = QPen(QColor(theme.TEAL_BRIGHT), self.PEN)
            bar.setCapStyle(Qt.RoundCap)
            painter.setPen(bar)
            painter.drawArc(rect, start, span)
        painter.end()


class TimerWidget(QWidget):
    finished = Signal()  # se emite una vez cuando el timer llega a cero
    time_set = Signal()  # el profesor fijó o ajustó el tiempo
    cleared = Signal()   # el profesor reinició el timer
    PRESET_MINUTES = (1, 3, 5, 10)
    SOUND_ICON_PX = 22
    BUTTON_ICON_PX = 22
    RING_FRAME_MS = 16
    ALERT_COLOR = theme.CORAL   # la hora parpadea en coral al terminar
    NORMAL_COLOR = theme.CREAM
    STATUS_TEXT = {
        CountdownTimer.IDLE: "Ready",
        CountdownTimer.RUNNING: "Running",
        CountdownTimer.PAUSED: "Paused",
        CountdownTimer.FINISHED: "Time's up!",
    }

    def __init__(self):
        super().__init__()
        self.timer = CountdownTimer(duration=300)
        self.sound_enabled = True
        self._finished_notified = False  # para avisar solo una vez
        self.normal_color = self.NORMAL_COLOR
        self.alert_color = self.ALERT_COLOR
        self._label_color = None         # color actual del número
        self._shown_state = None         # para tocar el botón solo si cambia
        self._shown_preset = None        # preset resaltado ahora

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 20)
        layout.setSpacing(14)

        # La hora, con su anillo y el estado debajo
        self.time_label = QLabel("05:00")
        self.time_label.setObjectName("timeLabel")
        self.time_label.setAlignment(Qt.AlignCenter)
        self.status_label = QLabel("Ready")
        self.status_label.setObjectName("timerStatus")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.ring = TimerRing(self.time_label, self.status_label)
        layout.addWidget(self.ring)

        # Fila 1: iniciar/pausar, reiniciar y sonido
        controls = QHBoxLayout()
        controls.setSpacing(10)
        self.main_button = QPushButton("Start")
        self.main_button.setObjectName("timerStart")
        self.main_button.setIconSize(QSize(self.BUTTON_ICON_PX, self.BUTTON_ICON_PX))
        self.main_button.setCursor(Qt.PointingHandCursor)
        self.main_button.clicked.connect(self.toggle)
        controls.addWidget(self.main_button, 3)

        self.reset_button = QPushButton("Reset")
        self.reset_button.setObjectName("timerAction")
        self.reset_button.setIcon(
            icons.icon("rotate-ccw", theme.CREAM, self.BUTTON_ICON_PX)
        )
        self.reset_button.setIconSize(QSize(self.BUTTON_ICON_PX, self.BUTTON_ICON_PX))
        self.reset_button.setCursor(Qt.PointingHandCursor)
        self.reset_button.clicked.connect(self.reset)
        controls.addWidget(self.reset_button, 2)

        self.sound_button = QPushButton()
        self.sound_button.setIconSize(
            QSize(self.SOUND_ICON_PX, self.SOUND_ICON_PX)
        )
        self.sound_button.setObjectName("timerAction")
        self.sound_button.setCheckable(True)
        self.sound_button.setChecked(True)
        self.sound_button.setFixedWidth(56)
        self.sound_button.setCursor(Qt.PointingHandCursor)
        self.sound_button.setToolTip("Sound when time is up (on)")
        self._update_sound_icon(True)
        self.sound_button.toggled.connect(self.set_sound_enabled)
        controls.addWidget(self.sound_button)
        layout.addLayout(controls)

        # Fila 2: sumar y restar tiempo (minutos y segundos)
        adjust = QHBoxLayout()
        adjust.setSpacing(8)
        for label, delta in (
            ("− 1 min", -60),
            ("− 10 s", -10),
            ("+ 10 s", 10),
            ("+ 1 min", 60),
        ):
            button = QPushButton(label)
            button.setObjectName("timerChip")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(
                lambda checked=False, d=delta: self.change_time(d)
            )
            adjust.addWidget(button)
        layout.addLayout(adjust)

        # Fila 3: presets (el que coincide con la duración queda resaltado)
        presets = QHBoxLayout()
        presets.setSpacing(8)
        self.preset_buttons = {}
        for minutes in self.PRESET_MINUTES:
            button = QPushButton(f"{minutes} min")
            button.setObjectName("timerPreset")
            button.setCursor(Qt.PointingHandCursor)
            button.clicked.connect(
                lambda checked=False, m=minutes: self.set_preset(m)
            )
            self.preset_buttons[minutes] = button
            presets.addWidget(button)
        layout.addLayout(presets)

        # Fila 4: duración personalizada
        custom = QHBoxLayout()
        custom.setSpacing(10)
        self.custom_input = QLineEdit()
        self.custom_input.setObjectName("timerInput")
        self.custom_input.setPlaceholderText("Custom time, e.g. 7:30")
        self.custom_input.setToolTip(
            "Type minutes (5) or minutes:seconds (7:30)"
        )
        self.custom_input.addAction(
            icons.icon("clock", theme.MUTED, 18), QLineEdit.ActionPosition.LeadingPosition
        )
        self.custom_input.returnPressed.connect(self.apply_custom)
        self.custom_input.textChanged.connect(self.clear_input_error)
        custom.addWidget(self.custom_input, 3)

        set_button = QPushButton("Set")
        set_button.setObjectName("timerSet")
        set_button.setCursor(Qt.PointingHandCursor)
        set_button.clicked.connect(self.apply_custom)
        custom.addWidget(set_button, 1)
        layout.addLayout(custom)

        # Actualiza la pantalla 10 veces por segundo.
        # El tiempo real lo calcula CountdownTimer, no este contador.
        self.ticker = QTimer(self)
        self.ticker.setInterval(100)
        self.ticker.timeout.connect(self.refresh)
        self.ticker.start()

        # El anillo se mueve a unos 60 fotogramas por segundo, solo mientras cuenta
        # (la hora y los botones siguen a 10 por segundo: no hace falta mas)
        self.ring_ticker = QTimer(self)
        self.ring_ticker.setTimerType(Qt.PreciseTimer)
        self.ring_ticker.setInterval(self.RING_FRAME_MS)
        self.ring_ticker.timeout.connect(self._move_ring)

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
            self.custom_input.setProperty("invalid", True)
            self._repolish(self.custom_input)
            return
        self.timer.set_duration(seconds)
        self.custom_input.clear()
        self.refresh()
        self.time_set.emit()

    def clear_input_error(self):
        if self.custom_input.property("invalid"):
            self.custom_input.setProperty("invalid", False)
            self._repolish(self.custom_input)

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
            "Sound when time is up (on)"
            if enabled
            else "Sound when time is up (off)"
        )
        if enabled:
            self.play_alarm()  # suena una vez para comprobar el volumen

    def _update_sound_icon(self, enabled):
        name = "bell" if enabled else "bell-off"
        color = theme.CREAM if enabled else theme.PANEL_OFF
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

    @staticmethod
    def _repolish(widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def set_label_color(self, color):
        # Solo se toca el estilo cuando el color cambia de verdad
        if color != self._label_color:
            self._label_color = color
            self.time_label.setStyleSheet(f"color: {color};" if color else "")

    def set_dark(self, dark):
        """Colores del parpadeo final (la tarjeta ya es oscura por defecto)."""
        self.normal_color = self.NORMAL_COLOR
        self.alert_color = self.ALERT_COLOR

    def _move_ring(self):
        """Un fotograma del anillo mientras el timer cuenta."""
        if self.timer.state != CountdownTimer.RUNNING:
            self.ring_ticker.stop()
            return
        if not self.ring.isVisible():
            return  # nadie lo ve: la hora de 10 por segundo lo pondra al día
        fraction = timer_ring.ring_fraction(
            self.timer.remaining(), self.timer.duration
        )
        self.ring.set_progress(fraction, True, False)

    def _show_state(self, state):
        """El botón principal y el estado cambian solo cuando cambia el estado."""
        if state == self._shown_state:
            return
        self._shown_state = state
        running = state == CountdownTimer.RUNNING
        if running:
            if not self.ring_ticker.isActive():
                self.ring_ticker.start()
        else:
            self.ring_ticker.stop()
        self.main_button.setText(
            "Pause" if running
            else "Resume" if state == CountdownTimer.PAUSED
            else "Start"
        )
        self.main_button.setIcon(
            icons.icon(
                "pause" if running else "play", theme.CREAM, self.BUTTON_ICON_PX
            )
        )
        self.status_label.setText(self.STATUS_TEXT.get(state, ""))

    def _show_preset(self):
        """Resalta el preset que coincide con la duración que hay fijada."""
        duration = self.timer.duration
        active = next(
            (m for m in self.PRESET_MINUTES if abs(duration - m * 60) < 0.5), None
        )
        if active == self._shown_preset:
            return
        self._shown_preset = active
        for minutes, button in self.preset_buttons.items():
            button.setProperty("active", minutes == active)
            self._repolish(button)

    def refresh(self):
        remaining = self.timer.remaining()
        self.time_label.setText(format_time(remaining))

        state = self.timer.state
        self._show_state(state)
        self._show_preset()

        fraction = timer_ring.ring_fraction(remaining, self.timer.duration)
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
            self.ring.set_progress(0.0, False, blink_on)
        else:
            self._finished_notified = False
            self.set_label_color(None)
            self.ring.set_progress(
                fraction, state == CountdownTimer.RUNNING, False
            )
