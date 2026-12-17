import numpy as np
import sounddevice as sd

from core.audio_rescan import rescan_audio

SAMPLE_RATE = 16000  # frecuencia que usará después el reconocimiento de voz
BLOCK_SIZE = 800     # 50 ms de audio por bloque


class MicrophoneError(Exception):
    """Error al usar el micrófono, con un mensaje legible para el profesor."""


def list_input_devices():
    """Devuelve los micrófonos disponibles como [(indice, nombre), ...].

    Solo se usa la API MME: Windows expone el mismo micrófono con varias
    APIs y así cada uno aparece una sola vez.
    """
    host_apis = sd.query_hostapis()
    devices = []
    for index, device in enumerate(sd.query_devices()):
        api_name = host_apis[device["hostapi"]]["name"]
        if device["max_input_channels"] > 0 and api_name == "MME":
            devices.append((index, device["name"]))
    return devices


def rescan_devices():
    """Vuelve a leer los dispositivos de audio (por ejemplo, un micrófono
    conectado con la app abierta). Cierra y reabre el flujo de silencio que
    mantiene despierta la salida de audio, porque el reinicio lo cierra."""
    from core.sounds import start_keepalive, stop_keepalive

    return rescan_audio(sd, stop_keepalive, start_keepalive)


def find_device_index(name):
    """Busca un micrófono por nombre (los números cambian, los nombres no)."""
    for index, device_name in list_input_devices():
        if device_name == name:
            return index
    return None


def compute_level(samples):
    """Nivel de volumen entre 0.0 (silencio) y 1.0 (máximo), según el pico."""
    if len(samples) == 0:
        return 0.0
    peak = int(np.abs(samples).max())
    return min(1.0, peak / 32768)


class MicrophoneMonitor:
    """Abre un micrófono y mide su nivel de volumen en tiempo real."""

    def __init__(self):
        self._stream = None
        self._level = 0.0

    @property
    def is_listening(self):
        return self._stream is not None

    def level(self):
        return self._level

    def start(self, device_index):
        if self.is_listening:
            return
        try:
            stream = sd.InputStream(
                device=device_index,
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=BLOCK_SIZE,
                callback=self._on_audio,
            )
            stream.start()
        except (sd.PortAudioError, ValueError) as error:
            raise MicrophoneError(
                f"No se pudo abrir el micrófono: {error}"
            ) from error
        self._stream = stream

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
                self._level = 0.0

    def _on_audio(self, indata, frames, time_info, status):
        # Se ejecuta en un hilo de audio aparte: aquí solo se guarda el nivel
        self._level = compute_level(indata)