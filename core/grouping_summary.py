"""Cuentas para el resumen de Smart Grouping (sin Qt)."""

from core.grouping import HIGH, LOW, MEDIUM, NONE

LEVEL_ORDER = (HIGH, MEDIUM, LOW, NONE)
LEVEL_LABELS = {HIGH: "High", MEDIUM: "Medium", LOW: "Low", NONE: "Unclassified"}


def level_counts(present_levels):
    """[(nivel, cuantos)] en el orden Alto, Medio, Bajo, Sin clasificar.
    'present_levels' es {numero: nivel} solo de los presentes."""
    counts = {level: 0 for level in LEVEL_ORDER}
    for level in present_levels.values():
        counts[level if level in counts else NONE] += 1
    return [(level, counts[level]) for level in LEVEL_ORDER]


def present_text(present, total):
    return f"Present: {present} / {total}"


def level_text(level, count):
    return f"{LEVEL_LABELS[level]}: {count}"
