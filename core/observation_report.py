"""Reporte de texto de las observaciones de una clase (solo para el docente).

Logica pura: recibe las notas ya leidas y devuelve el texto. No abre bases
de datos ni ventanas. Muestra lo observado tal cual; los conteos solo
cuentan y no sacan conclusiones sobre nadie.
"""

from core.observations import (
    MODIFIER_LABELS,
    MODIFIERS,
    is_private,
    note_text,
    objective_summary,
)

DASH = "\u2014"
DOT = " \u00b7 "


def _who(number, names):
    name = names.get(number)
    return f"{number} {name}" if name else f"{number}"


def _list(numbers, names):
    return ", ".join(_who(n, names) for n in numbers) or DASH


def build_report(group, lesson, notes, objectives, students, day=""):
    """Texto del reporte de una clase.

    - notes: Observation de esa clase, en el orden en que se tomaron.
    - objectives: Objective de esa clase (puede ser []).
    - students: pares (numero, nombre) de los estudiantes del grupo.
    """
    names = dict(students)
    numbers = [number for number, _ in students]
    lines = [f"OBSERVACIONES {DASH} {group}{DOT}Clase {lesson}"]
    info = [f"Fecha: {day}"] if day else []
    info.append(f"{len(notes)} nota" + ("" if len(notes) == 1 else "s"))
    info.append("solo para el docente")
    lines.append(DOT.join(info))
    lines.append("")

    if objectives:
        lines.append("OBJETIVOS DE LA CLASE")
        summary = objective_summary(notes, objectives, numbers)
        for objective in objectives:
            groups = summary[objective.code]
            if objective.label and objective.label != objective.code:
                lines.append(f"{objective.code} ({objective.label})")
            else:
                lines.append(objective.code)
            for key, symbol in MODIFIERS.items():
                lines.append(
                    f"  {symbol} {MODIFIER_LABELS[key]}: {_list(groups[key], names)}"
                )
            lines.append(f"  Sin observar: {_list(groups['not_observed'], names)}")
            lines.append("")

    lines.append("POR ESTUDIANTE")
    by_student = {}
    for note in notes:
        by_student.setdefault(note.number, []).append(note)
    if not by_student:
        lines.append(f"  {DASH}")
        lines.append("")
    for number in sorted(by_student):
        lines.append(f"#{_who(number, names)}")
        tally = {}
        for note in by_student[number]:
            parts = []
            if note.created_at:
                parts.append(note.created_at[11:16])   # HH:MM
            parts.append(note.stage or "Sin etapa")
            parts.append(f"{note_text(note)} ({MODIFIER_LABELS[note.modifier]})")
            line = "  " + DOT.join(parts)
            if note.detail:
                line += f'  "{note.detail}"'
            if is_private(note):
                line += "  [privada]"
            lines.append(line)
            key = note_text(note)
            tally[key] = tally.get(key, 0) + 1
        repeated = [f"{key} \u00d7{count}" for key, count in tally.items() if count > 1]
        if repeated:
            lines.append("  Se repite: " + ", ".join(repeated))
        lines.append("")

    without = [n for n in numbers if n not in by_student]
    lines.append("SIN NOTAS HOY")
    lines.append("  " + _list(without, names))
    return "\n".join(lines) + "\n"