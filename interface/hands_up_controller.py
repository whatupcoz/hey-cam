"""Hands Up: junta la cola, la pantalla del aula, la voz, la camara y la pagina del panel.

La cola (core/raise_queue.py) no sabe de nada de esto; aqui se le ponen los
nombres del grupo activo y se avisa a la pantalla y al panel cada vez que
cambia. Quien levanta la mano llega por un toque en el panel o por la camara
(una tarjeta a la vista); las dos terminan en add().

Cada mano levantada y cada turno atendido se guarda como un hecho (para el
reporte de participacion); nada de eso toca los tickets.
"""

import logging
import time

from core.hand_tracker import HandTracker
from core.raise_queue import RaiseQueue
from core.sounds import play
from interface.hands_up_card import HandsUpCard
from interface.hands_up_widget import HandsUpWidget

log = logging.getLogger(__name__)

HIDDEN_NOTE = (
    "Hands Up is hidden in Display Settings, so the camera stays off. "
    "Show it there to use the camera."
)
CAMERA_NOTE = (
    "Off by default. While it is on, students see a small “Camera on” "
    "notice. Nothing is saved or sent."
)


class HandsUpController:
    def __init__(self, get_store, settings, sound_enabled=lambda: True):
        self._get_store = get_store
        self._sound_enabled = sound_enabled
        self._display_visible = True   # Display Settings: si los estudiantes lo ven
        self._settings = settings
        self.queue = RaiseQueue()
        self.cards = HandTracker()   # que tarjetas cuentan como mano levantada
        self.worker = None           # hilo de la camara, mientras esta encendida
        self.widget = HandsUpWidget()
        self.card = HandsUpCard()
        self.card.on_add = self.add
        self.card.on_remove = self.remove
        self.card.on_next = self.next_student
        self.card.on_clear = self.clear
        self.card.on_full = self.set_full
        self.card.on_camera = self.set_camera
        self.card.on_camera_index = self._camera_index_chosen
        self.card.set_camera_choice(self._settings.get("hands_up_camera"))

    # ---------- el grupo activo ----------

    def students(self):
        """[(numero, nombre)] del grupo activo."""
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is None:
                return []
            return [(s.number, s.name) for s in store.students(class_id)]
        except Exception:
            log.exception("Hands Up: no se pudieron leer los estudiantes")
            return []

    def _group_name(self):
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is None:
                return ""
            return next((c.name for c in store.classes() if c.id == class_id), "")
        except Exception:
            return ""

    def _names(self):
        return {number: name for number, name in self.students()}

    def _label(self, number, names=None):
        names = self._names() if names is None else names
        return names.get(number) or f"Student {number}"

    def entries(self):
        names = self._names()
        return [(n, self._label(n, names)) for n in self.queue.numbers()]

    def group_changed(self):
        """Cambio el grupo activo: salen de la cola quienes no estan en el nuevo."""
        self.queue.drop_missing([n for n, _ in self.students()])
        self.cards.reset()
        self.card.set_group(self._group_name())
        self.card.set_students(self.students())
        self._changed()

    def show_page(self):
        """Se abrio la pagina Hands Up: se lee de nuevo el grupo."""
        self.group_changed()

    # ---------- cambios de la cola ----------

    def class_started(self):
        """Empezo una clase (Class Flow): desde aqui cuentan las manos del reporte."""
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is not None:
                store.mark_class_start(class_id)
        except Exception:
            log.exception("Hands Up: no se pudo anotar el inicio de la clase")

    def add(self, number, source="manual"):
        valid = {n for n, _ in self.students()}
        if number not in valid:
            return f"Estudiante {number} no esta en el grupo"
        name = self._label(number)
        was_empty = not self.queue.numbers()
        if not self.queue.add(number):
            return f"{name} ya esta en la cola"
        if source == "camera" and was_empty:
            play("hand", self._sound_enabled())   # aviso corto solo a la primera
        self._log(number, "raised", source)
        self._changed()
        return f"{name} levanto la mano"

    def remove(self, number):
        """Quitar a alguien de la cola con la X = fue un error: la mano que se
        habia contado tambien se borra del registro."""
        if self.queue.remove(number):
            self.cards.release(number)
            self._undo(number)
            self._changed()

    def next_student(self):
        attended = self.queue.next()
        if attended is None:
            return "Nadie ha levantado la mano"
        self._log(attended, "attended")
        self.cards.release(attended)
        self._changed()
        first = self.queue.first()
        if first is None:
            return "Cola vacia"
        return f"Siguiente: {self._label(first)}"

    def clear(self):
        numbers = self.queue.numbers()
        count = self.queue.clear()
        for number in numbers:
            self.cards.release(number)
        # Vaciar la cola es "empezar de nuevo": la lista completa se cierra y
        # queda a la vista el personaje en reposo ("No hands yet").
        self.set_full(False)
        self.widget.show_idle()
        if count:
            self._changed()
            return "Cola vaciada"
        return "La cola ya estaba vacia"

    def set_full(self, full):
        self.widget.set_full(full)
        self.card.set_full(full)

    def _undo(self, number):
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is not None:
                store.undo_hand_raise(class_id, number)
        except Exception:
            log.exception("Hands Up: no se pudo deshacer la mano")

    def _log(self, number, kind, source="manual"):
        """Guarda el hecho (levanto la mano / fue atendido). Si falla, la
        clase sigue: es un dato de apoyo, no algo que deba interrumpirla."""
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is not None:
                store.log_hand_event(class_id, number, kind, source)
        except Exception:
            log.exception("Hands Up: no se pudo guardar el evento")

    # ---------- camara ----------

    def set_camera(self, on):
        """Enciende o apaga la camara. Con Hands Up oculto en Display Settings
        no se enciende (no habria aviso para los estudiantes). Devuelve True
        si quedo como se pidio."""
        if on:
            if not self._display_visible:
                self.card.set_camera_state(False, HIDDEN_NOTE)
                return False
            self._start_camera()
        else:
            self._stop_camera()
        return True

    def set_display_visible(self, visible):
        """Display Settings cambio. Si se oculta con la camara encendida, se apaga."""
        self._display_visible = bool(visible)
        if not self._display_visible and self.worker is not None:
            self._stop_camera(HIDDEN_NOTE)

    def _camera_index_chosen(self, index):
        self._settings.set("hands_up_camera", int(index))
        self._settings.save()

    def _start_camera(self):
        if self.worker is not None:
            return
        from interface.camera_worker import CameraWorker   # OpenCV solo si se usa

        self.cards.reset()
        self.worker = CameraWorker(self._settings.get("hands_up_camera"))
        self.worker.seen.connect(self._on_seen)
        self.worker.failed.connect(self._camera_failed)
        self.worker.opened.connect(self._camera_opened)
        self.worker.start()
        self.widget.set_camera(True)
        self.card.set_camera_state(True, "Opening the camera...")

    def _stop_camera(self, note=None):
        worker, self.worker = self.worker, None
        if worker is not None:
            worker.stop()
        self.cards.reset()
        self.widget.set_camera(False)
        self.card.set_camera_state(False, note or CAMERA_NOTE)

    def _camera_opened(self, width, height):
        self.card.set_camera_state(
            True, f"Camera on ({width}x{height}). Nothing is saved or sent."
        )

    def _camera_failed(self, message):
        self._stop_camera(message)

    def _on_seen(self, numbers):
        for number in self.cards.update(numbers, time.monotonic()):
            log.info("Hands Up: la camara vio la tarjeta %s levantada", number)
            self.add(number, source="camera")

    def _changed(self):
        entries = self.entries()
        self.widget.set_entries(entries)
        self.card.set_queue(entries)

    # ---------- voz ----------

    def handle_command(self, command):
        action = command.action
        if action == "hands.next":
            return self.next_student()
        if action == "hands.clear":
            return self.clear()
        if action == "hands.show":
            self.set_full(True)
            return "Lista de manos abierta"
        if action == "hands.hide":
            self.set_full(False)
            return "Lista de manos cerrada"
        if action == "hands.camera_on":
            if not self.set_camera(True):
                return "Camara apagada: Hands Up esta oculto en Display Settings"
            return "Camara encendida"
        if action == "hands.camera_off":
            self.set_camera(False)
            return "Camara apagada"
        return None

    # ---------- pantalla ----------

    def set_presenting(self, presenting):
        self.widget.set_presenting(presenting)

    def reposition(self):
        if self.widget.isVisible():
            self.widget.reposition()

    def close(self):
        self._stop_camera()
        self.widget.close()
