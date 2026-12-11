"""El curso: en que clase (1 a 18) vamos y cuando toca Reward time.

Logica pura, sin pantalla. El numero de clase y "cada cuantas clases hay
Reward time" se guardan en la base del seguimiento (TrackerStore).
"""

TOTAL_LESSONS = 18
DEFAULT_REWARD_EVERY = 2   # Reward time cada 2 clases; el docente lo puede cambiar
MAX_REWARD_EVERY = TOTAL_LESSONS


def clamp_lesson(value, total=TOTAL_LESSONS):
    """Un numero de clase valido (1 a total); si el dato no sirve, la clase 1."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 1
    return max(1, min(total, number))


def clamp_every(value):
    """Cada cuantas clases hay Reward time (1 a 18); si no sirve, el valor por defecto."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_REWARD_EVERY
    return max(1, min(MAX_REWARD_EVERY, number))


def next_lesson(lesson, total=TOTAL_LESSONS):
    """La clase que sigue; al llegar a la ultima se queda en ella."""
    return min(total, clamp_lesson(lesson, total) + 1)


def is_reward_lesson(lesson, every=DEFAULT_REWARD_EVERY):
    """True si en esta clase toca Reward time (clases 2, 4, 6... con every=2)."""
    return clamp_lesson(lesson) % clamp_every(every) == 0


def lesson_text(lesson, every=DEFAULT_REWARD_EVERY, total=TOTAL_LESSONS):
    """Texto corto para el docente: 'Clase 4 de 18 · hoy hay Reward time'."""
    lesson = clamp_lesson(lesson, total)
    text = f"Clase {lesson} de {total}"
    if is_reward_lesson(lesson, every):
        text += " · hoy hay Reward time"
    return text
