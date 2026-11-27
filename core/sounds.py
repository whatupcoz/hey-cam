import threading

try:
    import winsound  # solo existe en Windows
except ImportError:
    winsound = None

# Cada sonido es una lista de notas: (frecuencia en Hz, duración en milisegundos).
# Para cambiar un sonido, basta con cambiar estos números.
SOUNDS = {
    "wake": [(880, 120)],              # oyó la frase de activación
    "ok": [(784, 80), (1047, 110)],    # entendió el comando: dos notas que suben
    "error": [(330, 260)],             # oyó algo, pero no era un comando válido
}

_lock = threading.Lock()  # evita que dos sonidos se pisen


def play(name, enabled=True):
    """Reproduce un sonido en segundo plano. Devuelve True si lo inició."""
    notes = SOUNDS.get(name)
    if not enabled or notes is None or winsound is None:
        return False
    threading.Thread(target=_play_notes, args=(notes,), daemon=True).start()
    return True


def _play_notes(notes):
    with _lock:
        for frequency, duration in notes:
            try:
                winsound.Beep(frequency, duration)
            except RuntimeError:
                return  # sin salida de audio: se omite, sin error