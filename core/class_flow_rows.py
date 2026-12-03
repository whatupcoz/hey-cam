"""Filas y progreso de Class Flow para el panel del profesor.

Pieza pura (sin ventanas): convierte un `Schedule` en datos listos para
mostrar. Solo lee el horario; no cambia nada de la clase.
"""

from dataclasses import dataclass

from core.class_flow_view import format_clock
from core.class_scheduler import CURRENT, DONE, SKIPPED

NO_TIME = "\u2014"


@dataclass(frozen=True)
class StageRow:
    name: str
    status: str      # done, current, pending, skipped
    time: str        # "10:00", o "\u2014" si se salto
    essential: bool


def build_rows(schedule):
    rows = []
    for info in schedule.stages:
        if info.status == SKIPPED:
            text = NO_TIME
        elif info.status == DONE or schedule.finished:
            text = format_clock(info.original)
        else:
            text = format_clock(info.allotted)
        rows.append(StageRow(info.name, info.status, text, info.essential))
    return tuple(rows)


def overall_fraction(schedule):
    """Cuanto de la clase ya paso, de 0.0 a 1.0."""
    if schedule.finished or schedule.budget <= 0:
        return 1.0
    elapsed = schedule.budget - schedule.remaining_total
    return max(0.0, min(1.0, elapsed / schedule.budget))
