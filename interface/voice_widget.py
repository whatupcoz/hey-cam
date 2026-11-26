from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from core.global_hotkey import GlobalHotkey
from interface.command_actions import execute_timer_command
from voice.microphone import MicrophoneError, find_device_index
from voice.speech_recognition import CommandRecognizer, SpeechRecognitionError


class ModelLoader(QThread):
    """Carga el modelo de voz en segundo plano (tarda unos segundos)."""

    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.loaded.emit(CommandRecognizer())
        except SpeechRecognitionError as error:
            self.failed.emit(str(error))


class ListenWorker(QThread):
    """Escucha un comando en segundo plano, sin congelar la interfaz."""

    heard = Signal(str, object)  # texto reconocido y Command (o None)
    failed = Signal(str)

    def __init__(self, recognizer, device_index):
        super().__init__()
        self._recognizer = recognizer
        self._device_index = device_index

    def run(self):
        try:
            text, command = self._recognizer.listen_once(self._device_index)
        except (MicrophoneError, SpeechRecognitionError) as error:
            self.failed.emit(str(error))
            return
        self.heard.emit(text, command)


class VoiceWidget(QWidget):
    def __init__(self, microphone_widget, timer_widget):
        super().__init__()
        self.microphone_widget = microphone_widget
        self.timer_widget = timer_widget
        self.recognizer = None
        self.worker = None
        self._busy = False  # True mientras se está escuchando un comando

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 8)
        layout.setSpacing(6)

        self.talk_button = QPushButton("🎤 Cargando voz...")
        self.talk_button.setObjectName("primaryButton")
        self.talk_button.setEnabled(False)
        self.talk_button.clicked.connect(self.start_listening)
        layout.addWidget(self.talk_button)

        self.status_label = QLabel("Cargando el modelo de voz...")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # F8 global: funciona aunque PowerPoint u otra app tenga el foco
        self.hotkey = GlobalHotkey()
        self.hotkey.pressed.connect(self.start_listening)
        self.hotkey_ready = self.hotkey.register()
        if not self.hotkey_ready:
            # Plan B: F8 solo funciona con la ventana de Hey Cam activa
            QShortcut(QKeySequence("F8"), self, activated=self.start_listening)

        # El modelo se carga en segundo plano para no retrasar el arranque
        self.loader = ModelLoader()
        self.loader.loaded.connect(self.on_model_loaded)
        self.loader.failed.connect(self.on_model_failed)
        self.loader.start()

    # ---------- carga del modelo ----------

    def on_model_loaded(self, recognizer):
        self.recognizer = recognizer
        self.talk_button.setText("🎤 Hablar (F8)")
        self.talk_button.setEnabled(True)
        if self.hotkey_ready:
            self.set_status(
                "Listo. Pulsa F8 (en cualquier ventana) o el botón y di un comando."
            )
        else:
            self.set_status(
                "Listo. F8 global no disponible (otra aplicación lo usa): "
                "pulsa F8 con esta ventana activa, o el botón.",
                error=True,
            )

    def on_model_failed(self, message):
        self.talk_button.setText("🎤 Voz no disponible")
        self.set_status(message, error=True)

    # ---------- escuchar un comando ----------

    def start_listening(self):
        if self.recognizer is None or self._busy:
            return  # el modelo no está listo o ya se está escuchando

        name = self.microphone_widget.device_combo.currentData()
        index = find_device_index(name) if name else None
        if index is None:
            self.set_status(
                "No hay un micrófono disponible. Revisa el panel del micrófono.",
                error=True,
            )
            return

        # El micrófono no se puede abrir dos veces a la vez
        if self.microphone_widget.monitor.is_listening:
            self.microphone_widget.stop_listening()

        if self.worker is not None:
            self.worker.wait()  # asegura que el hilo anterior ya terminó

        self._busy = True
        self.talk_button.setEnabled(False)
        self.talk_button.setText("🎤 Escuchando...")
        self.set_status("Di un comando...")

        self.worker = ListenWorker(self.recognizer, index)
        self.worker.heard.connect(self.on_heard)
        self.worker.failed.connect(self.on_listen_failed)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()

    def on_heard(self, text, command):
        if command is None:
            if text and text != "[unk]":
                self.set_status(
                    f'No entendí un comando (oí: "{text}"). Intenta de nuevo.',
                    error=True,
                )
            else:
                self.set_status("No oí un comando. Intenta de nuevo.", error=True)
            return

        message = execute_timer_command(self.timer_widget, command)
        if message:
            self.set_status(f'✓ "{text}" → {message}')
        else:
            self.set_status(f'Comando "{text}" todavía no disponible.', error=True)

    def on_listen_failed(self, message):
        self.set_status(message, error=True)

    def on_worker_finished(self):
        self._busy = False
        self.talk_button.setText("🎤 Hablar (F8)")
        self.talk_button.setEnabled(True)

    # ---------- cierre y pantalla ----------

    def shutdown(self):
        """Libera F8 y espera a que terminen los hilos antes de cerrar."""
        self.hotkey.unregister()
        for thread in (self.loader, self.worker):
            if thread is not None:
                thread.wait(7000)

    def set_status(self, text, error=False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet(
            "color: #C0392B; font-size: 12px;"
            if error
            else "color: #12263A; font-size: 12px;"
        )