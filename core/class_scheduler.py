"""Planificador dinamico de Class Flow.

Pieza pura y determinista: sin ventanas, sin voz, sin IA. Todo en
segundos enteros. Nunca modifica el plan original: devuelve un
`Schedule` nuevo cada vez.

Reglas acordadas:
- Solo se ajustan las etapas que faltan; la etapa actual no se acorta
  por sorpresa (su tiempo se fijo al empezar).
- Solo se recortan las flexibles, en proporcion a lo que les sobra
  sobre su minimo, y nunca por debajo de el. Las esenciales no se tocan.
- Si no alcanza, se informa `projected_overrun` (y cuanto se podria
  recuperar acortando esenciales, `recoverable`); la decision es tuya.
- Si se va adelantado, las flexibles vuelven hacia su duracion
  original (nunca por encima) y lo que sobre se informa como `spare`.
- El reloj maestro (sin pausas) manda: una pausa corre la hora de fin.
- Una etapa saltada nunca cuenta como completada; su tiempo vuelve al
  pool porque deja de pedirse.
"""

from dataclasses import dataclass

from core.class_plan import ClassPlan

# Estados de la clase.
ON_TRACK = "on_track"
ADJUSTED = "adjusted"
AHEAD = "ahead"
DEFICIT = "deficit"

# Estados de cada etapa.
DONE = "done"
CURRENT = "current"
PENDING = "pending"
SKIPPED = "skipped"

# Menos de esto de tiempo libre no se considera "adelantado".
AHEAD_MARGIN = 30


@dataclass(frozen=True)
class StageInfo:
    index: int
    name: str
    status: str
    essential: bool
    original: int    # segundos del plan original
    minimum: int     # segundos minimos
    allotted: int    # segundos asignados (0 si ya paso o fue saltada)


@dataclass(frozen=True)
class Schedule:
    stages: tuple
    current_index: int
    finished: bool
    state: str
    budget: int              # duracion total del plan original
    remaining_total: int     # budget - elapsed (negativo si te pasaste)
    spent: int               # segundos en la etapa actual
    current_remaining: int   # segundos que le quedan a la etapa actual
    overrun: int             # segundos que la etapa actual se paso
    projected_overrun: int   # cuanto pasaria del fin aun recortando todo
    recoverable: int         # lo que se ganaria acortando esenciales
    spare: int               # tiempo libre si todo esta en su original


def distribute(total, weights):
    """Reparte `total` en enteros proporcionales a `weights`.

    La suma es exacta (resto mayor; empates al indice menor).
    """
    n = len(weights)
    weight_sum = sum(weights)
    if total <= 0 or n == 0 or weight_sum <= 0:
        return [0] * n
    base = [total * w // weight_sum for w in weights]
    rest = [total * w % weight_sum for w in weights]
    leftover = total - sum(base)
    order = sorted(range(n), key=lambda i: (-rest[i], i))
    for i in order[:leftover]:
        base[i] += 1
    return base


def allocate(stages, pool):
    """Reparte `pool` segundos entre `stages`.

    Devuelve (asignados, spare, shortfall, recoverable).
    """
    if not stages:
        return [], max(0, pool), max(0, -pool), 0
    original = [s.minutes * 60 for s in stages]
    floor = [s.minimum * 60 for s in stages]
    recoverable = sum(
        o - f for s, o, f in zip(stages, original, floor) if s.essential
    )
    total = sum(original)
    if pool >= total:
        return original, pool - total, 0, recoverable
    deficit = total - pool
    slack = [0 if s.essential else o - f
             for s, o, f in zip(stages, original, floor)]
    total_slack = sum(slack)
    if deficit <= total_slack:
        cuts = distribute(deficit, slack)
        return [o - c for o, c in zip(original, cuts)], 0, 0, recoverable
    allotted = [o if s.essential else f
                for s, o, f in zip(stages, original, floor)]
    return allotted, 0, deficit - total_slack, recoverable


def estimate_stage(plan, elapsed, skipped=frozenset()):
    """Etapa en la que deberias ir segun el plan original.

    Las saltadas no cuentan. Devuelve len(stages) si ya pasaste el fin.
    """
    elapsed = max(0, elapsed)
    edge = 0
    for i, stage in enumerate(plan.stages):
        if i in skipped:
            continue
        edge += stage.minutes * 60
        if elapsed < edge:
            return i
    return len(plan.stages)


def schedule(plan, elapsed, current_index, stage_started,
             skipped=frozenset()):
    """Calcula el horario vivo.

    elapsed: segundos del reloj maestro (sin pausas).
    current_index: etapa actual (estimada o reportada); len(stages)
        significa que la clase termino.
    stage_started: segundos del reloj maestro cuando empezo esa etapa.
    skipped: indices de etapas saltadas.
    """
    if not isinstance(plan, ClassPlan):
        raise TypeError("plan debe ser un ClassPlan")
    found = plan.problems()
    if found:
        raise ValueError(found[0])

    stages = plan.stages
    count = len(stages)
    elapsed = max(0, int(elapsed))
    current = min(max(0, int(current_index)), count)
    stage_started = min(max(0, int(stage_started)), elapsed)
    skipped = frozenset(i for i in skipped if 0 <= i < count and i != current)
    budget = sum(s.minutes for s in stages) * 60

    def status_of(i):
        if i == current:
            return CURRENT
        if i in skipped:
            return SKIPPED
        return DONE if i < current else PENDING

    if current >= count:
        infos = tuple(
            StageInfo(i, s.name, status_of(i), s.essential,
                      s.minutes * 60, s.minimum * 60, 0)
            for i, s in enumerate(stages)
        )
        return Schedule(infos, count, True, ON_TRACK, budget,
                        budget - elapsed, 0, 0, 0, 0, 0, 0)

    active = [current] + [i for i in range(current + 1, count)
                          if i not in skipped]
    active_stages = [stages[i] for i in active]

    # Tiempo de la etapa actual: se fija con el pool del momento en que empezo.
    at_start, _, _, _ = allocate(active_stages, budget - stage_started)
    current_allotted = at_start[0]
    spent = elapsed - stage_started
    current_remaining = max(0, current_allotted - spent)
    overrun = max(0, spent - current_allotted)

    # Las etapas que faltan se reparten lo que queda despues de la actual.
    pool = budget - elapsed - current_remaining
    future, spare, shortfall, recoverable = allocate(active_stages[1:], pool)
    allotted = {current: current_allotted}
    allotted.update(zip(active[1:], future))

    infos = tuple(
        StageInfo(i, s.name, status_of(i), s.essential, s.minutes * 60,
                  s.minimum * 60, allotted.get(i, 0))
        for i, s in enumerate(stages)
    )

    cut = any(
        info.allotted < info.original
        for info in infos if info.status in (CURRENT, PENDING)
    )
    if shortfall > 0 or overrun > 0:
        state = DEFICIT if shortfall > 0 else ADJUSTED
    elif cut:
        state = ADJUSTED
    elif spare >= AHEAD_MARGIN:
        state = AHEAD
    else:
        state = ON_TRACK

    return Schedule(infos, current, False, state, budget,
                    budget - elapsed, spent, current_remaining, overrun,
                    shortfall, recoverable, spare)