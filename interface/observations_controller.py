"""Controlador de observaciones: une el servidor del celular, la base del
seguimiento, Class Flow y observations.db.

EXPLORATORIO. Se crea una vez en el AppController, pero no hace nada hasta
que se llama start() (la tarjeta "Phone Notes" de Settings). Con el servidor
apagado no hay temporizador: cero carga para la app.

- La "foto" que ve el celular (grupo activo, estudiantes, clase de hoy, sus
  objetivos y la etapa de Class Flow) se arma aqui, en el hilo de la
  interfaz, y se renueva cada pocos segundos mientras el servidor esta
  encendido.
- Las notas que llegan del celular se recogen de la cola del servidor y se
  guardan aqui, tambien en el hilo de la interfaz (TrackerStore y SQLite lo
  exigen).
- Debe cerrarse ANTES que Class Flow y que el seguimiento.
- Nada de aqui debe tumbar la app: los errores se registran y se avisan.
"""

import logging
import socket
from datetime import date
from pathlib import Path

from PySide6.QtCore import QTimer

from core.companion_server import CompanionError, CompanionServer
from interface.slide_keys import press as press_slide_key
from core.observation_pdf import build_html, pdf_filename
from core.observation_report import build_report, report_filename
from core.observation_store import (
    ObservationStore,
    ObservationStoreError,
    default_observations_path,
)
from core.observations import (
    GENERAL_CODES,
    MODIFIER_LABELS,
    MODIFIERS,
    ObservationError,
    new_observation,
    stage_for,
)

log = logging.getLogger(__name__)

POLL_MS = 50             # cada cuanto se recoge lo que llego (slides al instante)
STATE_EVERY = 40         # cada 40 vueltas (~2 s) se renueva la foto
PAGE_PATH = Path(__file__).resolve().parent.parent / "assets" / "companion" / "notes.html"


def local_ip():
    """La IP de este PC en la red local (no envia nada por la red)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.254.254.254", 1))
        return probe.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        probe.close()


class ObservationsController:
    def __init__(self, parent, get_store, classflow):
        self._get_store = get_store   # funcion() -> TrackerStore o None
        self._classflow = classflow   # ClassFlowController (para la etapa)
        self._notes = None            # ObservationStore, se abre cuando hace falta
        self._server = None
        self._ticks = 0
        self.on_status = None         # funcion(texto) para avisar al docente
        self._slide_message = ""      # por que no se movio la presentacion

        self._timer = QTimer(parent)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self._poll)

    @property
    def running(self):
        return self._server is not None and self._server.running

    def phone_state(self):
        """'off' (apagado), 'waiting' (encendido, sin celular) o 'connected'."""
        if not self.running:
            return "off"
        return "connected" if self._server.phone_connected() else "waiting"

    @property
    def address(self):
        """La direccion para el celular, o None si el servidor esta apagado."""
        return self._server.address(local_ip()) if self.running else None

    # ---------- encender y apagar ----------

    def _ensure_notes(self):
        """Abre observations.db la primera vez. Lanza ObservationStoreError."""
        if self._notes is None:
            self._notes = ObservationStore()
        return self._notes

    def start(self):
        """Enciende el servidor. Devuelve un texto para el docente."""
        if self.running:
            return self._address_text()
        if self._get_store() is None:
            return "Notas: no se pudo abrir el seguimiento."
        try:
            self._ensure_notes()
            page = PAGE_PATH.read_text(encoding="utf-8")
            self._server = CompanionServer(page)
            self._server.start()
        except (ObservationStoreError, CompanionError, OSError) as error:
            log.exception("No se pudo encender el servidor del celular")
            self._server = None
            return f"Notas: {error}"
        self._push_state()
        self._ticks = 0
        self._timer.start()
        return self._address_text()

    def stop(self):
        self._timer.stop()
        if self._server is not None:
            try:
                self._server.stop()
            except Exception:
                log.exception("No se pudo apagar el servidor del celular")
            self._server = None

    def close(self):
        self.stop()
        if self._notes is not None:
            self._notes.close()
            self._notes = None

    def _address_text(self):
        return f"Notas en el celular: {self.address}"

    # ---------- objetivos ----------

    def objectives_groups(self):
        """([(id, nombre, clase de hoy)] de todos los grupos, id del activo) o
        None si no hay grupos. Lo usa la tarjeta "Class objectives"."""
        store = self._get_store()
        if store is None:
            return None
        classes = store.classes()
        if not classes:
            return None
        groups = [(c.id, c.name, store.lesson(c.id)) for c in classes]
        return groups, store.active_class_id()

    def objectives_for(self, class_id, lesson):
        """[(codigo, descripcion)] de esa clase de ese grupo."""
        notes = self._ensure_notes()
        return [(o.code, o.label) for o in notes.objectives(class_id, lesson)]

    def planned_objectives(self, class_id):
        """{clase: [(codigo, descripcion)]} de ese grupo."""
        notes = self._ensure_notes()
        plan = notes.planned_lessons(class_id)
        return {
            lesson: [(o.code, o.label) for o in objectives]
            for lesson, objectives in plan.items()
        }

    def save_objectives(self, class_id, lesson, items):
        """Guarda los objetivos de esa clase de ese grupo y devuelve los
        guardados. Puede lanzar ObservationError (reglas) o
        ObservationStoreError (archivo)."""
        notes = self._ensure_notes()
        saved = notes.set_objectives(class_id, lesson, items)
        if self.running:
            self._push_state()   # el celular ve los objetivos nuevos enseguida
        return [(o.code, o.label) for o in saved]

    # ---------- reporte ----------

    def write_report(self, only_if_notes=False, folder=None):
        """Escribe el reporte de la clase de hoy del grupo activo: un PDF
        (visual, con el bloque para la IA al final) en 'folder' y, de
        respaldo, el .txt en la carpeta de observaciones. Devuelve
        (ruta del PDF, None); si el PDF no se pudo crear, (ruta del .txt,
        None). Si no se escribio nada, (None, texto). Con only_if_notes=True
        no escribe nada cuando no hubo notas (para el fin de clase
        automatico) y devuelve (None, None).
        """
        store = self._get_store()
        if store is None:
            return None, "Notas: no se pudo abrir el seguimiento."
        class_id = store.active_class_id()
        if class_id is None:
            return None, "Notas: no hay grupo activo."
        try:
            notes_store = self._ensure_notes()
            info = next(c for c in store.classes() if c.id == class_id)
            lesson = store.reward_lesson(class_id)   # la de hoy si ya se dio
            today = date.today().isoformat()
            # El reporte es de ESTA clase: desde que empezo el ultimo Class Flow
            # de hoy (notas y manos levantadas). Sin Class Flow, como antes.
            start = store.last_class_start(class_id, today)
            notes = notes_store.observations(
                class_id, period=info.period, lesson=lesson, since=start
            )
            hands = (
                store.hand_event_counts(class_id, today, since=start)
                if start else {}
            )
            if not notes and not hands and only_if_notes:
                return None, None
            objectives = notes_store.objectives(class_id, lesson)
            students = [(s.number, s.name) for s in store.students(class_id)]
            text = build_report(
                info.name, lesson, notes, objectives, students, day=today,
                hands=hands,
            )
            backup = default_observations_path().parent / "observaciones"
            backup.mkdir(parents=True, exist_ok=True)
            txt_path = backup / report_filename(lesson, today)
            txt_path.write_text(text, encoding="utf-8")
        except Exception as error:
            log.exception("No se pudo escribir el reporte de observaciones")
            return None, f"Notas: no se pudo escribir el reporte ({error})"

        try:
            from interface.vocab_summary import write_pdf   # solo cuando hace falta
            target = Path(folder) if folder is not None else backup
            target.mkdir(parents=True, exist_ok=True)
            pdf_path = target / pdf_filename(info.name, lesson, today)
            write_pdf(
                build_html(
                    info.name, lesson, notes, objectives, students,
                    day=today, hands=hands,
                ),
                pdf_path,
            )
            return pdf_path, None
        except Exception:
            log.exception("No se pudo crear el PDF de observaciones")
            return txt_path, None

    def today_count(self):
        """Cuantas notas tiene la clase de hoy del grupo activo (0 si no se sabe)."""
        try:
            store = self._get_store()
            class_id = store.active_class_id() if store is not None else None
            if class_id is None:
                return 0
            info = next(c for c in store.classes() if c.id == class_id)
            lesson = store.reward_lesson(class_id)
            notes = self._ensure_notes().observations(
                class_id, period=info.period, lesson=lesson
            )
            return len(notes)
        except Exception:
            log.exception("No se pudieron contar las notas de hoy")
            return 0

    def class_completed(self):
        """Fin de una clase completa: guarda el reporte si hubo notas."""
        path, _ = self.write_report(only_if_notes=True)
        if path is not None:
            self._say(f"Reporte guardado: {path.name}")

    # ---------- la foto del estado ----------

    def _context(self):
        """(store, class_id, period, lesson, stage) de ahora, o None."""
        store = self._get_store()
        if store is None:
            return None
        class_id = store.active_class_id()
        if class_id is None:
            return None
        period = next(
            (c.period for c in store.classes() if c.id == class_id), 1
        )
        lesson = store.reward_lesson(class_id)   # la de hoy si ya empezo
        session = self._classflow.session
        stage = None
        if session is not None:
            stage = stage_for(
                session.started,
                session.finished,
                session.current_index,
                [s.name for s in session.plan.stages],
            )
        return store, class_id, period, lesson, stage

    def group_changed(self):
        """Cambio el grupo activo: el celular ve el grupo nuevo al instante."""
        if self.running:
            try:
                self._push_state()
            except Exception:   # las notas nunca deben tumbar la app
                log.exception("No se pudo actualizar el celular")

    def _push_state(self):
        context = self._context()
        if context is None:
            self._server.set_state({"group": "Sin grupo activo"})
            return
        store, class_id, _, lesson, stage = context
        group = next(
            (c.name for c in store.classes() if c.id == class_id), ""
        )
        objectives = self._notes.objectives(class_id, lesson)
        self._server.set_state({
            "group": group,
            "lesson": lesson,
            "stage": stage,
            "slide_message": self._slide_message,
            "students": [
                {"number": s.number, "name": s.name}
                for s in store.students(class_id)
            ],
            "objectives": [
                {"code": o.code, "label": o.label} for o in objectives
            ],
            "codes": [
                {"code": c, "label": label} for c, label in GENERAL_CODES.items()
            ],
            "modifiers": [
                {"key": k, "symbol": s, "label": MODIFIER_LABELS[k]}
                for k, s in MODIFIERS.items()
            ],
        })

    # ---------- lo que llega del celular ----------

    def _poll(self):
        try:
            for item in self._server.pending():
                self._apply(item)
            self._ticks += 1
            if self._ticks >= STATE_EVERY:
                self._ticks = 0
                self._push_state()
        except Exception:
            # Las notas nunca deben tumbar la app
            log.exception("Error al procesar las notas del celular")

    def _apply(self, item):
        if item.get("kind") == "slide":
            sent, text = press_slide_key(item.get("action"))
            self._slide_message = "" if sent else text
            self._say(text)
            self._push_state()   # el celular ve enseguida si no se pudo
            return
        context = self._context()
        if context is None:
            self._say("Notas: no hay grupo activo; la nota no se guardo.")
            return
        _, class_id, period, lesson, stage = context
        if item.get("kind") == "undo":
            undone = self._notes.undo_last(class_id)
            if undone is not None:
                self._say(f"Nota deshecha: #{undone.number} {undone.code}")
            return
        try:
            note = new_observation(
                item["number"], item["code"], item["modifier"], lesson,
                stage=stage,
                detail=item.get("detail", ""),
                objectives=self._notes.objectives(class_id, lesson),
                aspect=item.get("aspect", ""),
            )
        except ObservationError as error:
            self._say(f"Notas: {error}")
            return
        self._notes.add(class_id, period, note)
        label = MODIFIER_LABELS[note.modifier]
        aspect = f" > {note.aspect}" if note.aspect else ""
        self._say(f"Nota: #{note.number} {note.code}{aspect} ({label})")

    def _say(self, text):
        log.info(text)
        if self.on_status is not None:
            try:
                self.on_status(text)
            except Exception:
                log.exception("No se pudo mostrar el aviso de notas")