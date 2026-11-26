import os
import queue

import openwakeword
import sounddevice as sd
from openwakeword.model import Model

from voice.microphone import SAMPLE_RATE, MicrophoneError

FRAME = 1280  # 80 ms de audio: el tamaño que usa openWakeWord
DEFAULT_MODEL = "hey_jarvis_v0.1.onnx"  # cambiar por otro modelo = cambiar esta línea
THRESHOLD = 0.5


class WakeWordError(Exception):
    """Error al cargar o usar el detector de la frase de activación."""


def model_path(file_name):
    folder = os.path.join(
        os.path.dirname(openwakeword.__file__), "resources", "models"
    )
    return os.path.join(folder, file_name)


class WakeWordDetector:
    """Escucha en continuo y avisa cuando oye la frase de activación."""

    def __init__(self, model_file=DEFAULT_MODEL, threshold=THRESHOLD):
        path = model_path(model_file)
        if not os.path.exists(path):
            raise WakeWordError(f"No se encontró el modelo de activación: {path}")
        try:
            self._model = Model(wakeword_models=[path], inference_framework="onnx")
        except Exception as error:
            raise WakeWordError(
                f"No se pudo cargar el modelo de activación: {error}"
            ) from error
        self._threshold = threshold

    def wait_for_wake_word(self, device_index, should_stop):
        """Escucha hasta oír la frase.

        Devuelve True si la detectó, o False si should_stop() devolvió True
        antes. Bloquea hasta entonces: debe ejecutarse en un hilo aparte.
        """
        # Olvida el audio anterior, para que la frase que acaba de activar
        # el sistema no lo vuelva a activar al reanudar la escucha
        if hasattr(self._model, "reset"):
            self._model.reset()

        frames = queue.Queue()

        def on_audio(indata, frame_count, time_info, status):
            frames.put(indata[:, 0].copy())

        try:
            stream = sd.InputStream(
                device=device_index,
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=FRAME,
                callback=on_audio,
            )
            stream.start()
        except (sd.PortAudioError, ValueError) as error:
            raise MicrophoneError(
                f"No se pudo abrir el micrófono: {error}"
            ) from error

        try:
            while not should_stop():
                try:
                    frame = frames.get(timeout=0.2)
                except queue.Empty:
                    continue
                scores = self._model.predict(frame)
                if max(scores.values()) >= self._threshold:
                    return True
            return False
        finally:
            stream.stop()
            stream.close()