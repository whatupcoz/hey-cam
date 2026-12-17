"""Tipos de palabra para el vocabulario (sin Qt)."""

# Tal como se escriben y se dicen en voz alta
CATEGORIES = (
    "noun",
    "verb",
    "adjective",
    "adverb",
    "phrasal verb",
    "compound noun",
    "expression",
    "profession",
)

# Lo que se le dice a Gemini para que defina y busque la imagen del tipo correcto
HINTS = {
    "noun": "noun",
    "verb": "verb",
    "adjective": "adjective",
    "adverb": "adverb",
    "phrasal verb": "phrasal verb (define the whole phrase, not its separate words)",
    "compound noun": "compound noun (define the whole two-word thing)",
    "expression": "fixed expression (define the whole expression)",
    "profession": (
        "career or field of study (define the field and say what its "
        "professionals do; for image_query use a photo of a professional of "
        "that field at work: their job title plus the place where they work, "
        "for example nurse hospital, lawyer courtroom, software engineer "
        "computer; never the field name alone)"
    ),
}


# Cómo se puede DECIR cada tipo. El modelo de voz pequeño no conoce algunas
# palabras («phrasal») y las oye como otras («freeze»): se aceptan esas formas
# también, pero solo para las palabras que tienen ese tipo.
SPOKEN = {
    "phrasal verb": ("phrasal verb", "phrase verb", "freeze verb"),
    "compound noun": ("compound noun", "compound now"),
    "profession": ("profession", "career"),
}


# Como el modelo de voz pequeño OYE esos nombres (medido con una voz real):
# solo valen para pedir una palabra nueva sin lista. No entran en la lista
# cerrada, para no hacerla más grande.
HEARD_AS = {
    "compound noun": (
        "compound known", "compound down", "compare noun", "compare now",
    ),
    "phrasal verb": (
        "freeze up verb", "freeze a verb", "freeze or verb", "free so verb",
        "free soul verb", "freezer verb", "free cell verb",
    ),
}


def spoken_forms(category):
    """Las frases con las que se puede decir un tipo (la primera es la normal)."""
    return SPOKEN.get(category, (category,))


def spoken_prefixes():
    """Todas las formas de decir un tipo: {frase: tipo}."""
    prefixes = {}
    for name in CATEGORIES:
        for form in spoken_forms(name) + HEARD_AS.get(name, ()):
            prefixes[form] = name
    return prefixes


def valid_category(text):
    """El tipo en su forma normal, o '' si no es uno de los tipos conocidos."""
    value = " ".join(str(text or "").lower().split())
    return value if value in CATEGORIES else ""


def split_entry(piece):
    """Separa «phrasal verb: pick up» en ('phrasal verb', 'pick up').
    Sin dos puntos devuelve ('', texto). Si lo de antes de los dos puntos no es
    un tipo conocido devuelve (None, texto): la entrada no sirve."""
    piece = " ".join(str(piece).split())
    if ":" not in piece:
        return "", piece
    prefix, _, rest = piece.partition(":")
    category = valid_category(prefix)
    if not category:
        return None, piece
    return category, " ".join(rest.split())


def context_hint(category):
    """El texto del tipo para Gemini, o '' si no hay tipo."""
    return HINTS.get(valid_category(category), "")
