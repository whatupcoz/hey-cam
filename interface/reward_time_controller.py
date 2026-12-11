"""Controlador del Reward time: une la logica del sorteo, la pantalla de los
estudiantes, los comandos de voz y el cobro de los tickets.

Empieza solo al terminar una clase completa (si hoy toca y ya elegiste el premio
en Rewards), o por voz con "reward time"; luego "remove student N", "reveal the winner", "pass prize",
"confirm prize" y "close reward time". Todos devuelven un texto para el panel
de voz del docente.
"""

import logging
import random

from PySide6.QtCore import QTimer

from core import reward_time as rt
from core.command_processor import set_reward_students
from core.course import is_reward_lesson
from core.rewards import default_images_folder, price_text
from core.tracker_store import TrackerError
from interface.reward_time_window import RewardTimeWindow

CLOSE_AFTER_MS = 7000   # cuanto se ve "Enjoy your prize" o "no one" antes de cerrar

NOT_TODAY = "Hoy no toca Reward time (clase {lesson}; toca cada {every} clases)."
NO_PRIZE = "Primero elige el premio en Rewards («Usar como próximo premio»)."
AUTO_NO_PRIZE = (
    "Hoy toca Reward time, pero no hay premio elegido. Elígelo en Rewards "
    "(«Usar como próximo premio») y di «reward time»."
)
AUTO_NOBODY = (
    "Hoy toca Reward time, pero nadie tiene {price} todavía: el premio queda "
    "para la próxima vez."
)
NO_STORE = "No se pudo abrir el seguimiento."
NOT_RUNNING = "El Reward time no está en marcha: di «reward time»."
OUT_OF_STOCK = "«{name}» está agotado: sube la cantidad en Rewards o elige otro premio."
UNKNOWN = "Ese comando de Reward time no está disponible."

log = logging.getLogger(__name__)


class RewardTimeController:
    def __init__(self, parent, get_store, images_folder=None):
        self._get_store = get_store          # funcion() -> TrackerStore o None
        self.images_folder = images_folder or default_images_folder()
        self.on_tickets_changed = None       # funcion(): el marcador se repinta
        self.state = None
        self._class_id = None
        self._store = None
        self.window = RewardTimeWindow()
        self.window.on_reveal_done = self._on_reveal_done
        self.window.on_close_requested = self.close   # un clic en el fondo lo cierra
        self._close_timer = QTimer(parent)
        self._close_timer.setSingleShot(True)
        self._close_timer.setInterval(CLOSE_AFTER_MS)
        self._close_timer.timeout.connect(self.close)

    @property
    def active(self):
        return self.state is not None

    # ---------- empezar ----------

    def start(self, auto=False):
        """Empieza el Reward time. Devuelve el texto para el docente.

        auto=True: lo llama la app al terminar una clase completa. Entonces solo
        empieza si hoy toca y hay un sorteo que hacer; si hoy no toca, no dice
        nada (devuelve ''), y si falta el premio o nadie tiene tickets, avisa al
        docente sin poner nada en la pantalla de los estudiantes."""
        if self.active:
            return "" if auto else "El Reward time ya está en marcha."
        store = self._get_store()
        if store is None:
            return "" if auto else NO_STORE
        try:
            class_id = store.active_class_id()
            if class_id is None:
                return "" if auto else NO_STORE
            lesson = store.reward_lesson(class_id)
            every = store.reward_every()
            is_today = is_reward_lesson(lesson, every)
            if not is_today and not auto:
                return NOT_TODAY.format(lesson=lesson, every=every)
            prize_id = store.next_reward_id() if is_today else None
            reward = store.reward(prize_id) if prize_id is not None else None
            if reward is None and not auto and is_today:
                return NO_PRIZE
            students = store.students(class_id) if reward is not None else []
            absent = store.absent_numbers(class_id) if reward is not None else []
        except TrackerError as error:
            return "" if auto else f"⚠ {error}"
        if reward is not None and reward.quantity == 0:
            return OUT_OF_STOCK.format(name=reward.name)
        state = None
        if reward is not None:
            state = rt.RewardTime(reward, students, absent, random.Random())
        if auto:
            plan = rt.auto_start_plan(
                is_today, reward is not None, len(state.eligible) if state else 0
            )
            if plan == rt.AUTO_SKIP:
                return ""
            if plan == rt.AUTO_NO_PRIZE:
                return AUTO_NO_PRIZE
            if plan == rt.AUTO_NOBODY:
                return AUTO_NOBODY.format(price=price_text(reward.price))
        self._store, self._class_id = store, class_id
        self._close_timer.stop()
        self.state = state
        set_reward_students([c.number for c in self.state.eligible])
        self.window.open_for(self.state, self.images_folder)
        if self.state.phase == rt.EMPTY:
            self._close_timer.start()
            return (f"Nadie tiene {price_text(reward.price)} todavía: "
                    "el premio queda para la próxima vez.")
        count = len(self.state.eligible)
        return f"Reward time: {reward.name} ({price_text(reward.price)}), {count} pueden ganarlo"

    # ---------- comandos ----------

    def handle_command(self, command):
        action = command.action
        if action == "reward.start":
            return self.start()
        if not self.active:
            return NOT_RUNNING
        try:
            if action == "reward.remove":
                return self._remove(command.target)
            if action == "reward.draw":
                return self._draw()
            if action == "reward.pass":
                return self._pass()
            if action == "reward.confirm":
                return self._confirm()
            if action == "reward.close":
                self.close()
                return "Reward time cerrado: el premio queda para otra vez"
        except rt.RewardTimeError as error:
            return str(error)
        return UNKNOWN

    def _remove(self, number):
        if self.window.spinning:
            return "Espera a que termine el sorteo."
        person = self.state.remove(number)
        self.window.refresh()
        if self.state.phase == rt.EMPTY:
            self._close_timer.start()
            return f"{person.name} sale del sorteo. No queda nadie: el premio se guarda"
        return f"{person.name} sale del sorteo ({len(self.state.candidates)} quedan)"

    def _draw(self):
        if self.window.spinning:
            return "El sorteo ya está en marcha."
        winner = self.state.draw()
        return self._reveal(winner)

    def _pass(self):
        if self.window.spinning:
            return "Espera a que termine el sorteo."
        winner = self.state.pass_prize()
        return self._reveal(winner)

    def _reveal(self, winner):
        """Arranca la animacion hacia el ganador (o cierra si ya no queda nadie)."""
        if winner is None:
            self.window.refresh()
            self._close_timer.start()
            return "No queda nadie para el sorteo: el premio se guarda"
        numbers = [c.number for c in self.state.candidates]
        self.window.spin(rt.spin_steps(numbers, winner.number))
        return f"Sorteando entre {len(numbers)}…"

    def _on_reveal_done(self):
        winner = self.state.winner if self.state is not None else None
        if winner is not None:
            log.info("Reward time: ganador %s", winner.number)

    def _confirm(self):
        if self.window.spinning:
            return "Espera a que termine el sorteo."
        state = self.state
        if state.phase != rt.DRAWN:
            raise rt.RewardTimeError("Todavía no hay un ganador que confirmar.")
        winner = state.winner
        price = state.reward.price
        try:
            if self._store.reward(state.reward.id).quantity == 0:
                return "⚠ " + OUT_OF_STOCK.format(name=state.reward.name)
            # primero se cobra: si no alcanza, no se marca como entregado
            self._store.spend_tickets(self._class_id, winner.number, price)
        except TrackerError as error:
            return f"⚠ {error}"
        state.confirm()
        try:
            self._store.take_stock(state.reward.id)   # una unidad menos
        except TrackerError:
            log.exception("No se pudo bajar la cantidad del premio")
        try:
            self._store.set_next_reward(None)   # el docente elige otro para la proxima
        except TrackerError:
            log.exception("No se pudo limpiar el premio elegido")
        if self.on_tickets_changed is not None:
            try:
                self.on_tickets_changed()
            except Exception:
                log.exception("No se pudo actualizar el marcador")
        self.window.refresh()
        self._close_timer.start()
        return f"Entregado a {winner.name}: se descontaron {price_text(price)}"

    # ---------- cerrar ----------

    def close(self):
        """Cierra el Reward time. Si no se entrego, el premio queda elegido."""
        self._close_timer.stop()
        if self.state is not None:
            self.state.close()
        self.state = None
        set_reward_students(None)
        self.window.close_window()
