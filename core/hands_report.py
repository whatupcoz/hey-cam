"""Resumen de Hands Up para el reporte de observaciones (logica pura).

Recibe lo que se registro de la clase de hoy ({numero: {raised, attended,
camera}}) y los estudiantes del grupo, y calcula lo que el docente necesita:
quien participa poco y a quien no se le dio la palabra. Son conteos, no
juicios; miden iniciativa para participar, no la calidad de lo que dicen.
Si hoy no se uso Hands Up no hay resumen (None): nunca se muestra "todos en 0".
"""

LOW_HANDS = 1        # "participan poco": 0 o 1 mano en la clase
NOT_CALLED_MIN = 2   # "levanto la mano y no se le dio la palabra": 2 o mas sin atender


def _counts(hands, number):
    entry = hands.get(number) or {}
    return (
        int(entry.get("raised", 0)),
        int(entry.get("attended", 0)),
        int(entry.get("camera", 0)),
    )


def hands_summary(hands, students):
    """Un dict con el resumen, o None si hoy no hubo manos ni turnos."""
    if not hands:
        return None
    rows = []
    for number, _name in students:
        raised, attended, camera = _counts(hands, number)
        rows.append((number, raised, attended, camera))
    raised_total = sum(r for _, r, _, _ in rows)
    attended_total = sum(a for _, _, a, _ in rows)
    if raised_total == 0 and attended_total == 0:
        return None
    low = sorted(
        ((n, r) for n, r, _, _ in rows if r <= LOW_HANDS),
        key=lambda item: (item[1], item[0]),
    )
    not_called = [
        (n, r, a) for n, r, a, _ in rows if r - a >= NOT_CALLED_MIN
    ]
    return {
        "raised": raised_total,
        "attended": attended_total,
        "with_hand": sum(1 for _, r, _, _ in rows if r >= 1),
        "class_size": len(rows),
        "low": low,
        "not_called": not_called,
        "everyone": [(n, r, a) for n, r, a, _ in rows],
        "camera_used": any(c > 0 for _, _, _, c in rows),
    }


def ai_line(hands, number):
    """La linea de Hands Up de un estudiante para la IA, o None si no tiene
    datos (a quien no tiene, no se le escribe nada: ni siquiera un 0)."""
    raised, attended, _camera = _counts(hands or {}, number)
    if raised == 0 and attended == 0:
        return None
    times = "1 vez" if raised == 1 else f"{raised} veces"
    called = "1 vez" if attended == 1 else f"{attended} veces"
    return f"Hands Up: levantó la mano {times}; se le dio la palabra {called}"
