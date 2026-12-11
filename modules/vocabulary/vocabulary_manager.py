import time
from dataclasses import dataclass

SPOTLIGHT_SECONDS = 10.0   # cuánto tiempo se ve la tarjeta grande
ROTATION_SECONDS = 6.0     # cuánto dura cada palabra en el modo discreto

IDLE = "idle"              # todavía no hay palabras
SPOTLIGHT = "spotlight"    # tarjeta grande de una palabra nueva
AMBIENT = "ambient"        # widget pequeño que va rotando las palabras


def normalize(text):
    """Minúsculas y espacios simples, para comparar palabras."""
    return " ".join(str(text).lower().split())


@dataclass(frozen=True)
class VocabEntry:
    """Una palabra de vocabulario lista para mostrar."""

    word: str
    definition: str = ""
    example: str = ""
    image_path: str = ""   # ruta local de la imagen; vacío = sin imagen
    meaning: str = ""      # sentido o contexto, para separar "bank" de "bank"
    category: str = ""     # tipo de palabra (profession, noun...); vacío = ninguno

    @property
    def key(self):
        """La misma palabra con el mismo sentido es la misma entrada."""
        return (normalize(self.word), normalize(self.meaning))


class VocabularySession:
    """Las palabras de la clase de hoy y qué se muestra en cada momento.

    No sabe nada de ventanas: la interfaz le pregunta qué mostrar y llama a
    tick() con frecuencia para que avance con el tiempo. El reloj se recibe de
    fuera para poder probarlo.

    Para animar, la interfaz puede mirar change_kind (qué pasó por última vez),
    changed_at (cuándo) y previous_index (qué palabra se veía antes).
    """

    def __init__(
        self,
        clock=time.monotonic,
        spotlight_seconds=SPOTLIGHT_SECONDS,
        rotation_seconds=ROTATION_SECONDS,
    ):
        self._clock = clock
        self.spotlight_seconds = spotlight_seconds
        self.rotation_seconds = rotation_seconds
        self.compact = False  # True = sin definición ni ejemplo en el modo discreto
        self._reset()

    def _reset(self):
        self.entries = []
        self.index = 0
        self.phase = IDLE
        self.paused = False
        self.previous_index = None
        self.change_kind = None   # "spotlight", "ambient", "rotate", "navigate", "empty"
        self.changed_at = 0.0
        self._spotlight_until = None
        self._rotate_at = None

    # ---------- consultas ----------

    def current(self):
        return self.entries[self.index] if self.entries else None

    def position(self):
        """(número de la palabra actual, total), por ejemplo (2, 6)."""
        return (self.index + 1, len(self.entries)) if self.entries else (0, 0)

    def words(self):
        return [entry.word for entry in self.entries]

    def spotlight_remaining(self):
        if self.phase != SPOTLIGHT:
            return 0.0
        return max(0.0, self._spotlight_until - self._clock())

    # ---------- cambios internos ----------

    def _mark(self, kind):
        self.change_kind = kind
        self.changed_at = self._clock()

    def _schedule_rotation(self):
        self._rotate_at = None if self.paused else self._clock() + self.rotation_seconds

    def _show_spotlight(self, index):
        self.previous_index = self.index if self.phase != IDLE else None
        self.index = index
        self.phase = SPOTLIGHT
        self._spotlight_until = self._clock() + self.spotlight_seconds
        self._rotate_at = None  # la rotación espera mientras se ve la tarjeta grande
        self._mark("spotlight")

    def _go_to(self, index, kind):
        self.previous_index = self.index
        self.index = index
        self.phase = AMBIENT
        self._spotlight_until = None
        self._schedule_rotation()
        self._mark(kind)

    # ---------- acciones ----------

    def add(self, entry):
        """Agrega una palabra al final y la muestra en grande. Si ya estaba
        (misma palabra y mismo sentido), no se duplica: se vuelve a mostrar.
        Devuelve su posición en la lista."""
        if not normalize(entry.word):
            raise ValueError("La palabra no puede estar vacía.")
        found = next(
            (i for i, item in enumerate(self.entries) if item.key == entry.key),
            None,
        )
        if found is None:
            self.entries.append(entry)
            found = len(self.entries) - 1
        self._show_spotlight(found)
        return found

    def update(self, entry):
        """Cambia los datos de una palabra que ya está (misma palabra y mismo
        sentido), por ejemplo su imagen, y la vuelve a mostrar en grande. Si no
        estaba, la agrega. Devuelve su posición en la lista."""
        if not normalize(entry.word):
            raise ValueError("La palabra no puede estar vacía.")
        found = next(
            (i for i, item in enumerate(self.entries) if item.key == entry.key),
            None,
        )
        if found is None:
            self.entries.append(entry)
            found = len(self.entries) - 1
        else:
            self.entries[found] = entry
        self._show_spotlight(found)
        return found

    def tick(self):
        """Hace avanzar el tiempo. Devuelve True si cambió lo que se ve."""
        now = self._clock()
        if self.phase == SPOTLIGHT and now >= self._spotlight_until:
            self.phase = AMBIENT
            self._spotlight_until = None
            self._schedule_rotation()
            self._mark("ambient")
            return True
        if self.phase == AMBIENT and self._rotate_at is not None and now >= self._rotate_at:
            if len(self.entries) > 1:
                # Aunque haya pasado mucho tiempo, avanza una sola palabra
                self._go_to((self.index + 1) % len(self.entries), "rotate")
                return True
            self._schedule_rotation()
        return False

    def next(self):
        if self.entries:
            self._go_to((self.index + 1) % len(self.entries), "navigate")

    def previous(self):
        if self.entries:
            self._go_to((self.index - 1) % len(self.entries), "navigate")

    def pause(self):
        self.paused = True
        self._rotate_at = None

    def resume(self):
        self.paused = False
        if self.phase == AMBIENT:
            self._schedule_rotation()

    def set_compact(self, compact):
        self.compact = bool(compact)

    def repeat_example(self):
        """Vuelve a mostrar en grande la palabra actual."""
        if self.entries:
            self._show_spotlight(self.index)

    def remove(self, index=None):
        """Quita una palabra (por defecto, la actual). Devuelve la palabra
        quitada, o None si no había ninguna."""
        if not self.entries:
            return None
        position = self.index if index is None else index
        if not 0 <= position < len(self.entries):
            raise IndexError("Esa palabra no existe.")
        removed = self.entries.pop(position)

        if not self.entries:
            self.index = 0
            self.phase = IDLE
            self.previous_index = None
            self._spotlight_until = None
            self._rotate_at = None
            self._mark("empty")
            return removed

        if position < self.index:
            self.index -= 1
        elif self.index >= len(self.entries):
            self.index = 0
        self.previous_index = None
        self.phase = AMBIENT
        self._spotlight_until = None
        self._schedule_rotation()
        self._mark("navigate")
        return removed

    def new_session(self):
        """Empieza una clase nueva. 'compact' es una preferencia y se conserva."""
        self._reset()