import itertools
import random
from dataclasses import dataclass

HIGH = "high"
MEDIUM = "medium"
LOW = "low"
NONE = "none"  # sin clasificar
LEVELS = (HIGH, MEDIUM, LOW, NONE)

EXACT_REPEAT_PENALTY = 1000.0


@dataclass(frozen=True)
class Problem:
    """Por qué no se pudieron armar los grupos.

    El mensaje solo lleva cantidades, nunca nombres. Aun así dice que hay
    estudiantes de nivel bajo: debe mostrarse solo en pantallas del profesor.
    """

    code: str
    message: str
    suggested_groups: int = 0  # cuántos grupos lo resolverían; 0 = sin sugerencia


@dataclass(frozen=True)
class GroupingResult:
    groups: list    # lista de grupos; cada grupo es una lista de números
    problems: list  # vacía si salió bien
    penalty: float = 0.0

    @property
    def ok(self):
        return not self.problems and bool(self.groups)


def group_count(students, size):
    """Cuántos grupos armar: el entero más cercano a estudiantes / tamaño.

    Si queda justo en medio, se prefieren menos grupos (más grandes).
    Ejemplos: 17 en grupos de 3 -> 6; 17 en parejas -> 8.
    """
    if students < 1 or size < 1:
        raise ValueError("Hacen falta estudiantes y un tamaño de grupo positivo.")
    return max(1, (2 * students + size - 1) // (2 * size))


def group_sizes(students, groups):
    """Tamaños que difieren como máximo en uno."""
    base, extra = divmod(students, groups)
    return [base + 1] * extra + [base] * (groups - extra)


def check_feasibility(levels, sizes):
    """Revisa si las reglas se pueden cumplir con estos grupos."""
    lows = sum(1 for level in levels.values() if level == LOW)
    highs = sum(1 for level in levels.values() if level == HIGH)
    if lows == 0:
        return []

    groups = len(sizes)
    students = len(levels)
    pairable = sum(1 for size in sizes if size >= 2)
    problems = []

    if lows > groups:
        fix = lows if lows <= students - lows and highs >= lows else 0
        problems.append(
            Problem(
                "too_many_low",
                f"Hay {lows} estudiantes de nivel bajo y solo {groups} grupos: "
                "no se pueden separar (máximo uno por grupo).",
                fix,
            )
        )
    elif pairable < lows:
        fix = students - lows if students - lows >= lows and highs >= lows else 0
        problems.append(
            Problem(
                "groups_too_small",
                f"Hay {lows} estudiantes de nivel bajo, pero con estos grupos solo "
                f"{pairable} tienen 2 o más personas para juntarlos con uno de nivel alto.",
                fix,
            )
        )

    if highs < lows:
        problems.append(
            Problem(
                "not_enough_high",
                f"Hay {lows} estudiantes de nivel bajo y solo {highs} de nivel alto: "
                "cada grupo con uno de nivel bajo necesita uno de nivel alto.",
            )
        )
    return problems


def violations(groups, levels):
    """Reglas que incumple un reparto: [(índice del grupo, código)]."""
    found = []
    for index, group in enumerate(groups):
        lows = [m for m in group if levels.get(m, NONE) == LOW]
        highs = [m for m in group if levels.get(m, NONE) == HIGH]
        if len(lows) > 1:
            found.append((index, "two_low"))
        if lows and not highs:
            found.append((index, "low_without_high"))
    return found


def pair_penalties(history, decay=0.8):
    """Qué tanto conviene no juntar a cada pareja, según grupos anteriores.

    history: repartos confirmados, del más antiguo al más reciente. Cada uno
    es una lista de grupos. El más reciente pesa 1; cada uno anterior pesa
    'decay' veces el siguiente.
    """
    penalties = {}
    total = len(history)
    for index, arrangement in enumerate(history):
        weight = decay ** (total - 1 - index)
        for group in arrangement:
            for a, b in itertools.combinations(sorted(group), 2):
                key = frozenset((a, b))
                penalties[key] = penalties.get(key, 0.0) + weight
    return penalties


def _sample(numbers, levels, sizes, rng, enforce_rules):
    """Un reparto al azar. Con reglas, se arma de modo que ya las cumpla."""
    if not enforce_rules:
        shuffled = list(numbers)
        rng.shuffle(shuffled)
        groups, start = [], 0
        for size in sizes:
            groups.append(shuffled[start:start + size])
            start += size
        rng.shuffle(groups)
        return groups

    lows = [n for n in numbers if levels[n] == LOW]
    highs = [n for n in numbers if levels[n] == HIGH]
    others = [n for n in numbers if levels[n] not in (LOW, HIGH)]
    rng.shuffle(lows)
    rng.shuffle(highs)
    rng.shuffle(others)

    groups = [[] for _ in sizes]
    hosts = [i for i, size in enumerate(sizes) if size >= 2]
    rng.shuffle(hosts)
    for low, index in zip(lows, hosts):
        groups[index].append(low)
        groups[index].append(highs.pop())  # cada grupo con un bajo lleva un alto

    remaining = highs + others
    rng.shuffle(remaining)
    for index, size in enumerate(sizes):
        while len(groups[index]) < size:
            groups[index].append(remaining.pop())

    rng.shuffle(groups)  # para que el color de cada grupo no dependa de su tamaño
    return groups


def _penalty(groups, penalties):
    total = 0.0
    for group in groups:
        for a, b in itertools.combinations(group, 2):
            total += penalties.get(frozenset((a, b)), 0.0)
    return total


def _key(groups):
    return frozenset(frozenset(group) for group in groups)


def generate_groups(
    levels,
    size,
    history=(),
    avoid=(),
    rng=None,
    tries=400,
    enforce_rules=True,
    decay=0.8,
    tolerance=0.5,
    group_total=None,
):
    """Arma los grupos.

    levels: {número: nivel}, solo de los estudiantes presentes.
    size: tamaño de grupo pedido ("grupos de tres" -> 3).
    history: repartos confirmados antes (del más antiguo al más reciente).
    avoid: repartos que no deben repetirse exactos (por ejemplo, el actual al
        volver a mezclar).
    enforce_rules: si es False, ignora los niveles (decisión del profesor).
    """
    for number, level in levels.items():
        if level not in LEVELS:
            raise ValueError(f"Nivel desconocido para el estudiante {number}: {level!r}")
    if size < 1:
        raise ValueError("El tamaño del grupo debe ser al menos 1.")
    if not levels:
        return GroupingResult(
            [], [Problem("no_students", "No hay estudiantes presentes.")]
        )

    rng = rng if rng is not None else random.Random()
    numbers = sorted(levels)
    count = group_total if group_total else group_count(len(numbers), size)
    if count < 1 or count > len(numbers):
        raise ValueError("El número de grupos debe estar entre 1 y la cantidad de estudiantes.")
    sizes = group_sizes(len(numbers), count)

    problems = check_feasibility(levels, sizes) if enforce_rules else []
    if problems:
        return GroupingResult([], problems)

    penalties = pair_penalties(history, decay)
    repeated = {_key(arrangement) for arrangement in avoid}

    candidates = []
    for _ in range(tries):
        groups = _sample(numbers, levels, sizes, rng, enforce_rules)
        score = _penalty(groups, penalties)
        if _key(groups) in repeated:
            score += EXACT_REPEAT_PENALTY
        candidates.append((score, groups))

    candidates.sort(key=lambda item: item[0])
    best = candidates[0][0]
    pool = [item for item in candidates if item[0] <= best + tolerance]
    score, groups = rng.choice(pool)  # al azar entre los casi mejores
    return GroupingResult([sorted(group) for group in groups], [], score)

def move_student(groups, number, target_index):
    """Pasa a un estudiante a otro equipo. Devuelve un reparto nuevo; el
    original no se modifica. Un equipo no puede quedarse vacío."""
    if not 0 <= target_index < len(groups):
        raise ValueError("Ese equipo no existe.")
    source = next((i for i, group in enumerate(groups) if number in group), None)
    if source is None:
        raise ValueError("Ese estudiante no está en el reparto.")
    result = [list(group) for group in groups]
    if source == target_index:
        return result
    if len(groups[source]) == 1:
        raise ValueError("Ese equipo se quedaría vacío.")
    result[source].remove(number)
    result[target_index].append(number)
    result[target_index].sort()
    return result


def swap_students(groups, first, second):
    """Intercambia de equipo a dos estudiantes. Devuelve un reparto nuevo."""
    if first == second:
        raise ValueError("Elige a dos estudiantes distintos.")
    a = next((i for i, group in enumerate(groups) if first in group), None)
    b = next((i for i, group in enumerate(groups) if second in group), None)
    if a is None or b is None:
        raise ValueError("Ese estudiante no está en el reparto.")
    result = [list(group) for group in groups]
    if a == b:
        return result
    result[a].remove(first)
    result[b].remove(second)
    result[a].append(second)
    result[b].append(first)
    result[a].sort()
    result[b].sort()
    return result