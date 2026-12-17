"""Volver a buscar los dispositivos de audio (micrófonos) sin cerrar la app.

PortAudio, la librería de audio, lee la lista de dispositivos una sola vez
al arrancar. Para ver un micrófono conectado después hay que cerrar y volver
a iniciar la librería, y eso cierra todos los flujos de audio abiertos.
"""
import logging

log = logging.getLogger(__name__)


def rescan_audio(sd, before=None, after=None):
    """Reinicia PortAudio para que vea los dispositivos recién conectados.

    `sd` es el módulo sounddevice. `before` se llama antes de reiniciar (para
    cerrar los flujos propios) y `after` al terminar, haya salido bien o no
    (para volver a abrirlos). Devuelve True si la lista se pudo actualizar.
    """
    if before is not None:
        before()
    try:
        sd._terminate()
        sd._initialize()
        return True
    except Exception:
        log.exception("No se pudo volver a buscar los dispositivos de audio")
        return False
    finally:
        if after is not None:
            after()


def refresh_message(count):
    """Texto que confirma al profesor que la lista se volvió a leer."""
    noun = "microphone" if count == 1 else "microphones"
    return f"List updated: {count} {noun} found"
