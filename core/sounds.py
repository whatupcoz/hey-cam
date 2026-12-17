import time
try:
    import winsound  # solo existe en Windows
except ImportError:
    winsound = None

from core.paths import app_dir

# Los sonidos son archivos .wav en assets/sounds. Los tres primeros (pitidos)
# los crea make_sounds.py; "ticket" y "freeze" son grabaciones (ver CREDITS.txt
# en esa carpeta).
SOUND_NAMES = ("wake", "ok", "error", "ticket", "freeze", "hand")
# wake   = oyó la frase de activación
# ok     = entendió el comando
# error  = oyó algo, pero no era un comando válido
# ticket = se sumaron tickets a un estudiante
# freeze = se le puso un congelamiento (Spanish freeze) a un estudiante
# hand   = la camara vio la primera mano levantada (Hands Up)

# Ticket y freeze tienen prioridad: si uno sono hace poco, el "ok" del
# comando no suena (winsound corta el sonido anterior y lo taparia).
PRIORITY_SOUNDS = ("ticket", "freeze")
PRIORITY_HOLD = 1.5   # segundos
_last_priority = None


def should_skip(name, now, last_priority, hold=PRIORITY_HOLD):
    """True si el sonido 'ok' debe callarse porque ticket o freeze sono hace poco."""
    return (
        name == "ok"
        and last_priority is not None
        and 0 <= now - last_priority < hold
    )

# Comandos que ponen SU PROPIO sonido (ticket o freeze) cuando se aplican
OWN_SOUND_ACTIONS = ("tracker.tickets", "tracker.freeze")


def sounds_itself(action):
    """True si el comando pone su propio sonido (tickets o freeze)."""
    return action in OWN_SOUND_ACTIONS


def confirm_and_run(action, dispatch, confirm):
    """Ejecuta un comando y suena el "ok" de confirmación. Devuelve lo que
    devuelve `dispatch`.

    Normalmente el "ok" suena primero (respuesta inmediata). Los comandos de
    ticket y freeze ponen su propio sonido al aplicarse: si el "ok" ya
    estuviera sonando, el sonido nuevo lo cortaría a medias y se oirían
    juntos (más si el computador es lento y tarda en aplicar el cambio). Con
    ellos el "ok" va DESPUES, y play() lo calla si el comando ya puso su sonido.
    """
    if not sounds_itself(action):
        confirm()
        return dispatch()
    try:
        return dispatch()
    finally:
        confirm()


KEEPALIVE_RATE = 44100
_keepalive_stream = None


def sound_path(name):
    """Ruta del archivo .wav de un sonido (funciona también empaquetada)."""
    return app_dir() / "assets" / "sounds" / f"{name}.wav"


def sound_for_change(kind, applied):
    """Qué sonido corresponde a un cambio en el marcador, o None si ninguno.

    kind: "tickets" o "freezes". applied: lo que realmente cambió (positivo =
    se sumó). Al restar o quitar un congelamiento no suena nada.
    """
    if applied <= 0:
        return None
    return {"tickets": "ticket", "freezes": "freeze"}.get(kind)


def play(name, enabled=True):
    """Reproduce un sonido en segundo plano. Devuelve True si lo inició."""
    if not enabled or winsound is None or name not in SOUND_NAMES:
        return False
    global _last_priority
    now = time.monotonic()
    if should_skip(name, now, _last_priority):
        return False
    if name in PRIORITY_SOUNDS:
        _last_priority = now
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