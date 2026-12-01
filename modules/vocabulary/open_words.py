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


def open_word_command(word):
    """El comando para mostrar una palabra que no estaba en la lista."""
    return Command("vocabulary.show", text=word)