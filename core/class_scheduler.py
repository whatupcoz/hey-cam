from dataclasses import dataclass

from core.class_plan import ClassPlan

ON_TRACK = "on_track"
ADJUSTED = "adjusted"
AHEAD = "ahead"
DEFICIT = "deficit"

DONE = "done"
CURRENT = "current"
PENDING = "pending"
SKIPPED = "skipped"

AHEAD_MARGIN = 30


@dataclass(frozen=True)
class StageInfo:
    index: int
    name: str
    status: str
    essential: bool
    original: int
    minimum: int
    allotted: int


@dataclass(frozen=True)
class Schedule:
    stages: tuple
    current_index: int
    finished: bool
    state: str
    budget: int
    remaining_total: int
    spent: int
    current_remaining: int
    overrun: int
    projected_overrun: int
    recoverable: int
    spare: int


def distribute(total, weights):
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
    """Reparte `pool` segundos entre las etapas (en orden).

    Si alcanza, cada una recibe su tiempo original y lo que sobra se devuelve
    como `spare`. Si falta tiempo, se recorta en este orden: primero las
    etapas flexibles (proporcional a lo que les sobra sobre su minimo); solo
    cuando ya estan en su minimo, las esenciales (el nucleo de la clase),
    tambien proporcional y nunca por debajo de su minimo.

    Devuelve (asignado, spare, shortfall, recoverable):
    - shortfall: segundos que faltan aun con todo en su minimo.
    - recoverable: segundos que se liberarian saltando todas las flexibles.
    """
    if not stages:
        return [], max(0, pool), max(0, -pool), 0
    original = [s.minutes * 60 for s in stages]
    floor = [s.minimum * 60 for s in stages]
    total = sum(original)
    if pool >= total:
        recoverable = sum(o for s, o in zip(stages, original) if not s.essential)
        return original, pool - total, 0, recoverable

    deficit = total - pool
    flex_slack = [0 if s.essential else o - f for s, o, f in zip(stages, original, floor)]
    core_slack = [o - f if s.essential else 0 for s, o, f in zip(stages, original, floor)]
    flex_total = sum(flex_slack)
    shortfall = 0
    if deficit <= flex_total:
        flex_cuts = distribute(deficit, flex_slack)
        core_cuts = [0] * len(stages)
    else:
        flex_cuts = flex_slack
        rest = deficit - flex_total
        core_total = sum(core_slack)
        core_cuts = distribute(min(rest, core_total), core_slack)
        shortfall = max(0, rest - core_total)
    allotted = [o - fc - cc for o, fc, cc in zip(original, flex_cuts, core_cuts)]
    recoverable = sum(a for s, a in zip(stages, allotted) if not s.essential)
    return allotted, 0, shortfall, recoverable


def estimate_stage(plan, elapsed, skipped=frozenset()):
    elapsed = max(0, elapsed)
    edge = 0
    for i, stage in enumerate(plan.stages):
        if i in skipped:
            continue
        edge += stage.minutes * 60
        if elapsed < edge:
            return i
    return len(plan.stages)


def schedule(plan, elapsed, current_index, stage_started, skipped=frozenset()):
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
            StageInfo(i, s.name, status_of(i), s.essential, s.minutes * 60, s.minimum * 60, 0)
            for i, s in enumerate(stages)
        )
        return Schedule(infos, count, True, ON_TRACK, budget, budget - elapsed, 0, 0, 0, 0, 0, 0)

    active = [current] + [i for i in range(current + 1, count) if i not in skipped]
    active_stages = [stages[i] for i in active]

    at_start, _, _, _ = allocate(active_stages, budget - stage_started)
    current_allotted = at_start[0]
    spent = elapsed - stage_started
    current_remaining = max(0, current_allotted - spent)
    overrun = max(0, spent - current_allotted)

    pool = budget - elapsed - current_remaining
    future, spare, shortfall, recoverable = allocate(active_stages[1:], pool)
    allotted = {current: current_allotted}
    allotted.update(zip(active[1:], future))

    infos = tuple(
        StageInfo(i, s.name, status_of(i), s.essential, s.minutes * 60, s.minimum * 60, allotted.get(i, 0))
        for i, s in enumerate(stages)
    )

    cut = any(info.allotted < info.original for info in infos if info.status in (CURRENT, PENDING))
    if shortfall > 0 or overrun > 0:
        state = DEFICIT if shortfall > 0 else ADJUSTED
    elif cut:
        state = ADJUSTED
    elif spare >= AHEAD_MARGIN:
        state = AHEAD
    else:
        state = ON_TRACK

    return Schedule(infos, current, False, state, budget, budget - elapsed, spent,
                    current_remaining, overrun, shortfall, recoverable, spare)