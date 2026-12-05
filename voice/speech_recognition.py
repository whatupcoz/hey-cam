import json
import queue
import time
from dataclasses import replace

import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

from core.command_processor import parse_command, vosk_grammar
from core.paths import app_dir
from modules.vocabulary.open_words import (
    extract_heard_word,
    extract_open_word,
    open_word_command,
)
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

    def _open_word(self, audio):
        """Segundo intento, solo cuando la lista cerrada no entendió ningún
        comando: el mismo audio pasa por un reconocedor sin lista. Si el
        profesor preguntó «what's the meaning of X» con una palabra que no
        estaba en la lista, se devuelve esa palabra como un comando.

        Devuelve (texto oído, Command), o ("", None) si no hay nada. Nunca
        lanza errores: si algo falla, queda el resultado de siempre."""
        try:
            recognizer = KaldiRecognizer(self._model, SAMPLE_RATE)
            recognizer.AcceptWaveform(audio)
            heard = json.loads(recognizer.FinalResult())["text"]
        except Exception:
            return "", None
        word = extract_open_word(heard)
        if not word:
            return "", None
        return heard, open_word_command(word)

    def _heard_word(self, audio):
        """Segunda opinión: el mismo audio pasa por un reconocedor sin lista y,
        si la frase pedía una palabra, se devuelve esa palabra. La lista cerrada
        siempre "pega" lo que oye a una frase que conoce; este reconocedor no.
        Si difieren, el profesor puede elegir. Nunca lanza errores: si algo
        falla, devuelve ''."""
        try:
            recognizer = KaldiRecognizer(self._model, SAMPLE_RATE)
            recognizer.AcceptWaveform(audio)
            heard = json.loads(recognizer.FinalResult())["text"]
        except Exception:
            return ""
        return extract_heard_word(heard)

    def listen_once(self, device_index, timeout=5.0, grammar=None):
        """Escucha un comando. Devuelve (texto, Command o None).

        Termina cuando Vosk detecta el final de una frase o al pasar
        'timeout' segundos. Bloquea hasta entonces: debe ejecutarse en un
        hilo aparte para no congelar la interfaz.
        """
        recognizer = KaldiRecognizer(
            self._model,
            SAMPLE_RATE,
            json.dumps(grammar if grammar is not None else vosk_grammar()),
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
        audio = bytearray()  # todo lo que se oyó, por si hace falta el segundo intento
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                try:
                    block = audio_blocks.get(timeout=0.2)
                except queue.Empty:
                    continue
                audio.extend(block)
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

        command = parse_command(text)
        if command is None and text and grammar is None:
            # La lista cerrada oyó algo pero no era un comando: puede ser una
            # pregunta por una palabra que no está en la lista
            open_text, open_command = self._open_word(bytes(audio))
            if open_command is not None:
                return open_text, open_command
        if command is not None and command.action == "vocabulary.show":
            heard = self._heard_word(bytes(audio))
            if heard:
                command = replace(command, heard=heard)
        return text, command
