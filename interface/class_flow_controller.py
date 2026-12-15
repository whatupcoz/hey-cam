"""Controlador de Class Flow: une preparacion, sesion, barra y guardado.

Se crea una vez en el AppController. La ventana de preparacion y la barra se
crean la primera vez que se necesitan. Usa la misma base de datos del
seguimiento (`get_store`), asi que debe cerrarse ANTES que el
controlador del seguimiento.

Por voz: "start class" abre la preparacion; con la clase en marcha, "pause
class", "resume class" e "i'm in <etapa>". Las frases de la clase en marcha
solo existen mientras dura la clase.
"""

import logging

from PySide6.QtCore import QTimer

from core.class_flow_rows import build_rows, overall_fraction
from core.class_flow_view import build_bar_view, preview_view
from core.class_session import ClassSession, SessionError
from core.course import next_lesson
from core.command_processor import set_classflow_stages, spoken_stage_name
from interface.class_flow_bar import ClassFlowBar
from interface.class_setup_view import ClassSetupView

REFRESH_MS = 250        # la barra solo se repinta cuando algo cambia
FINISHED_HOLD_MS = 8000  # cuanto se ve "Class finished" antes de ocultarse

NO_STORE = "No se pudo abrir la preparación de la clase."
NO_CLASS = "No hay una clase en marcha."
ALREADY_RUNNING = "Ya hay una clase en marcha."
UNKNOWN_COMMAND = "Ese comando de Class Flow no está disponible."

log = logging.getLogger(__name__)


class ClassFlowController:
    def __init__(self, parent, get_store):
        self._get_store = get_store  # funcion() -> TrackerStore o None
        self._store = None           # la store con la que empezo la clase
        self._class_id = None
        self.lesson = None   # numero de clase del curso en que empezo esta clase
        self._voice_widget = None
        self.session = None
        self.setup = None
        self.bar = None
        self._saved = False
        self._presenting = False  # la barra no se proyecta por defecto
        self.on_view = None  # funcion(vista, filas, fraccion) para el panel
        self.on_start = None  # funcion() cada vez que empieza una clase
        self.on_completed = None  # funcion() cuando una clase termina completa
        self.host_setup = None  # funcion(vista): la pagina del panel la aloja
        self.show_setup = None  # funcion(): muestra la preparacion en el panel
        self.on_select_group = None  # funcion(id): elegir otro grupo (tarjetas)
        self.on_new_group = None     # funcion(): crear un grupo nuevo
        self.on_edit_group = None    # funcion(id): editar un grupo y sus estudiantes
        self.on_objectives = None    # funcion(id, clase) -> [(codigo, descripcion)]
        self.wire_objectives = None  # funcion(tarjeta): le conecta sus datos
        self.on_phone = None         # funcion(): abrir el QR de Phone Notes
        self.phone_status = None     # funcion() -> 'off' | 'waiting' | 'connected'

        self._timer = QTimer(parent)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._refresh)

        self._hide_timer = QTimer(parent)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(FINISHED_HOLD_MS)
        self._hide_timer.timeout.connect(self._hide_bar)

    @property
    def active(self):
        return self.session is not None and not self.session.finished

    def set_presenting(self, presenting):
        """Muestra u oculta la barra a los estudiantes. La clase, el
        cronometro y el cronograma siguen igual: solo cambia lo que se ve."""
        self._presenting = bool(presenting)
        if self.session is not None:
            self._refresh()

    # ---------- preparacion ----------

    def open_setup(self, checked=False):
        """Abre la preparacion. Devuelve False si no se pudo abrir."""
        store = self._get_store()
        if store is None:
            return False
        if self.setup is None:
            self.setup = ClassSetupView(store)
            self.setup.on_start = self.start_class
            self.setup.on_select_group = self.select_group
            self.setup.on_new_group = self.new_group
            self.setup.on_edit_group = self.edit_group
            self.setup.on_phone = self.open_phone
            self.setup.phone_status = self.phone_state
            self.setup.objectives_for = self.objectives_for
            if self.wire_objectives is not None:
                self.wire_objectives(self.setup.objectives_editor)
            if self.host_setup is not None:
                self.host_setup(self.setup)
        self.setup.load()
        if self.show_setup is not None:
            self.show_setup()
        return True

    def select_group(self, class_id):
        if self.active or self.on_select_group is None:
            return  # con una clase en marcha el grupo no se cambia
        self.on_select_group(class_id)

    def new_group(self):
        if self.active or self.on_new_group is None:
            return
        self.on_new_group()

    def open_phone(self):
        if self.on_phone is not None:
            self.on_phone()

    def phone_state(self):
        return self.phone_status() if self.phone_status is not None else "off"

    def edit_group(self, class_id):
        if self.active or self.on_edit_group is None:
            return
        self.on_edit_group(class_id)

    def refresh_setup(self):
        """Vuelve a leer la preparacion (cambio algo del grupo: nombre,
        estudiantes). Con una clase en marcha no se toca."""
        if self.setup is not None and not self.active:
            self.setup.load(keep_step=True)

    def objectives_for(self, class_id, lesson):
        if self.on_objectives is None:
            return []
        return self.on_objectives(class_id, lesson)

    def group_changed(self):
        """Pone al dia la preparacion (si ya existe) cuando el grupo activo
        cambio por fuera (Leaderboard, tarjetas de grupo): lee de nuevo los
        estudiantes y la clase del grupo nuevo. Con una clase en marcha no se
        toca (esa clase sigue siendo de su grupo) y si ya esta al dia tampoco
        (asi no se pierde lo que el docente iba cambiando)."""
        store = self._get_store()
        if self.setup is None or self.active or store is None:
            return
        if self.setup.class_id != store.active_class_id():
            self.setup.load(keep_step=True)

    # ---------- la clase ----------

    def start_class(self, plan):
        self._finish_and_save()  # si habia una clase en marcha, se cierra
        self._hide_timer.stop()
        store = self._get_store()
        self._store = store
        self._class_id = store.active_class_id() if store is not None else None
        self.lesson = self._read_lesson()
        self._note_taught()
        self.session = ClassSession(plan)
        self.session.start()
        self._saved = False
        self._notify_start()
        self._enable_voice_stages(plan)
        self._ensure_bar()
        self._timer.start()
        self._refresh()

    def _read_lesson(self):
        """El numero de clase del curso que eligio el docente (None si no hay)."""
        if self._store is None or self._class_id is None:
            return None
        try:
            return self._store.lesson(self._class_id)
        except Exception:
            log.exception("No se pudo leer el numero de clase")
            return None

    def _note_taught(self):
        """Anota la clase del curso que se esta dando hoy (para Reward time)."""
        if self.lesson is None:
            return
        try:
            self._store.set_taught(self._class_id, self.lesson)
        except Exception:
            log.exception("No se pudo anotar la clase de hoy")

    def _ensure_bar(self):
        if self.bar is None:
            self.bar = ClassFlowBar()
            self.bar.on_pause = self.toggle_pause
            self.bar.on_skip = self.skip_stage

    def pin_for_help(self):
        """La ayuda rápida de Class Flow: muestra la barra (la real si hay
        clase, si no una de muestra en Objectives) y la deja completa mientras
        dura la ayuda. Devuelve la barra."""
        self._ensure_bar()
        self.bar.pin(preview_view())
        return self.bar

    def unpin_after_help(self):
        if self.bar is not None:
            self.bar.unpin()

    def toggle_pause(self):
        if self.session is None:
            return
        try:
            if self.session.paused:
                self.session.resume()
            else:
                self.session.pause()
        except SessionError:
            pass  # por ejemplo, la clase ya termino
        self._refresh()

    def skip_stage(self):
        """Pasa a la etapa siguiente (en la ultima, termina la clase)."""
        if self.session is None:
            return
        try:
            self.session.next_stage()
        except SessionError:
            pass
        self._refresh()

    def end_class(self):
        """Termina la clase ahora y la guarda."""
        if self.session is None:
            return
        self._finish_and_save()
        self._refresh()

    def wake(self):
        """Vuelve a mostrar la barra completa (voz, F8)."""
        if self._presenting and self.bar is not None and self.session is not None:
            self.bar.wake()

    # ---------- voz ----------

    def attach_voice(self, voice_widget):
        """Se llama una vez al armar la ventana principal: permite saber cuales
        palabras conoce el modelo de voz."""
        self._voice_widget = voice_widget

    def _knows(self):
        """La funcion con la que el modelo de voz dice si conoce una palabra, o
        None si todavia no cargo."""
        recognizer = getattr(self._voice_widget, "recognizer", None)
        return recognizer.knows_word if recognizer is not None else None

    def _voice_stage_names(self, plan):
        """Los nombres de las etapas para la voz, en el mismo orden del plan.
        Una etapa que no se puede decir (o con palabras que el modelo no conoce)
        queda como '' para que no tenga frase pero conserve su posicion."""
        knows = self._knows()
        names = []
        for stage in plan.stages:
            spoken = spoken_stage_name(stage.name)
            words = ["i'm", "in"] + spoken.split()
            if spoken and (knows is None or all(knows(w) for w in words)):
                names.append(stage.name)
            else:
                names.append("")
        return names

    def _notify_start(self):
        if self.on_start is None:
            return
        try:
            self.on_start()
        except Exception:
            # Empezar la clase nunca debe fallar por algo que se prepara aparte
            log.exception("No se pudo avisar que empezó la clase")

    def _enable_voice_stages(self, plan):
        try:
            set_classflow_stages(self._voice_stage_names(plan))
        except Exception:
            # La voz de Class Flow nunca debe impedir que la clase empiece
            log.exception("No se pudieron preparar las frases de voz de la clase")

    def handle_command(self, command):
        """Ejecuta un comando de voz de Class Flow. Siempre devuelve un texto
        (si no, la ventana diria que el comando no esta disponible)."""
        action = command.action

        if action == "classflow.start":
            if self.active:
                return ALREADY_RUNNING
            return "Preparando la clase" if self.open_setup() else NO_STORE

        if not self.active:
            return NO_CLASS
        self.wake()

        if action == "classflow.pause":
            if self.session.paused:
                return "La clase ya está en pausa"
            self.toggle_pause()
            return "Clase en pausa"
        if action == "classflow.resume":
            if not self.session.paused:
                return "La clase no está en pausa"
            self.toggle_pause()
            return "Clase reanudada"
        if action == "classflow.stage":
            return self._go_to_stage(command.target)
        return UNKNOWN_COMMAND

    def _go_to_stage(self, index):
        session = self.session
        stages = session.plan.stages
        if not 0 <= index < len(stages):
            return UNKNOWN_COMMAND
        name = stages[index].name
        if session.paused:
            return "La clase está en pausa: reanúdala primero"
        try:
            result = session.announce(index)
        except SessionError:
            return "No se pudo cambiar de etapa"
        self._refresh()
        if result == "moved":
            return f"Etapa: {name}"
        if result == "corrected":
            return f"Sigues en {name}"
        if result == "confirmed":
            return f"Confirmado: {name}"
        return f"Ya estás en {name}"

    # ---------- internos ----------

    def _refresh(self):
        if self.session is None or self.bar is None:
            return
        self.session.tick()   # la clase avanza sola de etapa y termina al final
        sched = self.session.schedule()
        view = build_bar_view(sched, self.session.paused)
        self.bar.set_view(view if self._presenting else None)
        self._notify(view, build_rows(sched), overall_fraction(sched))
        if self.session.finished:
            self._finish_and_save()
            self._timer.stop()
            if not self._hide_timer.isActive():
                self._hide_timer.start()

    def _finish_and_save(self):
        """Cierra la clase en curso (si hay) y guarda su registro una vez."""
        session = self.session
        if session is None or self._saved:
            return
        if session.started and not session.finished:
            session.finish()
        self._saved = True
        set_classflow_stages(None)  # sin clase en marcha, solo "start class"
        if self._store is None or self._class_id is None:
            return
        record = session.record()
        record["lesson"] = self.lesson
        try:
            self._store.save_class_session(self._class_id, record)
        except Exception:  # guardar nunca debe tumbar la app
            log.exception("No se pudo guardar la clase")
        self._advance_lesson(session)

    def _advance_lesson(self, session):
        """Una clase completa (todo su cronometro) pasa el curso a la clase
        siguiente. Si se corto antes, el numero se queda como estaba."""
        if not session.completed:
            return
        if self.on_completed is not None:
            try:
                self.on_completed()
            except Exception:
                log.exception("No se pudo avisar que la clase termino")
        if self.lesson is None:
            return
        try:
            self._store.set_lesson(self._class_id, next_lesson(self.lesson))
        except Exception:
            log.exception("No se pudo pasar a la clase siguiente")

    def _hide_bar(self):
        self._timer.stop()
        if self.bar is not None:
            self.bar.set_view(None)
        self.session = None
        self._notify(None, (), 0.0)

    def _notify(self, view, rows, fraction):
        if self.on_view is not None:
            self.on_view(view, rows, fraction)

    def close(self):
        self._finish_and_save()
        set_classflow_stages(None)
        self._timer.stop()
        self._hide_timer.stop()
        if self.bar is not None:
            self.bar.set_view(None)
            self.bar.close()
        self.setup = None  # es hija del panel: se cierra con él
        self.session = None
        self._voice_widget = None