"""Plan de clase: etapas, minutos, esenciales y flexibles.

Pieza pura (sin ventanas ni voz). El plan original nunca se modifica
durante la clase: el planificador calcula los ajustes aparte.

Un plan puede estar en edicion con errores; `problems()` los lista
para que la ventana de preparacion los muestre. Que el total no sea
100 minutos NO es un error: se informa con `difference()`.
"""

from dataclasses import dataclass

TARGET_MINUTES = 100
MAX_STAGES = 12
MAX_NAME_LENGTH = 30
MAX_STAGE_MINUTES = 240
CORE_FLOOR_PERCENT = 70  # las etapas esenciales se pueden apretar hasta este % si hace falta


class PlanError(ValueError):
    """El plan guardado no es valido."""


def clean_name(text):
    """Nombre de etapa sin espacios sobrantes."""
    return " ".join(str(text).split())


def name_key(text):
    """Clave para comparar nombres sin importar mayusculas."""
    return clean_name(text).casefold()


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


@dataclass(frozen=True)
class Stage:
    name: str
    minutes: int
    essential: bool = False
    minimum: int = 1

    def problems(self):
        found = []
        name = clean_name(self.name)
        label = name or "(sin nombre)"
        if not name:
            found.append("El nombre de una etapa está vacío.")
        elif len(name) > MAX_NAME_LENGTH:
            found.append(
                f"«{name}» es demasiado largo "
                f"(máximo {MAX_NAME_LENGTH} letras)."
            )
        if not _is_int(self.minutes) or not (
            1 <= self.minutes <= MAX_STAGE_MINUTES
        ):
            found.append(
                f"«{label}»: los minutos deben estar entre 1 y "
                f"{MAX_STAGE_MINUTES}."
            )
        elif not _is_int(self.minimum) or not (
            1 <= self.minimum <= self.minutes
        ):
            found.append(
                f"«{label}»: el mínimo debe estar entre 1 y "
                f"{self.minutes}."
            )
        return found


@dataclass(frozen=True)
class ClassPlan:
    stages: tuple

    @property
    def total_minutes(self):
        return sum(s.minutes for s in self.stages if _is_int(s.minutes))

    @property
    def minimum_total(self):
        return sum(s.minimum for s in self.stages if _is_int(s.minimum))

    def difference(self, target=TARGET_MINUTES):
        """Minutos de mas (+) o de menos (-) respecto al objetivo."""
        return self.total_minutes - target

    def problems(self):
        if not self.stages:
            return ["El plan no tiene etapas."]
        found = []
        if len(self.stages) > MAX_STAGES:
            found.append(f"El plan tiene más de {MAX_STAGES} etapas.")
        seen = set()
        reported = set()
        for stage in self.stages:
            found.extend(stage.problems())
            key = name_key(stage.name)
            if key and key in seen and key not in reported:
                found.append(
                    f"Hay dos etapas con el nombre «{clean_name(stage.name)}»."
                )
                reported.add(key)
            seen.add(key)
        return found

    def is_valid(self):
        return not self.problems()

    def index_of(self, name):
        """Posicion de la etapa con ese nombre, o -1."""
        key = name_key(name)
        for i, stage in enumerate(self.stages):
            if name_key(stage.name) == key:
                return i
        return -1

    def to_dict(self):
        return {
            "stages": [
                {
                    "name": clean_name(s.name),
                    "minutes": s.minutes,
                    "essential": bool(s.essential),
                    "minimum": s.minimum,
                }
                for s in self.stages
            ]
        }

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or not isinstance(
            data.get("stages"), list
        ):
            raise PlanError("El plan guardado no tiene etapas.")
        stages = []
        for item in data["stages"]:
            if not isinstance(item, dict):
                raise PlanError("Una etapa guardada no es válida.")
            stages.append(
                Stage(
                    name=clean_name(item.get("name", "")),
                    minutes=item.get("minutes"),
                    essential=bool(item.get("essential", False)),
                    minimum=item.get("minimum", 1),
                )
            )
        plan = cls(tuple(stages))
        found = plan.problems()
        if found:
            raise PlanError(found[0])
        return plan

def core_minimum(minutes):
    """Minimo por defecto de una etapa esencial: CORE_FLOOR_PERCENT % de su
    duracion, redondeado hacia arriba."""
    return max(1, -(-minutes * CORE_FLOOR_PERCENT // 100))

def default_plan():
    """Plan de 100 minutos: secuencia CCA de siete etapas.

    Esenciales (nucleo de la clase): Analysis, Free Practice y
    Final Assessment. Las demas son flexibles.
    """
    return ClassPlan(
        (
            Stage("Objectives", 5, False, 2),
            Stage("Warm-up", 10, False, 5),
            Stage("Exposure", 15, False, 8),
            Stage("Analysis", 20, True, core_minimum(20)),
            Stage("Controlled Practice", 20, False, 10),
            Stage("Free Practice", 20, True, core_minimum(20)),
            Stage("Final Assessment", 10, True, core_minimum(10)),
        )
    )


def load_plan(data):
    """Plan guardado, o el plan por defecto si falta o esta danado."""
    try:
        return ClassPlan.from_dict(data)
    except PlanError:
        return default_plan()