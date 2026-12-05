import re

from core.command_processor import Command, clean_vocabulary_word

# Solo estas dos formas valen para palabras fuera de la lista: la frase larga
# da contexto y fue la que mejor se reconoció
FRAME = re.compile(r"(?:what's|what is) the meaning of (.+)")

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


def extract_open_word(text):
    """La palabra que se pidió en «what's the meaning of X» (o «what is the
    meaning of X»), o '' si el texto no tiene esa forma, trae más de una
    palabra, o la palabra es de relleno o no sirve."""
    match = FRAME.fullmatch(" ".join(str(text).lower().split()))
    if match is None:
        return ""
    parts = match.group(1).split()
    if len(parts) != 1:
        return ""
    word = clean_vocabulary_word(parts[0])
    if len(word) < 2 or word in STOP_WORDS:
        return ""
    return word


# Las cuatro formas de pedir una palabra; sirven para comprobar lo que oyó el
# reconocedor sin lista (no para crear comandos: eso lo hace FRAME)
HEARD_FRAMES = (
    re.compile(r"(?:what's|what is) the meaning of (.+)"),
    re.compile(r"what does (.+) mean"),
    re.compile(r"define (.+)"),
)


def extract_heard_word(text):
    """La palabra (una sola) que dice un texto en cualquiera de las formas de
    pedirla, o '' si no tiene esa forma o la palabra no sirve."""
    phrase = " ".join(str(text).lower().split())
    for frame in HEARD_FRAMES:
        match = frame.fullmatch(phrase)
        if match is None:
            continue
        parts = match.group(1).split()
        if len(parts) != 1:
            return ""
        word = clean_vocabulary_word(parts[0])
        if len(word) < 2 or word in STOP_WORDS:
            return ""
        return word
    return ""


def open_word_command(word):
    """El comando para mostrar una palabra que no estaba en la lista."""
    return Command("vocabulary.show", text=word)
