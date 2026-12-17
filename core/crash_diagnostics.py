"""Diagnóstico de cierres bruscos del motor de voz (libvosk.dll).

Un cierre dentro de libvosk.dll no deja ningún error en heycam.log: Windows
cierra el programa antes de que Python pueda escribir nada. Este módulo deja
pistas en la carpeta de datos (%APPDATA%\\HeyCam):

  crash.log          faulthandler: si el programa se cae, escribe aquí en qué
                     línea de Python estaba cada hilo.
  last_audio.pcm     el último audio que pasó por el reconocedor sin lista
                     (se reescribe cada vez; no se acumula).
  last_grammar.json  la última lista de comandos que se dio al reconocedor.
  heycam.log         migas de pan "vosk: ..." antes y después de cada llamada.

Con el audio y la lista guardados, tools\\replay_audio.py repite en otro
computador exactamente lo que pasó justo antes del cierre.

VOSK_LOCK: un candado para que dos hilos no usen el modelo de voz a la vez
(escuchar, reconocer sin lista, preguntar si una palabra existe).
"""
import faulthandler
import hashlib
import json
import logging
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from core.settings import default_settings_path

CRASH_LOG = "crash.log"
OLD_CRASH_LOG = "crash.old.log"
AUDIO_FILE = "last_audio.pcm"
GRAMMAR_FILE = "last_grammar.json"
MAX_LOG_BYTES = 200_000

VOSK_LOCK = threading.RLock()

_log = logging.getLogger("heycam")
_crash_file = None  # el archivo debe seguir abierto mientras corra faulthandler
_grammar_hash = None


def data_folder():
    return default_settings_path().parent


def enable(folder=None, install_handler=True):
    """Activa faulthandler hacia crash.log. Devuelve True si quedó activo.
    Nunca lanza errores: sin permisos de escritura, la app sigue igual."""
    global _crash_file
    try:
        folder = Path(folder) if folder is not None else data_folder()
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / CRASH_LOG
        if path.exists() and path.stat().st_size > MAX_LOG_BYTES:
            path.replace(folder / OLD_CRASH_LOG)  # no crece sin límite
        handle = open(path, "a", encoding="utf-8")
        handle.write(
            f"=== Hey Cam iniciado {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n"
        )
        handle.flush()
        if install_handler:
            faulthandler.enable(file=handle, all_threads=True)
        _crash_file = handle
        return True
    except Exception:
        return False


def crumb(text):
    """Una línea en heycam.log: si hay un cierre, la última dice dónde fue."""
    _log.info("vosk[%s]: %s", threading.get_ident() % 10000, text)


@contextmanager
def step(name):
    """Anota el inicio y el fin (con su duración) de una llamada a Vosk."""
    started = time.monotonic()
    crumb(f"{name}: inicio")
    try:
        yield
    except Exception as error:
        crumb(f"{name}: ERROR {type(error).__name__}: {error}")
        raise
    crumb(f"{name}: fin ({time.monotonic() - started:.2f} s)")


def save_audio(audio, folder=None):
    """Guarda (reemplazando) el audio que está por analizarse. Nunca lanza."""
    try:
        folder = Path(folder) if folder is not None else data_folder()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / AUDIO_FILE).write_bytes(bytes(audio))
        return True
    except Exception:
        return False


def save_grammar(grammar, folder=None):
    """Guarda la lista de comandos, solo si cambió desde la última vez."""
    global _grammar_hash
    try:
        text = json.dumps(list(grammar))
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
        if digest == _grammar_hash:
            return False
        folder = Path(folder) if folder is not None else data_folder()
        folder.mkdir(parents=True, exist_ok=True)
        (folder / GRAMMAR_FILE).write_text(text, encoding="utf-8")
        _grammar_hash = digest
        return True
    except Exception:
        return False
