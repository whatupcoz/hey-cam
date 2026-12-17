from PySide6.QtCore import QTimer, QVariantAnimation, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QProgressBar,
)

from core.audio_rescan import refresh_message
from interface import icons, theme
from voice.microphone import (
    MicrophoneError,
    MicrophoneMonitor,
    find_device_index,
    list_input_devices,
    rescan_devices,
)

class MicrophoneWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.monitor = MicrophoneMonitor()
        # El panel de voz lo reemplaza: dice si el micrófono está libre
        self.rescan_allowed = lambda: True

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
        self._refresh_pixmap = icons.pixmap("refresh-cw", 18, theme.CREAM)
        self._refresh_icon = QIcon(self._refresh_pixmap)
        self.refresh_button.setIcon(self._refresh_icon)
        self.refresh_button.setCursor(Qt.PointingHandCursor)
        self.refresh_button.setToolTip("Search for microphones again")
        self.refresh_button.clicked.connect(self.search_again)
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

        # Confirmación de la recarga: el ícono gira y el texto dice cuántos hay
        self._spin = QVariantAnimation(self)
        self._spin.setStartValue(0.0)
        self._spin.setEndValue(360.0)
        self._spin.setDuration(600)
        self._spin.valueChanged.connect(self._spin_frame)
        self._spin.finished.connect(self._spin_done)
        self._confirm_text = ""
        self._confirm_timer = QTimer(self)
        self._confirm_timer.setSingleShot(True)
        self._confirm_timer.setInterval(2200)
        self._confirm_timer.timeout.connect(self._clear_confirmation)

        # Actualiza la barra de nivel 20 veces por segundo
        self.ticker = QTimer(self)
        self.ticker.setInterval(50)
        self.ticker.timeout.connect(self.update_level)
        self.ticker.start()

        self.load_devices()

    # ---------- dispositivos ----------

    def search_again(self):
        """Botón de recargar: vuelve a leer los dispositivos del sistema."""
        if self.monitor.is_listening or not self.rescan_allowed():
            self.set_status(
                "The microphone is in use. Try again in a moment.", error=True
            )
            return
        rescan_devices()
        self.load_devices()
        self._confirm_refresh()

    def _confirm_refresh(self):
        self._spin.start()
        count = self.device_combo.count()
        if count == 0:
            return  # load_devices ya mostró "No microphones found."
        self._confirm_text = refresh_message(count)
        self.set_status(self._confirm_text)
        self._confirm_timer.start()

    def _clear_confirmation(self):
        """Quita el aviso, salvo que ya haya otro mensaje en pantalla."""
        if self.status_label.text() == self._confirm_text and not self.monitor.is_listening:
            self.set_status("Microphone stopped")

    def _spin_frame(self, angle):
        """Dibuja el mismo ícono girado sobre su centro y del mismo tamaño."""
        base = self._refresh_pixmap
        ratio = base.devicePixelRatio()
        center = base.width() / ratio / 2
        frame = QPixmap(base.size())
        frame.setDevicePixelRatio(ratio)
        frame.fill(Qt.transparent)
        painter = QPainter(frame)
        if painter.isActive():
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            painter.translate(center, center)
            painter.rotate(float(angle))
            painter.translate(-center, -center)
            painter.drawPixmap(0, 0, base)
            painter.end()
        self.refresh_button.setIcon(QIcon(frame))

    def _spin_done(self):
        self.refresh_button.setIcon(self._refresh_icon)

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