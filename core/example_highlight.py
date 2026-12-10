"""Encuentra la palabra consultada dentro de la frase de ejemplo (sin Qt).

La tarjeta de vocabulario subraya la palabra en el ejemplo. La palabra puede
aparecer conjugada o en plural ("work" -> "works", "working"; "make" ->
"making"; "study" -> "studies"; "stop" -> "stopped"), así que se buscan esas
formas comunes, siempre como palabra completa ("work" no marca "workshop").
"""

import re

SUFFIXES = ("s", "es", "ed", "d", "ing", "ly", "er", "ers")


def word_forms(word):
    """La palabra y sus formas comunes, de la más larga a la más corta."""
    word = word.strip()
    forms = {word}
    for suffix in SUFFIXES:
        forms.add(word + suffix)
    lower = word.lower()
    if lower.endswith("e") and len(lower) > 2:           # make -> making, maker
        stem = word[:-1]
        for suffix in ("ing", "er", "ers"):
            forms.add(stem + suffix)
    if lower.endswith("y") and len(lower) > 2:           # study -> studies, studied
        stem = word[:-1]
        for suffix in ("ies", "ied", "ier", "iers"):
            forms.add(stem + suffix)
    if len(lower) > 2 and lower[-1].isalpha() and lower[-1] not in "aeiouwxy" \
            and lower[-2] in "aeiou":                    # stop -> stopped, running
        stem = word + word[-1]
        for suffix in ("ing", "ed", "er", "ers"):
            forms.add(stem + suffix)
    return sorted(forms, key=len, reverse=True)


def find_word(text, word):
    """(inicio, fin) de la primera aparición de 'word' (o de una forma suya)
    en 'text', o None si no está. Para una frase ("look up") se conjuga la
    primera palabra."""
    if not text or not word or not word.strip():
        return None
    parts = word.split()
    first = "|".join(re.escape(form) for form in word_forms(parts[0]))
    rest = "".join(r"\s+" + re.escape(part) for part in parts[1:])
    pattern = re.compile(rf"(?<!\w)(?:{first}){rest}(?!\w)", re.IGNORECASE)
    found = pattern.search(text)
    return (found.start(), found.end()) if found else None
