"""Reporte de texto de las observaciones de una clase (solo para el docente).

Logica pura: recibe las notas ya leidas y devuelve el texto. No abre bases
de datos ni ventanas.

Esta ordenado para actuar: primero lo que conviene repasar con toda la
clase, el seguimiento individual, lo que falta confirmar y a quien no se
observo; luego las fortalezas, los objetivos y el detalle. Son conteos de lo
observado, no juicios: el docente decide que hacer.
"""

from core.hands_report import LOW_HANDS, NOT_CALLED_MIN, hands_summary
from core.observations import (
    GENERAL_CODES,
    MODIFIER_LABELS,
    MODIFIERS,
    is_private,
    objective_summary,
)

DASH = "\u2014"
DOT = " \u00b7 "
BULLET = "\u2022"
NEEDS_WORK = ("minus", "mixed")   # A mejorar, A veces
THEME_MIN_STUDENTS = 2            # "repasar con toda la clase" desde 2 estudiantes
FOLLOW_UP_MIN_NOTES = 2           # "seguimiento individual" desde 2 notas


def _who(number, names):
    name = names.get(number)
    return f"{number} {name}" if name else f"{number}"


def _list(numbers, names):
    return ", ".join(_who(n, names) for n in numbers) or DASH


def _times(text, count):
    return f"{text} \u00d7{count}" if count > 1 else text


def _labels(objectives):
    labels = dict(GENERAL_CODES)
    labels.update({o.code: o.label for o in objectives})
    return labels


def _code(code, labels):
    label = labels.get(code, "")
    return f"{code} {label}" if label and label != code else code


def topic_text(code, aspect, labels):
    """'SP Uses Spanish' o 'PAST Past verbs > PR Pronunciation'."""
    text = _code(code, labels)
    if aspect:
        text += " > " + _code(aspect, labels)
    return text


def _add(table, key, number):
    who = table.setdefault(key, {})
    who[number] = who.get(number, 0) + 1


def _people(who, names):
    return ", ".join(_times(_who(n, names), c) for n, c in sorted(who.items()))


def build_report(group, lesson, notes, objectives, students, day="", hands=None):
    """Texto del reporte de una clase.

    - notes: Observation de esa clase, en el orden en que se tomaron.
    - objectives: Objective de esa clase (puede ser []).
    - students: pares (numero, nombre) de los estudiantes del grupo.
    """
    names = dict(students)
    numbers = [number for number, _ in students]
    labels = _labels(objectives)

    lines = [f"OBSERVACIONES {DASH} {group}{DOT}Clase {lesson}"]
    info = [f"Fecha: {day}"] if day else []
    info.append(f"{len(notes)} nota" + ("" if len(notes) == 1 else "s"))
    info.append("solo para el docente")
    lines.append(DOT.join(info))
    lines.append("")

    lines.extend(_action_section(notes, numbers, names, labels))
    lines.extend(_hands_section_text(hands, students, names))
    lines.extend(_strengths_section(notes, names, labels))
    if objectives:
        lines.extend(_objectives_section(notes, objectives, numbers, names))
    lines.extend(_detail_section(notes, names, labels))
    return "\n".join(lines) + "\n"


def action_data(notes, numbers):
    """Lo que conviene atender, ya calculado (lo usan el texto y el PDF).

    Devuelve (temas, seguimiento, por_confirmar, sin_observar):
    - temas: [((codigo, aspecto), {numero: veces})] con THEME_MIN_STUDENTS o mas
    - seguimiento: [(numero, {(codigo, aspecto): veces})] con FOLLOW_UP_MIN_NOTES o mas
    - por_confirmar: las notas "Observar mas"
    - sin_observar: numeros de estudiantes sin ninguna nota
    """
    by_topic = {}     # (codigo, aspecto) -> {numero: veces}
    by_student = {}   # numero -> {(codigo, aspecto): veces}
    for note in notes:
        if note.modifier in NEEDS_WORK:
            topic = (note.code, note.aspect)
            _add(by_topic, topic, note.number)
            _add(by_student, note.number, topic)

    themes = [(t, who) for t, who in by_topic.items() if len(who) >= THEME_MIN_STUDENTS]
    follow = [
        (number, topics) for number, topics in sorted(by_student.items())
        if sum(topics.values()) >= FOLLOW_UP_MIN_NOTES
    ]
    unclear = [n for n in notes if n.modifier == "unclear"]
    observed = {note.number for note in notes}
    without = [n for n in numbers if n not in observed]
    return themes, follow, unclear, without


def _action_section(notes, numbers, names, labels):
    lines = ["PARA ACTUAR"]
    themes, follow, unclear, without = action_data(notes, numbers)
    if themes:
        lines.append(
            f"  Para repasar con toda la clase ({THEME_MIN_STUDENTS} o m\u00e1s estudiantes):"
        )
        for topic, who in themes:
            lines.append(f"    {BULLET} {topic_text(*topic, labels)}: {_people(who, names)}")

    if follow:
        lines.append(
            f"  Seguimiento individual ({FOLLOW_UP_MIN_NOTES} o m\u00e1s notas por mejorar):"
        )
        for number, topics in follow:
            items = ", ".join(
                _times(topic_text(*t, labels), c) for t, c in topics.items()
            )
            lines.append(f"    {BULLET} {_who(number, names)}: {items}")

    if unclear:
        lines.append("  Por confirmar (Observar m\u00e1s):")
        for note in unclear:
            lines.append(
                f"    {BULLET} {_who(note.number, names)}: "
                f"{topic_text(note.code, note.aspect, labels)}"
            )

    if not (themes or follow or unclear):
        lines.append("  Nada pendiente en esta clase.")

    if without:
        lines.append("  Sin observar hoy:")
        lines.append("    " + _list(without, names))
    lines.append("")
    return lines


def _hands_section_text(hands, students, names):
    """PARTICIPACION (Hands Up), solo si hoy se uso Hands Up."""
    summary = hands_summary(hands, students)
    if summary is None:
        return []
    lines = [
        "PARTICIPACION (Hands Up)",
        f"  {summary['raised']} manos levantadas{DOT}{summary['attended']} atendidas"
        f"{DOT}{summary['with_hand']} de {summary['class_size']} estudiantes levantaron la mano",
    ]
    low = ", ".join(f"{_who(n, names)} ({r})" for n, r in summary["low"]) or DASH
    lines.append(f"  Participan poco ({LOW_HANDS} mano o menos): {low}")
    if summary["not_called"]:
        items = ", ".join(
            f"{_who(n, names)} ({r} manos, {a} atendidas)"
            for n, r, a in summary["not_called"]
        )
        lines.append(
            f"  Levantaron la mano y no se les dio la palabra ({NOT_CALLED_MIN} o mas): {items}"
        )
    lines.append(
        "  Mide iniciativa, no calidad: cero manos no significa que no haya participado."
    )
    lines.append("")
    return lines


def _strengths_section(notes, names, labels):
    lines = ["FORTALEZAS"]
    by_topic = {}
    for note in notes:
        if note.modifier == "plus":
            _add(by_topic, (note.code, note.aspect), note.number)
    if not by_topic:
        lines.append(f"  {DASH}")
    for topic, who in by_topic.items():
        lines.append(f"  {BULLET} {topic_text(*topic, labels)}: {_people(who, names)}")
    lines.append("")
    return lines


def _objectives_section(notes, objectives, numbers, names):
    lines = ["OBJETIVOS DE LA CLASE"]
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
    return lines


def _detail_section(notes, names, labels):
    lines = ["DETALLE POR ESTUDIANTE"]
    by_student = {}
    for note in notes:
        by_student.setdefault(note.number, []).append(note)
    if not by_student:
        lines.append(f"  {DASH}")
    for number in sorted(by_student):
        lines.append(f"#{_who(number, names)}")
        for note in by_student[number]:
            parts = []
            if note.created_at:
                parts.append(note.created_at[11:16])   # HH:MM
            parts.append(note.stage or "Sin etapa")
            parts.append(topic_text(note.code, note.aspect, labels))
            parts.append(f"{MODIFIERS[note.modifier]} {MODIFIER_LABELS[note.modifier]}")
            line = "  " + DOT.join(parts)
            if note.detail:
                line += f'  "{note.detail}"'
            if is_private(note):
                line += "  [privada]"
            lines.append(line)
        lines.append("")
    return lines

def report_filename(lesson, day):
    """Nombre del archivo del reporte: 'clase_04_2026-12-12.txt'."""
    from core.course import clamp_lesson
    return f"clase_{clamp_lesson(lesson):02d}_{day}.txt"