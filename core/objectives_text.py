"""Textos cortos de los objetivos de clase, sin pantalla.

Los usa la tarjeta "Class objectives" de la pagina Class Flow. Los objetivos
llegan como pares (codigo, descripcion).
"""


def codes_text(objectives):
    """Los codigos separados por comas: 'PAST, BE'."""
    return ", ".join(code for code, _ in objectives)


def summary_text(group, lesson, objectives):
    """Una linea para el encabezado: 'Grupo 1 · Class 4 · PAST, BE'."""
    parts = []
    if group:
        parts.append(group)
    parts.append(f"Class {lesson}")
    parts.append(codes_text(objectives) if objectives else "no objectives yet")
    return " · ".join(parts)


def planned_items(plan):
    """El menu de clases ya planeadas: [(clase, 'Class 3: PAST, BE')] en orden.
    Las clases sin objetivos no aparecen."""
    return [
        (lesson, f"Class {lesson}: {codes_text(plan[lesson])}")
        for lesson in sorted(plan)
        if plan[lesson]
    ]
