"""Reloj maestro y estado de una clase en curso.

Pieza pura: el reloj recibe una funcion `now` (por defecto
time.monotonic) para poder probarlo sin esperar. No usa ventanas ni voz.

- El reloj maestro es la fuente de verdad. Pausar lo detiene de verdad
  (la hora de fin se corre lo que dure la pausa). Nunca se reinicia.
- La clase sigue sola: cuando se acaba el tiempo de la etapa actual (el que
  da el planificador, ya ajustado a lo que queda de clase) pasa a la
  siguiente sin que el docente diga nada. Cuando se acaba la ultima, la
  clase termina. Decir en que etapa estas solo CORRIGE la posicion; desde
  ahi el reloj sigue y el tiempo restante se reparte de nuevo.
- Etapa estimada (`estimated_index`): la que tocaria segun el plan original
  y el reloj, sin tener en cuenta lo que dijo el docente.
- `move_to` es una transicion que ocurre ahora; `report_in` es un chequeo de
  "estoy en X": si X es la etapa en la que ya estaba, se confirma con su
  inicio real; si es anterior (el docente se tardo mas), la etapa cuenta
  desde ahora y el resto de la clase se reajusta a lo que queda.
- Al avanzar, las etapas que se dejan sin pasar quedan "saltadas"
  de forma explicita (nunca "completadas"). `move_to` hacia atras
  quita la marca de saltada de la etapa a la que vuelves.
"""

import time
from dataclasses import dataclass

from core.class_scheduler import allocate, estimate_stage, schedule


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
        self._reported = None   # (indice, segundos en que empezo): lo dicho por el docente
        self._pos = (0, 0)      # (etapa actual, segundos en que empezo); avanza sola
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
        if not self.started:
            return 0
        return self._sync()[0]

    @property
    def reported_index(self):
        self._sync()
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
        if not self.started or self.finished:
            return min(self._pos[1], self.elapsed_seconds)
        return min(self._sync()[1], self.elapsed_seconds)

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

    def tick(self):
        """Pone la clase al dia con el reloj: pasa sola de etapa y, cuando se
        acaba la ultima, termina la clase. Se puede llamar cuantas veces se
        quiera (la barra lo hace al repintarse)."""
        if not self.started or self.finished or self.paused:
            return
        if self._sync()[0] >= len(self.plan.stages):
            self.finish()

    @property
    def completed(self):
        """True si la clase llego al final de su ultima etapa (por tiempo o
        con Skip). Terminarla antes con "end class" no cuenta."""
        return self.finished and self._pos[0] >= len(self.plan.stages)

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
        current = self.current_index
        if index == current and self._reported is not None:
            return
        if index == current:
            started = self._pos[1]                 # confirma: empezo cuando toco
        elif index < current:
            started = self.elapsed_seconds         # corrige: cuenta desde ahora
        else:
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
            "completed": self.completed,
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

    def _log(self, kind, stage=-1, at=None):
        elapsed = self.elapsed_seconds if at is None else int(at)
        self.events.append(Event(elapsed, kind, stage))

    def _sync(self):
        """(etapa, inicio) de ahora. Si se acabo el tiempo de la etapa en la
        que estabamos, pasa a la siguiente (y asi las veces que haga falta):
        la clase avanza sola. Lo ya avanzado queda guardado y no retrocede."""
        index, started = self._pos
        count = len(self.plan.stages)
        elapsed = self.elapsed_seconds
        while index < count:
            active = [index] + [i for i in range(index + 1, count)
                                if i not in self._skipped]
            budget = sum(s.minutes for s in self.plan.stages) * 60
            allotted = allocate([self.plan.stages[i] for i in active],
                                budget - started)[0][0]
            if elapsed < started + allotted:
                break
            started += allotted
            index = active[1] if len(active) > 1 else count
            self._reported = None   # lo que dijo el docente ya quedo atras
            self._log("advance", index, at=started)
        self._pos = (index, started)
        return self._pos

    def _enter(self, index, started, kind):
        count = len(self.plan.stages)
        for i in range(self.current_index + 1, index):
            if i not in self._skipped:
                self._skipped.add(i)
                self._log("skip", i)
        self._skipped.discard(index)
        self._reported = (index, started)
        self._pos = (index, started)
        self._log(kind, index)
        if index >= count:
            self.finish()