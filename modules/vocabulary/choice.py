"""Elegir entre palabras parecidas (logica pura, sin ventanas).

Cuando el docente pide una palabra y el reconocedor pudo oir otra parecida
("world" / "work"), la pantalla muestra opciones numeradas y el docente elige
con "option two". Aqui se decide si hace falta preguntar y que opciones mostrar.
"""

from dataclasses import dataclass

from core.word_similarity import MAX_CHOICES, SAME_SOUND, choices, normalize, similarity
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


def homophones(word, known_words, include_common=True):
    """Palabras que suenan igual o casi igual que `word` (week / weak): ningun
    reconocedor puede distinguirlas por el audio, asi que solo el docente puede
    decir cual quiso. Las que la app ya sabe definir van primero."""
    first = normalize(word)
    known = [normalize(w) for w in known_words if w]
    candidates = known + (list(COMMON_WORDS) if include_common else [])
    found = []
    for candidate in candidates:
        other = normalize(candidate)
        if (
            other and other != first and other not in found
            and similarity(first, other) >= SAME_SOUND
        ):
            found.append(other)
    found.sort(key=lambda w: (w not in known, w))
    return found


FILL_MINIMUM = 0.6   # parecido minimo para completar las opciones de una tarjeta


def fill_options(options, word, known_words, minimum=FILL_MINIMUM):
    """Completa las opciones (hasta 4) con las palabras mas parecidas a `word`.
    Si ya se va a mostrar una tarjeta, conviene ofrecer tambien las cercanas:
    asi es mas probable que la palabra que el docente dijo de verdad este ahi
    (week / weak / wake)."""
    first = normalize(word)
    known = {normalize(w) for w in known_words if w}
    taken = set(options)
    scored = []
    for candidate in dict.fromkeys(list(known) + list(COMMON_WORDS)):
        other = normalize(candidate)
        if not other or other == first or other in taken:
            continue
        score = similarity(first, other)
        if score >= minimum:
            scored.append((-(score + (0.05 if other in known else 0.0)), other))
    scored.sort()
    return (list(options) + [other for _, other in scored])[:MAX_CHOICES]


def plan_choices(word, known_words, sensitivity=DEFAULT_SENSITIVITY, heard=""):
    """Las opciones para confirmar `word`, o [] si no hace falta preguntar.
    La palabra reconocida va primero. `known_words` son las que la app ya sabe
    definir (biblioteca y lista de la clase): pesan mas que las comunes.

    `heard` es lo que oyo un segundo reconocedor sin lista ("wake" cuando la
    lista cerrada entendio "work"). Si difiere, es una duda real: se pregunta
    siempre, con esa palabra de segunda opcion. Si coincide, el audio no da
    motivo para dudar y solo se pregunta con la sensibilidad mas alta."""
    if sensitivity == "off":
        return []
    sensitivity = valid_sensitivity(sensitivity)
    known = [w for w in known_words if w]
    first = normalize(word)
    second = normalize(heard)
    similar = choices(
        word, known + list(COMMON_WORDS), sensitivity, preferred=known,
    )
    if second and second != first:
        options = [first, second] + [w for w in similar[1:] if w != second]
        return fill_options(options, word, known)
    if second and sensitivity != "high":
        # Los dos reconocedores oyeron lo mismo: solo se pregunta si hay una
        # palabra que suena igual (week / weak), porque el audio no la distingue
        same_sound = homophones(word, known, include_common=sensitivity != "low")
        if not same_sound:
            return []
        return fill_options([first] + same_sound, word, known)
    return similar if len(similar) > 1 else []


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
