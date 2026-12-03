try:
    import winsound  # solo existe en Windows
except ImportError:
    winsound = None

from core.paths import app_dir

# Los sonidos son archivos .wav en assets/sounds (los crea make_sounds.py).
# Para cambiar un sonido, se cambian las notas de make_sounds.py y se vuelve
# a ejecutar ese archivo.
SOUND_NAMES = ("wake", "ok", "error")
# wake  = oyó la frase de activación
# ok    = entendió el comando
# error = oyó algo, pero no era un comando válido

KEEPALIVE_RATE = 44100
_keepalive_stream = None


def sound_path(name):
    """Ruta del archivo .wav de un sonido (funciona también empaquetada)."""
    return app_dir() / "assets" / "sounds" / f"{name}.wav"


def play(name, enabled=True):
    """Reproduce un sonido en segundo plano. Devuelve True si lo inició."""
    if not enabled or winsound is None or name not in SOUND_NAMES:
        return False
    path = sound_path(name)
    if not path.exists():
        return False
    try:
        # SND_ASYNC: suena sin congelar la interfaz
        winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
    except RuntimeError:
        return False  # sin salida de audio: se omite, sin error
    return True


def _keepalive_callback(outdata, frames, time_info, status):
    outdata.fill(0)


def start_keepalive():
    """Mantiene despierta la salida de audio con un flujo de silencio.

    Algunos monitores (HDMI/DisplayPort) apagan el audio tras unos segundos
    sin sonido y se tragan el primer bip. Un flujo de silencio abierto evita
    que se duerma. Devuelve True si quedó activo.
    """
    global _keepalive_stream
    if winsound is None or _keepalive_stream is not None:
        return False
    try:
        import sounddevice as sd

        stream = sd.OutputStream(
            samplerate=KEEPALIVE_RATE,
            channels=1,
            dtype="int16",
            callback=_keepalive_callback,
        )
        stream.start()
    except Exception:
        return False  # sin salida de audio: los sonidos se omiten igual
    _keepalive_stream = stream
    return True


def stop_keepalive():
    """Cierra el flujo de silencio (al cerrar la aplicación)."""
    global _keepalive_stream
    stream, _keepalive_stream = _keepalive_stream, None
    if stream is None:
        return
    try:
        stream.stop()
        stream.close()
    except Exception:
        pass