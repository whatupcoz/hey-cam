"""Reporte visual de observaciones (HTML que Qt convierte a PDF) y el bloque
de texto para usar con una IA.

Logica pura: recibe las notas ya leidas y devuelve texto. No abre bases de
datos ni ventanas. Las paginas 1 y 2 son para el docente (con todo, incluso
las notas privadas); la ultima pagina es para pegar o subir a una IA y NO
incluye las notas privadas ("Observar mas" y el codigo AI).

Son conteos de lo observado, no juicios: el docente decide que hacer.
"""

import html

from core.course import clamp_lesson
from core.observation_report import (
    THEME_MIN_STUDENTS,
    FOLLOW_UP_MIN_NOTES,
    action_data,
)
from core.observations import (
    GENERAL_CODES,
    MODIFIER_LABELS,
    MODIFIERS,
    is_private,
    objective_summary,
)
from core.hands_report import LOW_HANDS, NOT_CALLED_MIN, ai_line, hands_summary
from core.vocab_export import safe_name

NAVY = "#12263A"
INK = "#12263A"
MUTED = "#5C6B7A"
LINE = "#D5DDE5"
HEADER_SUB = "#B8D8D4"
ACT_BG = "#FDEDEA"      # tarjeta "Para actuar"
STRENGTH_BG = "#E4F5F2"  # tarjeta "Fortalezas"
AI_BG = "#F3F6F9"

# modificador -> (color del texto, color de fondo)
MOD_COLORS = {
    "plus": ("#1F7A52", "#DDF3E8"),
    "minus": ("#B83232", "#FBDADA"),
    "mixed": ("#6A42B5", "#E8E0F7"),
    "unclear": ("#B8650F", "#FDEBD3"),
}

# Nombres en espanol de los codigos generales (el codigo se conserva)
CODE_NAMES_ES = {
    "P": "Participación",
    "PR": "Pronunciación",
    "GR": "Gramática",
    "SP": "Usa español",
    "AQ": "Hace preguntas",
    "FLP": "Flipped learning",
    "PL": "Trabajo en plataforma",
    "AP": "Plan de acción",
    "AI": "Muy avanzado / parece leído",
}

AI_INSTRUCTIONS = (
    "Eres mi asistente de docente de inglés. Con las observaciones de abajo, "
    "escribe un comentario para cada estudiante usando la técnica del "
    "sándwich, en un solo párrafo:\n"
    "1. Empieza mencionando los puntos buenos y las fortalezas de su desempeño.\n"
    "2. En el medio, menciona los aspectos que necesita reforzar en su "
    "proceso, con lenguaje asertivo y sin comentarios que suenen personales.\n"
    "3. Cierra con consejos de mejora sobre su desempeño en clase y un plan "
    "de acción claro que el estudiante pueda seguir de forma autónoma.\n"
    "Reglas: escribe en español y en tercera persona (por ejemplo, \u201cDaniel "
    "ha demostrado\u2026\u201d). Usa solo lo que está escrito en las "
    "observaciones: no inventes nada, ni enlaces. Los comentarios deben ser "
    "coherentes con las calificaciones: si te las doy, ajusta el tono a ellas; "
    "si no, no las supongas. Si hay poca información de un estudiante, dilo "
    "en una frase y no rellenes. Si aparece una línea de Hands Up (manos "
    "levantadas), úsala solo como apoyo: para reconocer su iniciativa o para "
    "sugerir cómo invitarlo a participar; no compares estudiantes con ese dato."
)
AI_LEGEND = (
    "Bien = lo hace bien. A mejorar = necesita mejorar. A veces = lo hace de "
    "forma irregular."
)

DOT = " · "
BULLET = "•"
DASH = "—"
ARROW = " › "


# ---------- nombres y textos cortos ----------

def pdf_filename(group, lesson, day):
    """'Observaciones TA2.1 clase 04 2026-12-12.pdf' (por grupo, para que dos
    grupos el mismo dia no se reemplacen)."""
    label = safe_name(group)
    middle = f" {label}" if label else ""
    return f"Observaciones{middle} clase {clamp_lesson(lesson):02d} {day}.pdf"


def _who(number, names):
    name = names.get(number)
    return name if name else f"Estudiante {number}"


def _labels(objectives):
    labels = dict(CODE_NAMES_ES)
    for code in GENERAL_CODES:
        labels.setdefault(code, GENERAL_CODES[code])
    labels.update({o.code: o.label for o in objectives})
    return labels


def _code(code, labels):
    label = labels.get(code, "")
    return f"{label} ({code})" if label and label != code else code


def _topic(code, aspect, labels):
    text = _code(code, labels)
    if aspect:
        text += ARROW + _code(aspect, labels)
    return text


def _times(text, count):
    return f"{text} ×{count}" if count > 1 else text


def _people(who, names):
    return ", ".join(_times(_who(n, names), c) for n, c in sorted(who.items()))


def _plural(count, one, many):
    return f"{count} {one if count == 1 else many}"


# ---------- bloque para la IA ----------

def ai_sections(group, lesson, notes, objectives, students, day="", hands=None):
    """El bloque para la IA como estructura: (encabezado, [lineas], [estudiantes]).

    estudiantes: [(titulo, [lineas])]. Sin notas privadas.
    """
    names = dict(students)
    labels = _labels(objectives)
    shared = [n for n in notes if not is_private(n)]

    head = [f"Grupo: {group}{DOT}Clase {lesson}" + (f"{DOT}{day}" if day else "")]
    if objectives:
        head.append(
            "Objetivos de la clase: "
            + "; ".join(f"{o.code} = {o.label}" for o in objectives)
        )
    head.append(AI_LEGEND)

    by_student = {}
    for note in shared:
        by_student.setdefault(note.number, []).append(note)

    blocks = []
    # Quien tiene datos de Hands Up pero ninguna nota tambien tiene su bloque
    with_hands = {n for n, _ in students if ai_line(hands, n)}
    for number in sorted(set(by_student) | with_hands):
        grouped = {}   # (codigo, aspecto, modificador) -> [notas]
        for note in by_student.get(number, []):
            grouped.setdefault((note.code, note.aspect, note.modifier), []).append(note)
        lines = []
        for (code, aspect, modifier), items in grouped.items():
            line = (
                f"- {_topic(code, aspect, labels)}: "
                f"{_times(MODIFIER_LABELS[modifier], len(items))}"
            )
            examples = []
            for item in items:
                if item.detail and item.detail not in examples:
                    examples.append(item.detail)
            if examples:
                line += ". Ejemplos: " + "; ".join(f"“{e}”" for e in examples)
            lines.append(line)
        hands_line = ai_line(hands, number)
        if hands_line:
            lines.append(f"- {hands_line}")
        blocks.append((f"{_who(number, names)} (n.º {number})", lines))

    without = [
        _who(number, names) for number, _ in students
        if number not in by_student and number not in with_hands
    ]
    if without:
        blocks.append(("Sin observaciones de hoy", [", ".join(without)]))
    return head, blocks


def build_ai_text(group, lesson, notes, objectives, students, day="", hands=None):
    """El mismo bloque, como texto simple (para guardarlo o pegarlo)."""
    head, blocks = ai_sections(
        group, lesson, notes, objectives, students, day, hands
    )
    lines = [AI_INSTRUCTIONS, ""] + head + [""]
    for title, items in blocks:
        lines.append(title)
        lines.extend(items)
        lines.append("")
    return "\n".join(lines)


# ---------- HTML del PDF ----------

def _esc(text):
    return html.escape(str(text))


def _chip(text, modifier):
    color, background = MOD_COLORS[modifier]
    return (
        f'<td bgcolor="{background}" style="color:{color}; font-weight:bold;">'
        f"{_esc(text)}</td>"
    )


def _header(group, lesson, day, count):
    sub = f"{group}{DOT}Clase {lesson}" + (f"{DOT}{day}" if day else "")
    return (
        '<table width="100%" cellspacing="0" cellpadding="12"><tr>'
        f'<td bgcolor="{NAVY}">'
        '<span style="color:#FFFFFF; font-size:20pt; font-weight:bold;">'
        "Observaciones de clase</span><br/>"
        f'<span style="color:{HEADER_SUB}; font-size:11pt;">{_esc(sub)}</span><br/>'
        f'<span style="color:#9FB3C8; font-size:9pt;">'
        f'{_plural(count, "nota", "notas")}{DOT}Solo para el docente</span>'
        "</td></tr></table>"
    )


def _line(text):
    return f'<div style="margin-top:3px;">{BULLET} {_esc(text)}</div>'


def _subhead(text):
    return (
        f'<div style="margin-top:8px; font-weight:bold; color:{MUTED}; '
        f'font-size:9pt;">{_esc(text)}</div>'
    )


def _action_card(notes, numbers, names, labels):
    themes, follow, unclear, without = action_data(notes, numbers)
    out = ['<div style="font-size:12pt; font-weight:bold; color:#B83232;">Para actuar</div>']
    if themes:
        out.append(_subhead(f"Repasar con toda la clase ({THEME_MIN_STUDENTS} o más)"))
        for topic, who in themes:
            out.append(_line(f"{_topic(*topic, labels)}: {_people(who, names)}"))
    if follow:
        out.append(_subhead(f"Seguimiento individual ({FOLLOW_UP_MIN_NOTES} o más notas por mejorar)"))
        for number, topics in follow:
            items = ", ".join(_times(_topic(*t, labels), c) for t, c in topics.items())
            out.append(_line(f"{_who(number, names)}: {items}"))
    if unclear:
        out.append(_subhead("Por confirmar (Observar más)"))
        for note in unclear:
            out.append(_line(
                f"{_who(note.number, names)}: {_topic(note.code, note.aspect, labels)}"
            ))
    if not (themes or follow or unclear):
        out.append('<div style="margin-top:6px;">Nada pendiente en esta clase.</div>')
    if without:
        out.append(_subhead("Sin observar hoy"))
        out.append(f'<div style="margin-top:3px;">'
                   f'{_esc(", ".join(_who(n, names) for n in without))}</div>')
    return "".join(out)


def _strengths_card(notes, names, labels):
    by_topic = {}
    for note in notes:
        if note.modifier == "plus":
            who = by_topic.setdefault((note.code, note.aspect), {})
            who[note.number] = who.get(note.number, 0) + 1
    out = ['<div style="font-size:12pt; font-weight:bold; color:#1F7A52;">Fortalezas</div>']
    if not by_topic:
        out.append(f'<div style="margin-top:6px;">{DASH}</div>')
    for topic, who in by_topic.items():
        out.append(_line(f"{_topic(*topic, labels)}: {_people(who, names)}"))
    return "".join(out)


def _cards(notes, numbers, names, labels):
    return (
        '<table width="100%" cellspacing="8" cellpadding="10"><tr>'
        f'<td width="50%" valign="top" bgcolor="{ACT_BG}">'
        f"{_action_card(notes, numbers, names, labels)}</td>"
        f'<td width="50%" valign="top" bgcolor="{STRENGTH_BG}">'
        f"{_strengths_card(notes, names, labels)}</td>"
        "</tr></table>"
    )


def _title(text):
    return (
        f'<div style="margin-top:14px; font-size:13pt; font-weight:bold; '
        f'color:{INK};">{_esc(text)}</div>'
    )


def _objectives_strip(notes, objectives, numbers):
    summary = objective_summary(notes, objectives, numbers)
    rows = []
    for objective in objectives:
        groups = summary[objective.code]
        counts = []
        for key, symbol in MODIFIERS.items():
            counts.append(f"{symbol} {MODIFIER_LABELS[key]} {len(groups[key])}")
        counts.append(f"Sin observar {len(groups['not_observed'])}")
        label = objective.label if objective.label != objective.code else ""
        rows.append(
            "<tr>"
            f'<td width="12%" bgcolor="{NAVY}" align="center" '
            f'style="color:#FFFFFF; font-weight:bold;">{_esc(objective.code)}</td>'
            f'<td width="30%">{_esc(label)}</td>'
            f'<td style="color:{MUTED}; font-size:9pt;">{_esc(DOT.join(counts))}</td>'
            "</tr>"
        )
    return (
        _title("Objetivos de la clase")
        + '<table width="100%" cellspacing="3" cellpadding="6">'
        + "".join(rows) + "</table>"
    )


def _detail_table(notes, names, labels):
    by_student = {}
    for note in notes:
        by_student.setdefault(note.number, []).append(note)
    if not by_student:
        return _title("Detalle por estudiante") + f"<p>{DASH}</p>"

    head = (
        "<tr>"
        + "".join(
            f'<td bgcolor="{LINE}" style="font-weight:bold;" {width}>{text}</td>'
            for text, width in (
                ("Estudiante", 'width="16%"'),
                ("Observación", 'width="40%"'),
                ("Evidencia", ""),
            )
        )
        + "</tr>"
    )
    rows = []
    for number in sorted(by_student):
        for index, note in enumerate(by_student[number]):
            who = _esc(_who(number, names)) if index == 0 else ""
            symbol = MODIFIERS[note.modifier]
            text = f"{_topic(note.code, note.aspect, labels)}  {symbol} {MODIFIER_LABELS[note.modifier]}"
            evidence = []
            if note.created_at:
                evidence.append(note.created_at[11:16])
            if note.stage:
                evidence.append(note.stage)
            if note.detail:
                evidence.append(f"“{note.detail}”")
            if is_private(note):
                evidence.append("(privada)")
            rows.append(
                "<tr>"
                f'<td valign="top" style="font-weight:bold;">{who}</td>'
                f"{_chip(text, note.modifier)}"
                f'<td style="color:{MUTED};">{_esc(DOT.join(evidence))}</td>'
                "</tr>"
            )
    return (
        _title("Detalle por estudiante")
        + '<table width="100%" cellspacing="2" cellpadding="5">'
        + head + "".join(rows) + "</table>"
    )


def _totals(notes):
    counts = {key: 0 for key in MODIFIERS}
    for note in notes:
        counts[note.modifier] += 1
    cells = []
    for key, symbol in MODIFIERS.items():
        color, background = MOD_COLORS[key]
        cells.append(
            f'<td align="center" bgcolor="{background}" style="color:{color};">'
            f'<span style="font-size:15pt; font-weight:bold;">{counts[key]}</span><br/>'
            f"{symbol} {MODIFIER_LABELS[key]}</td>"
        )
    cells.append(
        f'<td align="center" bgcolor="{LINE}">'
        f'<span style="font-size:15pt; font-weight:bold;">{len(notes)}</span><br/>'
        "Total</td>"
    )
    return (
        _title("Resumen de notas")
        + '<table width="100%" cellspacing="4" cellpadding="6"><tr>'
        + "".join(cells) + "</tr></table>"
    )


def _ai_page(group, lesson, notes, objectives, students, day, hands=None):
    head, blocks = ai_sections(
        group, lesson, notes, objectives, students, day, hands
    )
    out = [
        '<div style="page-break-before:always; font-size:16pt; font-weight:bold;">'
        "Para usar con una IA</div>",
        f'<div style="color:{MUTED}; font-size:9pt;">Sube este PDF a la IA o copia '
        "esta página. No incluye las notas privadas.</div>",
        f'<table width="100%" cellspacing="0" cellpadding="8" style="margin-top:8px;">'
        f'<tr><td bgcolor="{AI_BG}">{_esc(AI_INSTRUCTIONS).replace(chr(10), "<br/>")}</td></tr></table>',
    ]
    for line in head:
        out.append(f'<div style="margin-top:4px;">{_esc(line)}</div>')
    for title, lines in blocks:
        out.append(
            f'<div style="margin-top:10px; font-weight:bold;">{_esc(title)}</div>'
        )
        for line in lines:
            out.append(f'<div style="margin-top:2px;">{_esc(line)}</div>')
    return "".join(out)


def _hands_section(summary, names):
    """Participacion (Hands Up): quien participa poco y a quien no se le dio la
    palabra. Solo para el docente; mide iniciativa, no calidad."""
    out = [_title("Participación (Hands Up)")]
    out.append(
        f'<div style="margin-top:4px;">{summary["raised"]} manos levantadas'
        f'{DOT}{summary["attended"]} atendidas{DOT}'
        f'{summary["with_hand"]} de {summary["class_size"]} estudiantes levantaron la mano</div>'
    )
    low = ", ".join(f"{_who(n, names)} ({r})" for n, r in summary["low"]) or "nadie"
    out.append(_subhead(f"Participan poco ({LOW_HANDS} mano o menos hoy)"))
    out.append(f'<div style="margin-top:3px;">{_esc(low)}</div>')
    if summary["not_called"]:
        out.append(_subhead(
            f"Levantaron la mano y no se les dio la palabra ({NOT_CALLED_MIN} o más sin atender)"
        ))
        out.append(f'<div style="margin-top:3px;">{_esc(", ".join(f"{_who(n, names)} ({r} manos, {a} atendidas)" for n, r, a in summary["not_called"]))}</div>')
    everyone = DOT.join(f"{_who(n, names)} {r}/{a}" for n, r, a in summary["everyone"])
    out.append(
        f'<div style="margin-top:8px; color:{MUTED}; font-size:8.5pt;">'
        f"Manos / atendidas: {_esc(everyone)}</div>"
    )
    note = "Mide iniciativa para participar, no la calidad. Cero manos no significa que no haya participado."
    if summary["camera_used"]:
        note += " Si la cámara no cubre toda el aula, los estudiantes del fondo pueden aparecer con menos manos."
    out.append(
        f'<div style="margin-top:4px; color:{MUTED}; font-size:8.5pt;">{_esc(note)}</div>'
    )
    return "".join(out)


def build_html(group, lesson, notes, objectives, students, day="", hands=None):
    """El reporte completo como HTML sencillo, que Qt convierte a PDF."""
    names = dict(students)
    numbers = [number for number, _ in students]
    labels = _labels(objectives)

    body = [
        f"<html><body style=\"font-family:'Segoe UI',Arial,sans-serif; "
        f'color:{INK}; font-size:10pt;">',
        _header(group, lesson, day, len(notes)),
        _cards(notes, numbers, names, labels),
    ]
    summary = hands_summary(hands, students)
    if summary is not None:
        body.append(_hands_section(summary, names))
    if objectives:
        body.append(_objectives_strip(notes, objectives, numbers))
    body.append(_detail_table(notes, names, labels))
    body.append(_totals(notes))
    body.append(_ai_page(group, lesson, notes, objectives, students, day, hands))
    body.append("</body></html>")
    return "".join(body)
