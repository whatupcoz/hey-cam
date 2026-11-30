import json
import queue
import time

import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

from core.command_processor import parse_command, vosk_grammar
from core.paths import app_dir
from voice.microphone import BLOCK_SIZE, SAMPLE_RATE, MicrophoneError

MODEL_PATH = str(app_dir() / "models" / "vosk-model-small-en-us-0.15")

class SpeechRecognitionError(Exception):
    """Error al cargar o usar el reconocimiento de voz."""


class CommandRecognizer:
    """Escucha un comando de voz y lo valida contra la lista blanca."""

    def __init__(self, model_path=MODEL_PATH):
        SetLogLevel(-1)  # silencia los mensajes internos de Vosk
        try:
            self._model = Model(model_path)
        except Exception as error:
            raise SpeechRecognitionError(
                f"No se pudo cargar el modelo de voz en '{model_path}': {error}"
            ) from error

    def knows_word(self, word):
        """True si el modelo de voz conoce la palabra. Si no la conoce, no se
        podría reconocer aunque estuviera en la lista de frases."""
        try:
            return self._model.vosk_model_find_word(word) >= 0
        except Exception:
            return True  # ante la duda, la palabra no se descarta

    def listen_once(self, device_index, timeout=5.0):
        """Escucha un comando. Devuelve (texto, Command o None).

        Termina cuando Vosk detecta el final de una frase o al pasar
        'timeout' segundos. Bloquea hasta entonces: debe ejecutarse en un
        hilo aparte para no congelar la interfaz.
        """
        recognizer = KaldiRecognizer(
            self._model, SAMPLE_RATE, json.dumps(vosk_grammar())
        )
        audio_blocks = queue.Queue()

        def on_audio(indata, frames, time_info, status):
            audio_blocks.put(bytes(indata))

        try:
            stream = sd.RawInputStream(
                device=device_index,
                samplerate=SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=BLOCK_SIZE,
                callback=on_audio,
            )
            stream.start()
        except (sd.PortAudioError, ValueError) as error:
            raise MicrophoneError(
                f"No se pudo abrir el micrófono: {error}"
            ) from error

        text = ""
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                try:
                    block = audio_blocks.get(timeout=0.2)
                except queue.Empty:
                    continue
                if recognizer.AcceptWaveform(block):
                    text = json.loads(recognizer.Result())["text"]
                    if text:
                        break  # ya hay una frase completa
            else:
                # Se acabó el tiempo: recoge lo que se alcanzó a oír
                text = json.loads(recognizer.FinalResult())["text"]
        finally:
            stream.stop()
            stream.close()

        return text, parse_command(text)