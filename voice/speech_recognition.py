import json
import queue
import time
from dataclasses import replace

import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

from core.command_processor import Command, parse_command, vosk_grammar
from core.crash_diagnostics import VOSK_LOCK, crumb, save_audio, save_grammar, step
from core.paths import app_dir
from modules.vocabulary.open_words import parse_phrase, phrase_options
from voice.microphone import BLOCK_SIZE, SAMPLE_RATE, MicrophoneError

MODEL_PATH = str(app_dir() / "models" / "vosk-model-small-en-us-0.15")
MAX_ALTERNATIVES = 5  # lecturas posibles que se piden al reconocedor sin lista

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
            with VOSK_LOCK:
                return self._model.vosk_model_find_word(word) >= 0
        except Exception:
            return True  # ante la duda, la palabra no se descarta

    def _transcripts(self, audio):
        """Las mejores lecturas del audio con un reconocedor SIN lista (la
        primera es la mejor). Nunca lanza errores: si algo falla, devuelve []."""
        save_audio(audio)  # para repetir este audio en otro computador
        try:
            with VOSK_LOCK, step(f"sin lista ({len(audio) / 32000:.1f} s de audio)"):
                recognizer = KaldiRecognizer(self._model, SAMPLE_RATE)
                recognizer.SetMaxAlternatives(MAX_ALTERNATIVES)
                recognizer.AcceptWaveform(audio)
                raw = recognizer.FinalResult()
                del recognizer  # se libera aquí, con el candado puesto
            data = json.loads(raw)
        except Exception:
            return []
        alternatives = data.get("alternatives")
        if alternatives:
            texts = [str(item.get("text", "")) for item in alternatives]
        else:
            texts = [str(data.get("text", ""))]
        return [text for text in texts if text.strip()]

    def _open_word(self, audio):
        """Segundo intento, solo cuando la lista cerrada no entendió ningún
        comando: el mismo audio pasa por un reconocedor sin lista. Si el
        profesor pidió una palabra o frase que no estaba en la lista («what's
        the meaning of X» o «phrasal verb come over»), se devuelve como un
        comando con las lecturas posibles, para poder elegir.

        Devuelve (texto oído, Command), o ("", None) si no hay nada."""
        texts = self._transcripts(audio)
        options = phrase_options(texts)
        if not options:
            return "", None
        phrase, category = options[0]
        command = Command(
            "vocabulary.show", text=phrase, category=category,
            options=tuple(options),
        )
        return texts[0], command

    def _heard_word(self, audio):
        """Segunda opinión: el mismo audio pasa por un reconocedor sin lista y,
        si pedía una palabra o frase, se devuelve (frase, tipo). La lista
        cerrada siempre "pega" lo que oye a una frase que conoce; este
        reconocedor no. Si difieren, el profesor puede elegir. Si no hay nada,
        devuelve ('', '')."""
        texts = self._transcripts(audio)
        parsed = parse_phrase(texts[0], loose=True) if texts else None
        return parsed if parsed is not None else ("", "")

    def listen_once(self, device_index, timeout=5.0, grammar=None):
        """Escucha un comando. Devuelve (texto, Command o None).

        Termina cuando Vosk detecta el final de una frase o al pasar
        'timeout' segundos. Bloquea hasta entonces: debe ejecutarse en un
        hilo aparte para no congelar la interfaz.
        """
        phrases = grammar if grammar is not None else vosk_grammar()
        if grammar is None:
            save_grammar(phrases)  # la lista principal, para repetir el caso
        with VOSK_LOCK, step(f"lista cerrada: crear ({len(phrases)} frases)"):
            recognizer = KaldiRecognizer(
                self._model, SAMPLE_RATE, json.dumps(phrases)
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
        blocks = 0
        audio = bytearray()  # todo lo que se oyó, por si hace falta el segundo intento
        deadline = time.monotonic() + timeout
        try:
            while time.monotonic() < deadline:
                try:
                    block = audio_blocks.get(timeout=0.2)
                except queue.Empty:
                    continue
                audio.extend(block)
                blocks += 1
                with VOSK_LOCK:
                    complete = recognizer.AcceptWaveform(block)
                    raw = recognizer.Result() if complete else ""
                if complete:
                    text = json.loads(raw)["text"]
                    if text:
                        break  # ya hay una frase completa
            else:
                # Se acabó el tiempo: recoge lo que se alcanzó a oír
                with VOSK_LOCK:
                    raw = recognizer.FinalResult()
                text = json.loads(raw)["text"]
        finally:
            stream.stop()
            stream.close()
            with VOSK_LOCK:
                del recognizer  # se libera con el candado puesto
        crumb(f"lista cerrada: oyó {text!r} ({blocks} bloques, "
              f"{len(audio) / 32000:.1f} s)")

        command = parse_command(text)
        if command is None and audio and grammar is None:
            # La lista cerrada oyó algo pero no era un comando: puede ser una
            # pregunta por una palabra que no está en la lista
            open_text, open_command = self._open_word(bytes(audio))
            if open_command is not None:
                return open_text, open_command
        if command is not None and command.action == "vocabulary.show":
            heard, heard_category = self._heard_word(bytes(audio))
            if heard:
                command = replace(
                    command, heard=heard, heard_category=heard_category
                )
        return text, command
