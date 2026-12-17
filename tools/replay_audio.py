"""Hey Cam: repite en este computador el audio que estaba analizando Hey Cam
justo antes de un cierre brusco (herramienta aparte de la app).

Hey Cam guarda en %APPDATA%\\HeyCam el ultimo audio (last_audio.pcm) y la ultima
lista de comandos (last_grammar.json). Copia esos archivos del portatil a la
carpeta HeyCam de este computador (o pasalos con --audio y --grammar) y ejecuta:

    python -X faulthandler tools\\replay_audio.py
    python -X faulthandler tools\\replay_audio.py --times 20

Hace dos cosas, las mismas que hace la app: pasa el audio por el reconocedor
sin lista (con 5 lecturas) y por el de lista cerrada. Si algo se cae, Python
muestra en que linea. No cambia nada ni guarda audio nuevo.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from core.crash_diagnostics import AUDIO_FILE, GRAMMAR_FILE, data_folder


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", default=str(data_folder() / AUDIO_FILE))
    parser.add_argument("--grammar", default=str(data_folder() / GRAMMAR_FILE))
    parser.add_argument("--times", type=int, default=3)
    args = parser.parse_args()

    if not os.path.exists(args.audio):
        print(f"No encuentro el audio: {args.audio}")
        return 1
    audio = open(args.audio, "rb").read()
    print(f"Audio: {len(audio) / 32000:.1f} s")

    from vosk import KaldiRecognizer
    from voice.speech_recognition import SAMPLE_RATE, CommandRecognizer

    print("Cargando el modelo de voz (unos segundos)...")
    recognizer = CommandRecognizer()
    phrases = None
    if os.path.exists(args.grammar):
        phrases = json.load(open(args.grammar, encoding="utf-8"))
        print(f"Lista de comandos: {len(phrases)} frases")
    else:
        print("Sin last_grammar.json: solo se prueba el reconocedor sin lista.")

    for attempt in range(1, args.times + 1):
        print(f"--- vuelta {attempt} de {args.times}")
        print("  sin lista :", recognizer._transcripts(audio)[:2])
        if phrases is not None:
            closed = KaldiRecognizer(
                recognizer._model, SAMPLE_RATE, json.dumps(phrases)
            )
            for start in range(0, len(audio), 4000):
                closed.AcceptWaveform(audio[start:start + 4000])
            print("  lista cerrada:", json.loads(closed.FinalResult())["text"])
    print("Terminado sin cierres.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
