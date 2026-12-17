import re

from core.command_processor import Command, clean_vocabulary_word
from core.phrasal_split import split_phrasal
from core.word_categories import spoken_prefixes

# Las tres formas de pedir una palabra que no esta en la lista. La frase larga
# («what's the meaning of») da contexto y fue la que mejor se reconocio, pero
# el reconocedor sin lista tambien oye bien las otras dos.
FRAME = re.compile(r"(?:what's|what is) the meaning of (.+)")
OPEN_FRAMES = (
    FRAME,
    re.compile(r"what does (.+) mean"),
    re.compile(r"define (.+)"),
)

# Palabras de relleno que se dicen al señalar algo ("what's the meaning of this")
STOP_WORDS = frozenset(
    {
        "this", "that", "these", "those", "it", "its", "the", "a", "an",
        "word", "words", "here", "there", "he", "she", "they", "we", "you",
        "i", "me", "us", "him", "her", "them", "my", "your", "our", "his",
        "their", "what", "who", "which", "how", "why", "when", "where",
        "is", "are", "was", "be", "to", "of", "in", "on", "at", "and", "or",
        "but", "so", "yes", "no", "not", "one", "all",
    }
)

# Relleno que el reconocedor cuela AL PRINCIPIO de lo que se pidio («compound
# now and bus stop» -> «bus stop»): se descarta antes de mirar la palabra
LEADING_FILLER = frozenset(
    {"and", "a", "an", "the", "of", "on", "you", "uh", "um", "oh"}
)

# Cortesias al FINAL de lo que se pidio («umbrella please» -> «umbrella»)
TRAILING_FILLER = frozenset({"please", "again", "now", "too"})

MAX_OPEN_WORDS = 3     # palabras de una palabra nueva sin tipo («mother in law»)


def _strip_leading_filler(parts):
    parts = list(parts)
    while parts and parts[0] in LEADING_FILLER:
        parts.pop(0)
    return parts


def _open_phrase(parts):
    """La palabra o frase (1 a MAX_OPEN_WORDS palabras) que piden estas
    palabras, o '' si no sirve."""
    parts = _strip_leading_filler(parts)
    while parts and parts[-1] in TRAILING_FILLER:
        parts.pop()
    if not 1 <= len(parts) <= MAX_OPEN_WORDS:
        return ""
    if parts[0] in STOP_WORDS or parts[-1] in STOP_WORDS:
        return ""
    phrase = clean_vocabulary_word(" ".join(parts))
    return phrase if len(phrase) >= 2 else ""


def extract_open_word(text):
    """La palabra o frase (hasta 3 palabras) que se pidio con «what's the
    meaning of X», «what does X mean» o «define X», o '' si el texto no tiene
    esa forma o lo pedido es de relleno o no sirve."""
    phrase = " ".join(str(text).lower().split())
    for frame in OPEN_FRAMES:
        match = frame.fullmatch(phrase)
        if match is not None:
            return _open_phrase(match.group(1).split())
    return ""


# Se conserva por compatibilidad: ahora las tres formas valen igual
HEARD_FRAMES = OPEN_FRAMES
extract_heard_word = extract_open_word


MAX_PHRASE_WORDS = 4   # palabras de una frase nueva con tipo («get on with»)
MAX_OPTIONS = 4        # lecturas distintas que se ofrecen
_PREFIXES = sorted(spoken_prefixes().items(), key=lambda item: -len(item[0]))


def parse_phrase(text, loose=False):
    """(frase, tipo) de lo que se oyó, o None si no pide una palabra.

    Dos formas: el tipo delante («phrasal verb come over», 1 a 4 palabras) o
    una de las tres frases de pedir una palabra («what's the meaning of X»,
    «what does X mean», «define X»; hasta 3 palabras, sin tipo). `loose` se
    conserva por compatibilidad y ya no cambia nada. El relleno que el
    reconocedor cuela al principio («the», «and») se descarta."""
    tokens = _strip_leading_filler(" ".join(str(text).lower().split()).split())
    phrase = " ".join(tokens)
    for form, category in _PREFIXES:
        if phrase.startswith(form + " "):
            parts = _strip_leading_filler(phrase[len(form) + 1:].split())
            if not 1 <= len(parts) <= MAX_PHRASE_WORDS:
                return None
            if len(parts) == 1 and parts[0] in STOP_WORDS:
                return None
            cleaned = clean_vocabulary_word(" ".join(parts))
            if len(cleaned) < 2:
                return None
            if category == "phrasal verb":
                cleaned = split_phrasal(cleaned)   # «workout» -> «work out»
            return cleaned, category
    word = extract_open_word(phrase)
    return (word, "") if word else None


def phrase_options(texts):
    """Las frases distintas (hasta MAX_OPTIONS) que dicen las lecturas del
    reconocedor, en su orden: [(frase, tipo), ...]."""
    options = []
    for text in texts:
        parsed = parse_phrase(text)
        if parsed is not None and all(parsed[0] != found for found, _ in options):
            options.append(parsed)
        if len(options) >= MAX_OPTIONS:
            break
    return options


def open_word_command(word):
    """El comando para mostrar una palabra que no estaba en la lista."""
    return Command("vocabulary.show", text=word)
