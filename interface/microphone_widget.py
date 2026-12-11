from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QProgressBar,
)

from interface import icons, theme
from voice.microphone import (
    MicrophoneError,
    MicrophoneMonitor,
    find_device_index,
    list_input_devices,
)

class MicrophoneWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.monitor = MicrophoneMonitor()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Fila 1: elegir micrófono y buscar de nuevo
        top = QHBoxLayout()
        self.device_combo = QComboBox()
        self.device_combo.setObjectName("micCombo")
        self.device_combo.setSizeAdjustPolicy(
            QComboBox.AdjustToMinimumContentsLengthWithIcon
        )
        self.device_combo.setMinimumContentsLength(10)
        top.addWidget(self.device_combo, 1)

        self.refresh_button = QPushButton()
        self.refresh_button.setObjectName("lbIcon")
        self.refresh_button.setIcon(icons.icon("refresh-cw", theme.CREAM, 18))
        self.refresh_button.setCursor(Qt.PointingHandCursor)
        self.refresh_button.setToolTip("Search for microphones again")
        self.refresh_button.clicked.connect(self.load_devices)
        top.addWidget(self.refresh_button)
        layout.addLayout(top)

        # Fila 2: escuchar/detener y barra de nivel
        bottom = QHBoxLayout()
        self.listen_button = QPushButton("Test microphone")
        self.listen_button.setObjectName("lbSecondary")
        self.listen_button.setCursor(Qt.PointingHandCursor)
        self.listen_button.setIcon(icons.icon("mic", theme.CREAM, 18))
        self.listen_button.clicked.connect(self.toggle_listening)
        bottom.addWidget(self.listen_button)

        self.level_bar = QProgressBar()
        self.level_bar.setObjectName("levelBar")
        self.level_bar.setRange(0, 100)
        self.level_bar.setTextVisible(False)
        self.level_bar.setFixedHeight(14)
        bottom.addWidget(self.level_bar, 1)
        layout.addLayout(bottom)

        # Fila 3: estado
        self.status_label = QLabel("Microphone stopped")
        self.status_label.setObjectName("micStatus")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Actualiza la barra de nivel 20 veces por segundo
        self.ticker = QTimer(self)
        self.ticker.setInterval(50)
        self.ticker.timeout.connect(self.update_level)
        self.ticker.start()

        self.load_devices()

    # ---------- dispositivos ----------

    def load_devices(self):
        previous = self.device_combo.currentData()
        self.device_combo.clear()

        devices = list_input_devices()
        for _, name in devices:
            self.device_combo.addItem(name, name)  # el nombre es el dato guardado

        if previous:
            position = self.device_combo.findData(previous)
            if position >= 0:
                self.device_combo.setCurrentIndex(position)

        has_devices = bool(devices)
        self.device_combo.setEnabled(has_devices)
        self.listen_button.setEnabled(has_devices)
        if not has_devices:
            self.set_status("No microphones found.", error=True)
        elif not self.monitor.is_listening:
            self.set_status("Microphone stopped")

    # ---------- escuchar ----------

    def toggle_listening(self):
        if self.monitor.is_listening:
            self.stop_listening()
        else:
            self.start_listening()

    def start_listening(self):
        name = self.device_combo.currentData()
        index = find_device_index(name) if name else None
        if index is None:
            self.set_status(
                "That microphone is no longer available. Press the refresh button.", error=True
            )
            return

        try:
            self.monitor.start(index)
        except MicrophoneError as error:
            self.set_status(str(error), error=True)
            return

        self.listen_button.setText("Stop test")
        self.device_combo.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.set_status("Listening... speak to see the level")

    def stop_listening(self):
        self.monitor.stop()
        self.listen_button.setText("Test microphone")
        self.device_combo.setEnabled(True)
        self.refresh_button.setEnabled(True)
        self.level_bar.setValue(0)
        self.set_status("Microphone stopped")

    def shutdown(self):
        """Se llama al cerrar la aplicación para soltar el micrófono."""
        self.monitor.stop()

    # ---------- pantalla ----------

    def update_level(self):
        if self.monitor.is_listening:
            # La raíz cuadrada hace visible una voz normal (0.2 a 0.4)
            level = min(1.0, self.monitor.level() ** 0.5)
            self.level_bar.setValue(int(level * 100))

    def set_status(self, text, error=False):
        self.status_label.setText(text)
        self.status_label.setProperty("error", bool(error))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)