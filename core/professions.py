"""Carreras y profesiones: de la carrera («system engineering») al título de
quien la ejerce («system engineer») (sin Qt).

La tarjeta de vocabulario muestra una fila «Title:» con ese título. Primero se
busca en la lista de abajo (la que revisó el docente); si no esta y la palabra
se pidio como «profession», se intenta deducir con reglas sencillas por la
terminacion de la ultima palabra («… engineering» -> «… engineer»).
"""

from core.command_processor import clean_vocabulary_word

# (carrera, titulo). Para editar: una linea por carrera, en minusculas.
PROFESSIONS = (
    ("system engineering", "system engineer"),
    ("criminalistic", "criminalist"),
    ("criminalistics", "criminalist"),
    ("psychology", "psychologist"),
    ("physiotherapy", "physiotherapist"),
    ("business administration", "business administrator"),
    ("law", "lawyer"),
    ("public accounting", "public accountant"),
    ("industrial engineering", "industrial engineer"),
    ("computer science", "computer scientist"),
    ("software engineering", "software engineer"),
    ("fashion design", "fashion designer"),
    ("graphic design", "graphic designer"),
    ("game development", "game developer"),
    ("animation", "animator"),
    ("nursing", "nurse"),
    ("data science", "data scientist"),
    ("ai development", "ai developer"),
    ("agronomy", "agronomist"),
    ("renewable energies engineering", "renewable energy engineer"),
    ("digital marketing", "digital marketer"),
    ("content creator", "content creator"),
    ("streamer", "streamer"),
)

_TABLE = dict(PROFESSIONS)

# Terminacion de la ultima palabra -> terminacion del titulo (la mas larga primero)
_ENDINGS = (
    ("engineering", "engineer"),
    ("development", "developer"),
    ("administration", "administrator"),
    ("accounting", "accountant"),
    ("marketing", "marketer"),
    ("design", "designer"),
    ("science", "scientist"),
    ("therapy", "therapist"),
    ("nursing", "nurse"),
    ("ology", "ologist"),
    ("onomy", "onomist"),
    ("ography", "ographer"),
    ("istry", "ist"),
)


def _key(text):
    return clean_vocabulary_word(text)


def _derive(phrase):
    """El titulo deducido por la terminacion, o '' si ninguna regla sirve."""
    head, _, last = phrase.rpartition(" ")
    for ending, replacement in _ENDINGS:
        if last.endswith(ending):
            stem = last[: len(last) - len(ending)]
            title = stem + replacement
            return f"{head} {title}".strip()
    return ""


def profession_title(word, category=""):
    """El titulo de quien ejerce la carrera `word`, o '' si no hay.

    Las carreras de la lista siempre tienen titulo. Las demas solo si se
    pidieron como «profession» (category == "profession")."""
    phrase = _key(word)
    if not phrase:
        return ""
    if phrase in _TABLE:
        return _TABLE[phrase]
    if category == "profession":
        derived = _derive(phrase)
        if derived and derived != phrase:
            return derived
    return ""
