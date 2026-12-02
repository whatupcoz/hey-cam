"""Reloj maestro y estado de una clase en curso.

Pieza pura: el reloj recibe una funcion `now` (por defecto
time.monotonic) para poder probarlo sin esperar. No usa ventanas ni voz.

- El reloj maestro es la fuente de verdad. Pausar lo detiene de verdad
  (la hora de fin se corre lo que dure la pausa). Nunca se reinicia.
- Etapa estimada: la que toca segun el plan original y el reloj.
- Etapa reportada: la que dice el docente. Nunca reinicia el reloj.
  `move_to` es una transicion que ocurre ahora; `report_in` es un
  chequeo de "estoy en X" cuyo inicio real se desconoce (se supone el
  inicio previsto en el plan, sin pasar de ahora).
- Al avanzar, las etapas que se dejan sin pasar quedan "saltadas"
  de forma explicita (nunca "completadas"). `move_to` hacia atras
  quita la marca de saltada de la etapa a la que vuelves.
"""

import time
from dataclasses import dataclass

from core.class_scheduler import estimate_stage, schedule


class MasterClock:
    def __init__(self, now=time.monotonic):
        self._now = now
        self._started_at = None
        self._paused_total = 0.0
        self._paused_at = None
        self._stopped = False

    @property
    def started(self):
        return self._started_at is not None

    @property
    def paused(self):
        return self._paused_at is not None and not self._stopped

    @property
    def stopped(self):
        return self._stopped

    @property
    def running(self):
        return self.started and self._paused_at is None

    def start(self):
        if self.started:
            return False
        self._started_at = self._now()
        return True

    def pause(self):
        if not self.running:
            return False
        self._paused_at = self._now()
        return True

    def resume(self):
        if not self.paused:
            return False
        self._paused_total += self._now() - self._paused_at
        self._paused_at = None
        return True

    def stop(self):
        """Congela el reloj para siempre (fin de la clase)."""
        if not self.started or self._stopped:
            return False
        if self._paused_at is None:
            self._paused_at = self._now()
        self._stopped = True
        return True

    def elapsed(self):
        """Segundos de clase transcurridos, sin contar pausas."""
        if not self.started:
            return 0.0
        ref = self._paused_at if self._paused_at is not None else self._now()
        return max(0.0, ref - self._started_at - self._paused_total)


@dataclass(frozen=True)
class Event:
    elapsed: int   # segundos del reloj maestro
    kind: str      # start, pause, resume, move, report, skip, unskip, finish
    stage: int     # indice de etapa, o -1


class SessionError(RuntimeError):
    """Operacion no valida en el estado actual de la clase."""


class ClassSession:
    def __init__(self, plan, clock=None):
        self.plan = plan
        self.clock = clock or MasterClock()
        self._reported = None   # (indice, segundos en que empezo)
        self._skipped = set()
        self.events = []

    # --- estado ---
    @property
    def started(self):
        return self.clock.started

    @property
    def finished(self):
        return self.clock.stopped

    @property
    def paused(self):
        return self.clock.paused

    @property
    def skipped(self):
        return frozenset(self._skipped)

    @property
    def elapsed_seconds(self):
        return int(self.clock.elapsed())

    @property
    def estimated_index(self):
        return estimate_stage(self.plan, self.elapsed_seconds, self._skipped)

    @property
    def current_index(self):
        if self.finished:
            return len(self.plan.stages)
        if self._reported is not None:
            return self._reported[0]
        return self.estimated_index

    @property
    def reported_index(self):
        return None if self._reported is None else self._reported[0]

    def planned_start(self, index):
        """Segundo del plan original en que empieza la etapa `index`."""
        return sum(
            s.minutes * 60
            for i, s in enumerate(self.plan.stages)
            if i < index and i not in self._skipped
        )

    @property
    def stage_started(self):
        if self._reported is not None:
            return self._reported[1]
        return min(self.planned_start(self.estimated_index),
                   self.elapsed_seconds)

    # --- control del reloj ---
    def start(self):
        if self.started:
            raise SessionError("La clase ya empezó.")
        self.clock.start()
        self._log("start")

    def pause(self):
        self._need_running()
        if self.clock.pause():
            self._log("pause")

    def resume(self):
        if not self.started or self.finished:
            raise SessionError("No hay una clase en pausa.")
        if self.clock.resume():
            self._log("resume")

    def finish(self):
        self._need_started()
        if self.finished:
            return
        self._log("finish")
        self.clock.stop()

    # --- etapas ---
    def move_to(self, index):
        """Transicion que ocurre ahora: "I'm moving to X", boton Skip."""
        self._need_running()
        index = self._clamp(index)
        if index == self.current_index:
            return
        self._enter(index, self.elapsed_seconds, "move")

    def next_stage(self):
        self.move_to(self.current_index + 1)

    def report_in(self, index):
        """Chequeo: "I'm in X". No reinicia el reloj."""
        self._need_running()
        index = self._clamp(index)
        if index == self.current_index and self._reported is not None:
            return
        started = min(self.planned_start(index), self.elapsed_seconds)
        self._enter(index, started, "report")

    def announce(self, index):
        """"I'm in X", dicho por el docente. Devuelve que paso:
        "moved": X es posterior, el cambio ocurre ahora.
        "corrected": X es anterior, sigues en ella (el tiempo no se reinicia).
        "confirmed": X era la etapa que estimaba el reloj; ahora queda fija.
        "same": X ya estaba confirmada, no cambia nada."""
        self._need_running()
        index = self._clamp(index)
        current = self.current_index
        if index > current:
            self.move_to(index)
            return "moved"
        if index < current:
            self.report_in(index)
            return "corrected"
        if self._reported is None:
            self.report_in(index)
            return "confirmed"
        return "same"

    def skip(self, index):
        """Marca una etapa como saltada. La actual no se puede saltar."""
        self._need_started()
        if not 0 <= index < len(self.plan.stages):
            return False
        if index == self.current_index or index in self._skipped:
            return False
        self._skipped.add(index)
        self._log("skip", index)
        return True

    def unskip(self, index):
        self._need_started()
        if index not in self._skipped:
            return False
        self._skipped.discard(index)
        self._log("unskip", index)
        return True

    # --- horario y registro ---
    def schedule(self):
        if not self.started:
            return schedule(self.plan, 0, 0, 0, self._skipped)
        return schedule(self.plan, self.elapsed_seconds,
                        self.current_index, self.stage_started,
                        self._skipped)

    def record(self):
        """Datos de la sesion para guardarla despues."""
        return {
            "plan": self.plan.to_dict(),
            "elapsed_seconds": self.elapsed_seconds,
            "finished": self.finished,
            "skipped": sorted(self._skipped),
            "events": [
                {"elapsed": e.elapsed, "kind": e.kind, "stage": e.stage}
                for e in self.events
            ],
        }

    # --- internos ---
    def _clamp(self, index):
        return min(max(0, int(index)), len(self.plan.stages))

    def _need_started(self):
        if not self.started:
            raise SessionError("La clase no ha empezado.")

    def _need_running(self):
        self._need_started()
        if self.finished:
            raise SessionError("La clase ya terminó.")
        if self.paused:
            raise SessionError("La clase está en pausa.")

    def _log(self, kind, stage=-1):
        self.events.append(Event(self.elapsed_seconds, kind, stage))

    def _enter(self, index, started, kind):
        count = len(self.plan.stages)
        for i in range(self.current_index + 1, index):
            if i not in self._skipped:
                self._skipped.add(i)
                self._log("skip", i)
        self._skipped.discard(index)
        self._reported = (index, started)
        self._log(kind, index)
        if index >= count:
            self.finish()