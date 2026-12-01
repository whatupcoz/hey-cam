"""Controlador de Class Flow: une preparacion, sesion, barra y guardado.

Se crea una vez en el Dashboard. La ventana de preparacion y la barra se
crean la primera vez que se necesitan. Usa la misma base de datos del
seguimiento (`get_store`), asi que debe cerrarse ANTES que el
controlador del seguimiento.
"""

import logging

from PySide6.QtCore import QTimer

from core.class_flow_view import build_bar_view
from core.class_session import ClassSession, SessionError
from interface.class_flow_bar import ClassFlowBar
from interface.class_setup_window import ClassSetupWindow

REFRESH_MS = 250        # la barra solo se repinta cuando algo cambia
FINISHED_HOLD_MS = 8000  # cuanto se ve "Class finished" antes de ocultarse

log = logging.getLogger(__name__)


class ClassFlowController:
    def __init__(self, parent, get_store):
        self._get_store = get_store  # funcion() -> TrackerStore o None
        self._store = None           # la store con la que empezo la clase
        self._class_id = None
        self.session = None
        self.setup = None
        self.bar = None
        self._saved = False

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

    # ---------- preparacion ----------

    def open_setup(self, checked=False):
        store = self._get_store()
        if store is None:
            return
        if self.setup is None:
            self.setup = ClassSetupWindow(store)
            self.setup.on_start = self.start_class
        self.setup.show_window()

    # ---------- la clase ----------

    def start_class(self, plan):
        self._finish_and_save()  # si habia una clase en marcha, se cierra
        self._hide_timer.stop()
        store = self._get_store()
        self._store = store
        self._class_id = store.active_class_id() if store is not None else None
        self.session = ClassSession(plan)
        self.session.start()
        self._saved = False
        self._ensure_bar()
        self._timer.start()
        self._refresh()

    def _ensure_bar(self):
        if self.bar is None:
            self.bar = ClassFlowBar()
            self.bar.on_pause = self.toggle_pause
            self.bar.on_skip = self.skip_stage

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
        if self.bar is not None and self.session is not None:
            self.bar.wake()

    # ---------- internos ----------

    def _refresh(self):
        if self.session is None or self.bar is None:
            return
        view = build_bar_view(self.session.schedule(), self.session.paused)
        self.bar.set_view(view)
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
        if self._store is None or self._class_id is None:
            return
        try:
            self._store.save_class_session(self._class_id, session.record())
        except Exception:  # guardar nunca debe tumbar la app
            log.exception("No se pudo guardar la clase")

    def _hide_bar(self):
        self._timer.stop()
        if self.bar is not None:
            self.bar.set_view(None)
        self.session = None

    def close(self):
        self._finish_and_save()
        self._timer.stop()
        self._hide_timer.stop()
        if self.bar is not None:
            self.bar.set_view(None)
            self.bar.close()
        if self.setup is not None:
            self.setup.close()
        self.session = None