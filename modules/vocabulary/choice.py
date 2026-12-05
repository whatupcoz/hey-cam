"""Elegir entre palabras parecidas (logica pura, sin ventanas).

Cuando el docente pide una palabra y el reconocedor pudo oir otra parecida
("world" / "work"), la pantalla muestra opciones numeradas y el docente elige
con "option two". Aqui se decide si hace falta preguntar y que opciones mostrar.
"""

from dataclasses import dataclass

from core.word_similarity import MAX_CHOICES, choices
from modules.vocabulary.common_words import COMMON_WORDS

DEFAULT_SENSITIVITY = "medium"
SENSITIVITY_LABELS = (
    ("off", "No preguntar nunca"),
    ("low", "Preguntar poco (solo palabras casi iguales)"),
    ("medium", "Normal (recomendado)"),
    ("high", "Preguntar más"),
)
SENSITIVITY_VALUES = tuple(value for value, _ in SENSITIVITY_LABELS)
EXPIRE_SECONDS = 20.0   # sin respuesta, las opciones se cierran solas


def valid_sensitivity(value):
    return value if value in SENSITIVITY_VALUES else DEFAULT_SENSITIVITY


def plan_choices(word, known_words, sensitivity=DEFAULT_SENSITIVITY):
    """Las opciones para confirmar `word`, o [] si no hace falta preguntar.
    La palabra reconocida va primero. `known_words` son las que la app ya sabe
    definir (biblioteca y lista de la clase): pesan mas que las comunes."""
    if sensitivity == "off":
        return []
    known = [w for w in known_words if w]
    options = choices(
        word, known + list(COMMON_WORDS), valid_sensitivity(sensitivity),
        preferred=known,
    )
    return options if len(options) > 1 else []


def describe(options):
    """Texto para el docente: '1 work · 2 world · 3 walk'."""
    return " · ".join(f"{i} {word}" for i, word in enumerate(options, 1))


@dataclass(frozen=True)
class ChoiceState:
    """Las opciones que estan a la vista esperando una respuesta."""

    options: tuple

    def __post_init__(self):
        if not 2 <= len(self.options) <= MAX_CHOICES:
            raise ValueError("Se necesitan entre 2 y 4 opciones.")

    def pick(self, number):
        """La palabra de la opcion `number` (1 a 4), o '' si no existe."""
        if isinstance(number, int) and 1 <= number <= len(self.options):
            return self.options[number - 1]
        return ""
