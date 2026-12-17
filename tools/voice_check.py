"""Hey Cam: prueba del reconocimiento de voz (herramienta aparte de la app).

Por cada frase muestra tres cosas:
  1. lo que oyo la LISTA CERRADA (la que decide los comandos),
  2. lo que oyo el RECONOCEDOR LIBRE (el que busca palabras fuera de la lista),
  3. que haria Hey Cam con eso, y si no hace nada, por que.

Usa el mismo modelo, el mismo microfono guardado y las mismas palabras (lista
de la clase y biblioteca) que la app. No cambia nada: la biblioteca se abre
solo para leer, no se guarda audio, y el unico archivo que escribe es
voice_check_results.txt (texto) en la carpeta desde donde lo ejecutas.

Cierra Hey Cam antes de usarla (el microfono no se puede abrir dos veces).

Uso, desde la carpeta del proyecto:
    python tools\\voice_check.py                 (recorre las frases de la hoja)
    python tools\\voice_check.py --free          (escucha lo que digas, sin lista)
    python tools\\voice_check.py --no-library    (sin tus palabras: todo cuenta
                                                  como "fuera de la lista")
    python tools\\voice_check.py --list          (ver los microfonos)
    python tools\\voice_check.py --device 3      (usar ese microfono)
    python tools\\voice_check.py --start 5       (empezar en la prueba 5)
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from core.command_processor import parse_command
from modules.vocabulary import open_words
from modules.vocabulary.open_words import parse_phrase, phrase_options

RESULTS_FILE = "voice_check_results.txt"
LISTEN_SECONDS = 5.0
ATTEMPTS = 3

# Las pruebas de la hoja de pruebas de voz: (numero, frase)
TESTS = [
    ("1", "what's the meaning of toothbrush"),
    ("2", "what's the meaning of notebook"),
    ("3", "what's the meaning of haircut"),
    ("4", "what's the meaning of ice cream"),
    ("5", "what's the meaning of bus stop"),
    ("6", "what's the meaning of living room"),
    ("7", "compound noun ice cream"),
    ("8", "compound noun bus stop"),
    ("9", "compound noun toothbrush"),
    ("10", "compound noun mother in law"),
    ("11", "compound noun"),
    ("12", "phrasal verb"),
    ("12b", "expression"),
    ("13", "what does toothbrush mean"),
    ("14", "define ice cream"),
]


# ---------- que haria Hey Cam (sin microfono, se puede probar solo) ----------

def why_nothing(text):
    """Por que un texto del reconocedor libre no se acepta como pedido de una
    palabra. Es una explicacion para la persona, no cambia nada."""
    phrase = " ".join(str(text).lower().split())
    if not phrase:
        return "el reconocedor libre no oyo nada"
    phrase = " ".join(open_words._strip_leading_filler(phrase.split()))
    if any(phrase == form for form, _category in open_words._PREFIXES):
        return "solo se dijo el tipo: falta la palabra que sigue (por ejemplo: compound noun ice cream)"
    for form, _category in open_words._PREFIXES:
        if phrase.startswith(form + " "):
            parts = open_words._strip_leading_filler(phrase[len(form) + 1:].split())
            if not parts:
                return "despues del tipo solo hay relleno: falta la palabra"
            if not 1 <= len(parts) <= open_words.MAX_PHRASE_WORDS:
                return (
                    f"despues del tipo hay {len(parts)} palabras "
                    f"(solo se aceptan de 1 a {open_words.MAX_PHRASE_WORDS})"
                )
            if len(parts) == 1 and parts[0] in open_words.STOP_WORDS:
                return f"'{parts[0]}' es una palabra de relleno, no una palabra a definir"
            return "la palabra que sigue al tipo no sirve (muy corta o con simbolos)"
    for frame in open_words.OPEN_FRAMES:
        match = frame.fullmatch(phrase)
        if match is not None:
            parts = open_words._strip_leading_filler(match.group(1).split())
            if len(parts) > open_words.MAX_OPEN_WORDS:
                return (
                    f"despues de la frase hay {len(parts)} palabras "
                    f"(se aceptan hasta {open_words.MAX_OPEN_WORDS})"
                )
            if parts and (parts[0] in open_words.STOP_WORDS
                          or parts[-1] in open_words.STOP_WORDS):
                return "lo pedido empieza o termina en una palabra de relleno"
            return "la palabra no sirve (muy corta, con numeros o simbolos)"
    return (
        "no tiene una forma conocida: ni 'what's the meaning of X', 'what does X "
        "mean' o 'define X', ni un tipo (noun, verb, phrasal verb, compound noun, "
        "expression, profession) delante"
    )


def describe_outcome(closed_text, free_texts):
    """Lo que Hey Cam haria con estas dos lecturas: (resumen, motivo).

    closed_text: lo que oyo la lista cerrada. free_texts: lecturas del
    reconocedor libre, la mejor primero. El motivo solo se llena cuando no
    pasa nada."""
    command = parse_command(closed_text)
    if command is None:
        options = phrase_options(free_texts)
        if options:
            shown = ", ".join(
                f"'{phrase}'" + (f" ({category})" if category else "")
                for phrase, category in options
            )
            if len(options) == 1:
                return f"buscaria {shown} (palabra fuera de la lista)", ""
            return f"ofreceria elegir entre: {shown}", ""
        best = free_texts[0] if free_texts else ""
        return "NO HARIA NADA", why_nothing(best)
    if command.action == "vocabulary.show":
        what = f"'{command.text}'" + (f" ({command.category})" if command.category else "")
        heard = parse_phrase(free_texts[0], loose=True) if free_texts else None
        if heard is not None and heard[0] != command.text:
            return (
                f"mostraria {what}, pero el reconocedor libre oyo '{heard[0]}': "
                "ofreceria elegir entre las dos",
                "",
            )
        return f"mostraria {what} (palabra de la lista)", ""
    return f"ejecutaria el comando {command.action}", ""


# ---------- microfono y modelo (solo en tu computador) ----------

def load_vocabulary(recognizer, use_library):
    """Entrega a la lista de comandos las mismas palabras que usa la app,
    leyendo la biblioteca solo para lectura. Devuelve un texto de resumen."""
    import sqlite3
    from pathlib import Path

    from core.command_processor import set_vocabulary_categories, set_vocabulary_words
    from modules.vocabulary.class_words import ClassWordStore
    from modules.vocabulary.vocabulary_library import default_library_folder
    from modules.vocabulary.voice_vocabulary import VoiceVocabulary

    folder = Path(default_library_folder())
    entries = []
    if use_library:
        database = folder / "vocabulary.db"
        if database.exists():
            connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
            try:
                entries = connection.execute(
                    "SELECT word, category FROM entries"
                ).fetchall()
            finally:
                connection.close()

    class Empty:
        def load(self):
            return ""

    store = ClassWordStore(folder / "class_words.txt") if use_library else Empty()
    voice = VoiceVocabulary(
        store,
        lambda: [word for word, _ in entries],
        lambda: recognizer.knows_word,  # la app le pasa una funcion que devuelve la funcion
        set_vocabulary_words,
        library_categories=lambda: {word: cat for word, cat in entries if cat},
        apply_categories=set_vocabulary_categories,
    )
    voice.refresh()
    return (
        f"{len(voice.usable)} palabras se pueden pedir por voz"
        + ("" if use_library else " (modo --no-library: ninguna)")
    )


def pick_device(args):
    from core.settings import Settings
    from voice.microphone import find_device_index, list_input_devices

    if args.device is not None:
        return args.device, f"microfono {args.device}"
    settings = Settings()
    settings.load()
    name = settings.get("microphone")
    index = find_device_index(name) if name else None
    if index is not None:
        return index, name
    devices = list_input_devices()
    if devices:
        return devices[0][0], devices[0][1]
    return None, ""


def listen(recognizer_model, device, grammar_json):
    """Escucha igual que la app (termina cuando Vosk detecta el fin de la
    frase). Devuelve (lectura de la lista cerrada, audio)."""
    import json
    import queue

    import sounddevice as sd
    from vosk import KaldiRecognizer

    from voice.microphone import BLOCK_SIZE, SAMPLE_RATE

    closed = KaldiRecognizer(recognizer_model, SAMPLE_RATE, grammar_json)
    blocks = queue.Queue()

    def on_audio(indata, frames, time_info, status):
        blocks.put(bytes(indata))

    stream = sd.RawInputStream(
        device=device, samplerate=SAMPLE_RATE, channels=1,
        dtype="int16", blocksize=BLOCK_SIZE, callback=on_audio,
    )
    stream.start()
    audio = bytearray()
    text = ""
    deadline = time.monotonic() + LISTEN_SECONDS
    try:
        while time.monotonic() < deadline:
            try:
                block = blocks.get(timeout=0.2)
            except queue.Empty:
                continue
            audio.extend(block)
            if closed.AcceptWaveform(block):
                text = json.loads(closed.Result())["text"]
                if text:
                    break
        else:
            text = json.loads(closed.FinalResult())["text"]
    finally:
        stream.stop()
        stream.close()
    return text, bytes(audio)


def main():
    parser = argparse.ArgumentParser(description="Prueba del reconocimiento de voz de Hey Cam")
    parser.add_argument("--list", action="store_true", help="ver los microfonos")
    parser.add_argument("--device", type=int, help="indice del microfono")
    parser.add_argument("--free", action="store_true", help="escuchar sin frases guia")
    parser.add_argument("--no-library", action="store_true",
                        help="no usar tus palabras (todo queda fuera de la lista)")
    parser.add_argument("--start", default="1", help="numero de prueba con el que empezar")
    args = parser.parse_args()

    if args.list:
        from voice.microphone import list_input_devices
        for index, name in list_input_devices():
            print(f"  {index}: {name}")
        return 0

    import json

    from core.command_processor import vosk_grammar
    from core.sounds import play
    from voice.speech_recognition import CommandRecognizer

    device, device_name = pick_device(args)
    if device is None:
        print("No encontre ningun microfono.")
        return 1
    print("Cargando el modelo de voz (unos segundos)...")
    recognizer = CommandRecognizer()
    summary = load_vocabulary(recognizer, not args.no_library)
    grammar_json = json.dumps(vosk_grammar())
    print(f"Microfono: {device_name}\n{summary}\n")

    out = open(RESULTS_FILE, "a", encoding="utf-8")
    out.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M')} | {device_name} | {summary} ===\n")

    def one_try(label, expected):
        play("wake", True)
        print("  ...habla ahora")
        text, audio = listen(recognizer._model, device, grammar_json)
        free = recognizer._transcripts(audio) if audio else []
        result, reason = describe_outcome(text, free)
        print(f"  Lista cerrada oyo : {text!r}")
        for number, item in enumerate(free, 1):
            print(f"  Libre oyo ({number})    : {item!r}")
        if not free:
            print("  Libre oyo         : (nada)")
        print(f"  Hey Cam          : {result}")
        if reason:
            print(f"  Motivo           : {reason}")
        out.write(
            f"[{label}] dije={expected!r} | cerrada={text!r} | libre={free!r} | {result}"
            + (f" | motivo: {reason}" if reason else "") + "\n"
        )
        out.flush()

    try:
        if args.free:
            print("Modo libre: di lo que quieras. Escribe q + Enter para salir.\n")
            count = 0
            while input("Enter para escuchar > ").strip().lower() != "q":
                count += 1
                one_try(f"libre {count}", "")
            return 0

        started = False
        for number, phrase in TESTS:
            if number == args.start:
                started = True
            if not started:
                continue
            print(f"\n=== Prueba {number}: di  \"{phrase}\"")
            for attempt in range(1, ATTEMPTS + 1):
                answer = input(f"Intento {attempt}/{ATTEMPTS}: Enter para escuchar, "
                               "s = siguiente prueba, q = salir > ").strip().lower()
                if answer == "q":
                    return 0
                if answer == "s":
                    break
                one_try(f"{number}-{attempt}", phrase)
        print("\nListo. Los resultados quedaron en", os.path.abspath(RESULTS_FILE))
        return 0
    finally:
        out.close()


if __name__ == "__main__":
    sys.exit(main())
