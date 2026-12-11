"""Que dice la franja de tickets en su ultimo suceso: solo un icono, el nombre
del estudiante y el cambio ("+2 tickets"). No muestra el total, el lugar en el
marcador ni el numero del estudiante. Sin Qt; el dibujo esta en
interface/tracker_window.py."""

from dataclasses import dataclass

MINUS = "−"

GAIN = "gain"      # dorado: gano tickets
MUTED = "muted"    # apagado: se quitaron tickets o se deshizo algo
FREEZE = "freeze"  # cian: Spanish freeze


@dataclass(frozen=True)
class Toast:
    icon: str          # "ticket" o "snowflake"
    name: str
    amount_text: str   # "+2 tickets"
    tone: str


def _tickets_word(amount):
    return "ticket" if amount == 1 else "tickets"


def build_toast(result, undone=False):
    """result: ActionResult (kind, applied, number, name)."""
    name = " ".join(str(result.name).split())
    amount = abs(result.applied)
    is_ticket = result.kind == "tickets"
    icon = "ticket" if is_ticket else "snowflake"

    if undone:
        return Toast(icon, name, "Undone", MUTED)
    if result.applied == 0:
        return Toast(icon, name, "No change", MUTED)
    if is_ticket:
        if result.applied > 0:
            return Toast(icon, name, f"+{amount} {_tickets_word(amount)}", GAIN)
        return Toast(icon, name, f"{MINUS}{amount} {_tickets_word(amount)}", MUTED)
    if result.applied > 0:
        return Toast(icon, name, "Spanish Freeze", FREEZE)
    return Toast(icon, name, "Unfrozen", FREEZE)
