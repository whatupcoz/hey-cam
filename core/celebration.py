"""Qué muestra la tarjeta de celebración cuando se da o se quita un ticket o un
Spanish freeze. Solo decide textos y adornos (sin Qt); el dibujo está en
interface/celebration_popup.py."""

from dataclasses import dataclass

from core.ranking import rank_students

MINUS = "−"


@dataclass(frozen=True)
class Celebration:
    style: str        # "ticket", "freeze", "unfreeze" o "muted": decide los colores
    label: str        # el texto de la pastilla de arriba
    rank_text: str    # "#8": el número del estudiante en la lista
    name: str
    amount_text: str  # "+1" o "−1"
    badge_icon: str   # "ticket" o "snowflake" (dentro de la insignia)
    hero: str         # el dibujo grande de arriba: "ticket", "snowflake" o "ice"
    crown: bool       # corona sobre el círculo (va en el primer lugar)
    confetti: bool
    snow: bool        # nieve en las esquinas de la tarjeta
    drops: bool       # gotas de hielo derretido


def position_of(students, number):
    """Lugar de un estudiante en el marcador (1 = primero), o None si no está
    o no tiene tickets (sin tickets nadie va en primer lugar)."""
    for position, student in rank_students(students):
        if student.number == number:
            return position if student.tickets > 0 else None
    return None


def build_celebration(result, undone=False, rank=None):
    """result: ActionResult (kind, applied, number, name). rank: lugar del
    estudiante en el marcador, si se conoce."""
    is_ticket = result.kind == "tickets"
    gained = result.applied > 0
    amount = abs(result.applied)
    amount_text = ("+" if gained else MINUS) + str(amount)
    badge_icon = "ticket" if is_ticket else "snowflake"
    base = dict(
        rank_text=f"#{result.number}",
        name=" ".join(str(result.name).split()),
        amount_text=amount_text,
        badge_icon=badge_icon,
        crown=False,
        confetti=False,
        snow=False,
        drops=False,
    )
    hero = "ticket" if is_ticket else "snowflake"

    if undone:
        return Celebration(style="muted", label="Undone", hero=hero, **base)

    if is_ticket:
        if gained:
            base["crown"] = rank == 1
            base["confetti"] = True
            label = "Ticket Awarded!" if amount == 1 else "Tickets Awarded!"
            return Celebration(style="ticket", label=label, hero="ticket", **base)
        label = "Ticket Removed" if amount == 1 else "Tickets Removed"
        return Celebration(style="muted", label=label, hero="ticket", **base)

    if gained:
        base["snow"] = True
        return Celebration(
            style="freeze", label="Spanish Freeze", hero="snowflake", **base
        )
    base["drops"] = True
    return Celebration(style="unfreeze", label="Unfreeze!", hero="ice", **base)
