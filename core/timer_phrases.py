"""Frases del timer para muchas duraciones (sin Qt).

En lugar de escribir cada frase a mano, se generan: segundos de 5 en 5, minutos
de 1 a 20 y algunos más grandes (hasta 90), «one and a half minutes» y
combinaciones como «one minute thirty seconds». Cada frase pasa a la lista
cerrada de Vosk, así que el reconocimiento sigue siendo exacto y liviano."""

_ONES = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty"}

SECONDS = tuple(range(5, 60, 5)) + (60, 90)
MINUTES = tuple(range(1, 21)) + (25, 30, 35, 40, 45, 50, 55, 60, 75, 90)
HALF_MINUTES = (1, 2, 3, 4, 5)           # «one and a half minutes»
COMBO_MINUTES = tuple(range(1, 11))      # «two minutes thirty seconds»
COMBO_SECONDS = (15, 30, 45)


def number_words(number):
    """30 -> 'thirty', 45 -> 'forty five' (de 1 a 59, y 60, 75 y 90)."""
    if number < 20:
        return _ONES[number]
    if number < 60:
        tens, ones = divmod(number, 10)
        return _TENS[tens] + (f" {_ONES[ones]}" if ones else "")
    special = {60: "sixty", 75: "seventy five", 90: "ninety"}
    return special[number]


def _unit(count, unit, plural):
    words = number_words(count)
    return f"{words} {unit}s" if plural and count != 1 else f"{words} {unit}"


def simple_durations():
    """[(texto en plural, texto como adjetivo, segundos)] de una sola unidad."""
    items = []
    for s in SECONDS:
        items.append((_unit(s, "second", True), _unit(s, "second", False), s))
    for m in MINUTES:
        items.append((_unit(m, "minute", True), _unit(m, "minute", False), m * 60))
    for m in HALF_MINUTES:
        base = number_words(m)
        items.append(
            (f"{base} and a half minutes", f"{base} and a half minute", m * 60 + 30)
        )
    return items


def combo_durations():
    """Minutos y segundos juntos: «one minute thirty seconds» -> 90."""
    items = []
    for m in COMBO_MINUTES:
        for s in COMBO_SECONDS:
            plural = f"{_unit(m, 'minute', True)} {_unit(s, 'second', True)}"
            adjective = f"{_unit(m, 'minute', False)} {_unit(s, 'second', False)}"
            items.append((plural, adjective, m * 60 + s))
    return items


def duration_phrases():
    """{frase: (acción, segundos)} de fijar, iniciar, sumar y restar con muchas
    duraciones. command_processor las convierte en Command."""
    phrases = {}
    for plural, adjective, seconds in simple_durations():
        phrases[f"set {plural}"] = ("timer.set", seconds)
        phrases[f"add {plural}"] = ("timer.add", seconds)
        phrases[f"subtract {plural}"] = ("timer.subtract", seconds)
        phrases[f"start a {adjective} timer"] = ("timer.start_with", seconds)
    for plural, adjective, seconds in combo_durations():
        phrases[f"set {plural}"] = ("timer.set", seconds)
        phrases[f"start a {adjective} timer"] = ("timer.start_with", seconds)
    return phrases
