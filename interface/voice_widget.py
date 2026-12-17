import threading

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interface import icons, theme
from core.command_processor import choice_grammar, choice_open
from core.global_hotkey import GlobalHotkey
from core.sounds import confirm_and_run, play
from core.command_router import CommandRouter
from voice.microphone import MicrophoneError, find_device_index
from voice.speech_recognition import CommandRecognizer, SpeechRecognitionError
from voice.wake_word import WakeWordDetector, WakeWordError

try:
    import winsound  # solo existe en Windows
except ImportError:
    winsound = None

WAKE_PHRASE = "hey jarvis"  # debe coincidir con el modelo de voice/wake_word.py
WAKE_OFF_TEXT = "Voice activation (off)"
WAKE_ON_TEXT = f"●  Listening: «{WAKE_PHRASE}»"

# Respuesta a las opciones numeradas sin repetir la frase de activación
FOLLOW_UP_DELAY_MS = 1500    # pitido rapido: el microfono queda abierto a los 2 s
FOLLOW_UP_BEEP_GAP_MS = 500  # pausa tras el pitido, para que no entre en el micrófono
FOLLOW_UP_SECONDS = 6.0      # cuánto se escucha la respuesta

def play_wake_sound():
    """Pitido corto que avisa que Hey Cam oyó la frase de activación."""
    if winsound is not None:
        # SND_ASYNC: suena sin congelar la interfaz
        winsound.PlaySound(
            "SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC
        )
    else:
        QApplication.beep()


class ModelLoader(QThread):
    """Carga el modelo de voz en segundo plano (tarda unos segundos)."""

    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.loaded.emit(CommandRecognizer())
        except SpeechRecognitionError as error:
            self.failed.emit(str(error))


class WakeLoader(QThread):
    """Carga el detector de la frase de activación en segundo plano."""

    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.loaded.emit(WakeWordDetector())
        except WakeWordError as error:
            self.failed.emit(str(error))


class ListenWorker(QThread):
    """Escucha un comando en segundo plano, sin congelar la interfaz."""

    heard = Signal(str, object)  # texto reconocido y Command (o None)
    failed = Signal(str)

    def __init__(self, recognizer, device_index, grammar=None, timeout=5.0):
        super().__init__()
        self._recognizer = recognizer
        self._device_index = device_index
        self._grammar = grammar    # None: todos los comandos
        self._timeout = timeout

    def run(self):
        try:
            text, command = self._recognizer.listen_once(
                self._device_index, timeout=self._timeout, grammar=self._grammar
            )
        except (MicrophoneError, SpeechRecognitionError) as error:
            self.failed.emit(str(error))
            return
        self.heard.emit(text, command)


class WakeWorker(QThread):
    """Espera la frase de activación en segundo plano."""

    detected = Signal()
    failed = Signal(str)

    def __init__(self, detector, device_index):
        super().__init__()
        self._detector = detector
        self._device_index = device_index
        self._stop_event = threading.Event()

    def request_stop(self):
        self._stop_event.set()

    def run(self):
        try:
            heard = self._detector.wait_for_wake_word(
                self._device_index, self._stop_event.is_set
            )
        except (MicrophoneError, WakeWordError) as error:
            self.failed.emit(str(error))
            return
        if heard:
            self.detected.emit()


class VoiceWidget(QWidget):
    def __init__(self, microphone_widget, timer_widget):
        super().__init__()
        self.microphone_widget = microphone_widget
        self.timer_widget = timer_widget
        # Recargar los micrófonos reinicia el audio: solo con el micrófono libre
        microphone_widget.rescan_allowed = (
            lambda: not self._busy and not self.wake_enabled
        )

        self.router = CommandRouter()  # cada función registra aquí sus comandos
        self.recognizer = None
        self.worker = None
        self._busy = False  # True mientras se está escuchando un comando
        self._listening_follow_up = False  # la escucha en curso espera una opción
        self._follow_up_timer = QTimer(self)
        self._follow_up_timer.setSingleShot(True)
        self._follow_up_timer.timeout.connect(self._start_follow_up)

        self.wake_detector = None
        self.wake_loader = None
        self.wake_worker = None
        self.wake_enabled = False  # apagada por defecto, a propósito

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        layout.addLayout(buttons)

        self.talk_button = QPushButton("Loading voice...")
        self.talk_button.setObjectName("lbPrimary")
        self.talk_button.setCursor(Qt.PointingHandCursor)
        self.talk_button.setIcon(icons.icon("mic", theme.CREAM, 20))
        self.talk_button.setEnabled(False)
        self.talk_button.clicked.connect(self.start_listening)
        buttons.addWidget(self.talk_button, 1)

        self.wake_button = QPushButton(WAKE_OFF_TEXT)
        self.wake_button.setObjectName("wakeButton")
        self.wake_button.setCursor(Qt.PointingHandCursor)
        self.wake_button.setCheckable(True)
        self.wake_button.setEnabled(False)
        self.wake_button.setToolTip(
            "Keeps the microphone open to hear the activation phrase"
        )
        self.wake_button.clicked.connect(self.on_wake_clicked)
        buttons.addWidget(self.wake_button, 1)

        self.status_label = QLabel("Loading the voice model...")
        self.status_label.setObjectName("voiceStatus")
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
        self.talk_button.setText("Speak (F8)")
        self.talk_button.setEnabled(True)
        self.wake_button.setEnabled(True)
        if self.hotkey_ready:
            self.set_status(
                "Ready. Press F8 (in any window) or the button and say a command."
            )
        else:
            self.set_status(
                "Ready. Global F8 is not available (another app uses it): "
                "press F8 with this window active, or the button.",
                error=True,
            )

    def on_model_failed(self, message):
        self.talk_button.setText("Voice not available")
        self.set_status(message, error=True)

    # ---------- activación por voz ----------

    def on_wake_clicked(self, checked):
        if checked:
            self.enable_wake()
        else:
            self._wake_off("Voice activation is off.")

    def enable_wake(self):
        if self.recognizer is None:
            self._wake_off(
                "Wait for the voice model to finish loading.", error=True
            )
            return
        if self._current_device_index() is None:
            self._wake_off(
                "No microphone available. Check the microphone settings.",
                error=True,
            )
            return

        if self.wake_detector is None:
            # Primera vez: se carga el detector en segundo plano
            self.wake_button.setEnabled(False)
            self.wake_button.setText("Loading activation...")
            self.set_status("Loading voice activation...")
            self.wake_loader = WakeLoader()
            self.wake_loader.loaded.connect(self.on_wake_loaded)
            self.wake_loader.failed.connect(self.on_wake_load_failed)
            self.wake_loader.start()
            return

        self._start_wake_mode()

    def on_wake_loaded(self, detector):
        self.wake_detector = detector
        self.wake_button.setEnabled(True)
        if self.wake_button.isChecked():  # sigue encendida si no la apagó
            self._start_wake_mode()

    def on_wake_load_failed(self, message):
        self.wake_button.setEnabled(True)
        self._wake_off(message, error=True)

    def _start_wake_mode(self):
        self.wake_enabled = True
        if self.microphone_widget.monitor.is_listening:
            self.microphone_widget.stop_listening()
        self._lock_microphone_panel(True)
        self.wake_button.setText(WAKE_ON_TEXT)
        self.set_status(
            f"Activation is on. Say “{WAKE_PHRASE}”, wait for the beep "
            "and say a command."
        )
        self._start_wake_worker()

    def _start_wake_worker(self):
        if not self.wake_enabled or self._busy or self.wake_detector is None:
            return
        index = self._current_device_index()
        if index is None:
            self._wake_off("No microphone available.", error=True)
            return

        if self.wake_worker is not None:
            self.wake_worker.wait()  # asegura que el hilo anterior terminó
        self.wake_worker = WakeWorker(self.wake_detector, index)
        self.wake_worker.detected.connect(self.on_wake_detected)
        self.wake_worker.failed.connect(self.on_wake_worker_failed)
        self.wake_worker.start()

    def _stop_wake_worker(self):
        worker = self.wake_worker
        if worker is not None and worker.isRunning():
            worker.request_stop()
            worker.wait(3000)

    def _wake_off(self, message, error=False):
        self.wake_enabled = False
        self._stop_wake_worker()
        self._lock_microphone_panel(False)
        self.wake_button.setChecked(False)
        self.wake_button.setText(WAKE_OFF_TEXT)
        self.set_status(message, error=error)

    def on_wake_detected(self):
        if not self.wake_enabled:
            return  # la apagaron justo antes de que llegara el aviso
        play("wake", self.timer_widget.sound_enabled)
        self.start_listening()

    def on_wake_worker_failed(self, message):
        self._wake_off(message, error=True)

    def _lock_microphone_panel(self, locked):
        """Mientras la activación usa el micrófono, el panel se bloquea."""
        mic = self.microphone_widget
        has_devices = mic.device_combo.count() > 0
        mic.device_combo.setEnabled(has_devices and not locked)
        mic.refresh_button.setEnabled(not locked)
        mic.listen_button.setEnabled(has_devices and not locked)

    # ---------- escuchar un comando ----------

    def _current_device_index(self):
        name = self.microphone_widget.device_combo.currentData()
        return find_device_index(name) if name else None

    def start_listening(self):
        self._listen(follow_up=False)

    def _listen(self, follow_up):
        if self.recognizer is None or self._busy:
            return  # el modelo no está listo o ya se está escuchando
        self._follow_up_timer.stop()  # una escucha nueva reemplaza a la espera

        index = self._current_device_index()
        if index is None:
            self.set_status(
                "No microphone available. Check the microphone settings.",
                error=True,
            )
            return

        # El micrófono no se puede abrir dos veces a la vez
        self._stop_wake_worker()
        if self.microphone_widget.monitor.is_listening:
            self.microphone_widget.stop_listening()

        if self.worker is not None:
            self.worker.wait()  # asegura que el hilo anterior ya terminó

        self._busy = True
        self._listening_follow_up = follow_up
        self.talk_button.setEnabled(False)
        self.talk_button.setText("Listening...")
        self.set_status(
            "Say “option one”, “option two”… or “cancel options”."
            if follow_up
            else "Say a command..."
        )

        if follow_up:
            self.worker = ListenWorker(
                self.recognizer, index,
                grammar=choice_grammar(), timeout=FOLLOW_UP_SECONDS,
            )
        else:
            self.worker = ListenWorker(self.recognizer, index)
        self.worker.heard.connect(self.on_heard)
        self.worker.failed.connect(self.on_listen_failed)
        self.worker.finished.connect(self.on_worker_finished)
        self.worker.start()

    def on_heard(self, text, command):
        sound_on = self.timer_widget.sound_enabled

        if command is None:
            if self._listening_follow_up:
                # Nadie eligió: la tarjeta se cierra sola, sin molestar con un error
                self.set_status("No option heard: the card closes by itself.")
                return
            if text:
                play("error", sound_on)  # oyó algo, pero no era un comando válido
            if text and text != "[unk]":
                self.set_status(
                    f'I did not understand a command (heard: "{text}"). Try again.',
                    error=True,
                )
            else:
                self.set_status("No command heard. Try again.", error=True)
            return

        # «ok» = entendió el comando (con tickets y freeze suena después, y
        # solo si el comando no puso su propio sonido)
        message = confirm_and_run(
            command.action,
            lambda: self.router.dispatch(command),
            lambda: play("ok", sound_on),
        )
        if message:
            self.set_status(f'✓ "{text}" → {message}')
        else:
            self.set_status(f'Command "{text}" is not available yet.', error=True)
        self._maybe_follow_up()

    def on_listen_failed(self, message):
        self.set_status(message, error=True)

    # ---------- responder a las opciones sin repetir la frase de activación ----------

    def _maybe_follow_up(self):
        """Si un comando dejó opciones a la vista, espera un momento (para
        leerlas), avisa con el pitido y vuelve a abrir el micrófono con una lista
        pequeña: option one ... cancel options."""
        if choice_open() and not self._listening_follow_up:
            self._follow_up_timer.start(FOLLOW_UP_DELAY_MS)

    def _start_follow_up(self):
        if not choice_open() or self._busy or self.recognizer is None:
            return  # ya se eligió, se cerró o se está escuchando otra cosa
        self._stop_wake_worker()  # que el pitido no active la frase de activación
        play("wake", self.timer_widget.sound_enabled)  # el mismo pitido: ya puedes hablar
        QTimer.singleShot(FOLLOW_UP_BEEP_GAP_MS, self._listen_follow_up)

    def _listen_follow_up(self):
        if choice_open() and not self._busy:
            self._listen(follow_up=True)
        else:
            self._start_wake_worker()  # se cerró mientras tanto: vuelve a esperar

    def on_worker_finished(self):
        self._busy = False
        self._listening_follow_up = False
        self.talk_button.setText("Speak (F8)")
        self.talk_button.setEnabled(True)
        self._start_wake_worker()  # no hace nada si la activación está apagada

    # ---------- cierre y pantalla ----------

    def shutdown(self):
        """Libera F8 y espera a que terminen los hilos antes de cerrar."""
        self.hotkey.unregister()
        self._follow_up_timer.stop()
        self.wake_enabled = False
        self._stop_wake_worker()
        for thread in (self.loader, self.wake_loader, self.worker):
            if thread is not None:
                thread.wait(7000)

    def set_status(self, text, error=False):
        self.status_label.setText(text)
        self.status_label.setProperty("error", bool(error))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)
