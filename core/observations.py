"""Observaciones del docente: codigos, modificadores y objetivos por clase.

Logica pura, sin pantalla ni base de datos. Sigue el sistema de notas de la
sesion "Notes that matter", simplificado: un codigo (P, PR, SP...) mas uno
de cuatro modificadores (Bien, A mejorar, A veces, Observar mas) y un
detalle opcional.

- Los codigos generales valen en todas las clases.
- Los objetivos son de cada grupo y de cada clase del curso (1 a 18), hasta
  MAX_OBJECTIVES por clase. Ejemplo: PAST = past verbs.
- Un objetivo puede llevar un aspecto (un codigo general): PAST > PR-
  significa "pronunciacion de los verbos en pasado, a mejorar".
- Mejorando / empeorando no se marcan a mano: se calcularan comparando
  las notas de varias clases.
- Lo observado se guarda tal cual; los resumenes solo cuentan. Nada de aqui
  saca conclusiones sobre un estudiante.
- Algunas notas son solo para el docente (modificador "?" y codigo AI):
  is_private() lo dice, para que nunca lleguen a un reporte de estudiantes.
"""

from dataclasses import dataclass

from core.course import clamp_lesson

MAX_OBJECTIVES = 3
MAX_CODE_LENGTH = 6
MAX_LABEL_LENGTH = 40
MAX_DETAIL_LENGTH = 120

# Codigos generales (fijos en la version minima; editables despues)
GENERAL_CODES = {
    "P": "Participation",
    "PR": "Pronunciation",
    "GR": "Grammar",
    "SP": "Uses Spanish",
    "AQ": "Asks questions",
    "FLP": "Flipped learning",
    "PL": "Platform work",
    "AP": "Action plan",
    "AI": "Too advanced / seems read",
}

# Modificadores: clave que se guarda en la base -> simbolo que se muestra
MODIFIERS = {
    "plus": "+",
    "minus": "\u2013",   # guion largo
    "mixed": "~",
    "unclear": "?",
}

# Lo que significa cada modificador, para el docente (pantallas en espanol)
MODIFIER_LABELS = {
    "plus": "Bien",
    "minus": "A mejorar",
    "mixed": "A veces",
    "unclear": "Observar más",
}

PRIVATE_CODES = frozenset({"AI"})
PRIVATE_MODIFIERS = frozenset({"unclear"})


class ObservationError(ValueError):
    """Dato de observacion no valido, con un mensaje legible."""


@dataclass(frozen=True)
class Objective:
    code: str
    label: str


@dataclass(frozen=True)
class Observation:
    number: int           # numero del estudiante
    code: str             # codigo general u objetivo
    modifier: str         # clave de MODIFIERS
    lesson: int           # clase del curso, 1 a 18
    stage: str | None     # etapa de Class Flow, o None
    aspect: str = ""      # codigo general que acompana a un objetivo
    detail: str = ""      # ejemplo concreto, opcional
    created_at: str = ""


# ---------- limpieza ----------

def clean_code(text):
    """Codigo en mayusculas, solo letras y numeros (PAST, PR, BE2)."""
    code = "".join(ch for ch in str(text).upper() if ch.isalnum())
    if not code:
        raise ObservationError("El codigo no puede estar vacio.")
    if len(code) > MAX_CODE_LENGTH:
        raise ObservationError(
            f"Un codigo puede tener hasta {MAX_CODE_LENGTH} letras."
        )
    return code


def clean_label(text):
    return " ".join(str(text).split())[:MAX_LABEL_LENGTH]


def clean_detail(text):
    if text is None:
        return ""
    return " ".join(str(text).split())[:MAX_DETAIL_LENGTH]


def clean_modifier(key):
    key = str(key).strip().lower()
    if key not in MODIFIERS:
        raise ObservationError("Modificador desconocido.")
    return key


def clean_objectives(items):
    """Objetivos de una clase a partir de pares (codigo, descripcion).

    Ignora filas vacias y codigos repetidos. Un objetivo no puede usar el
    nombre de un codigo general. Maximo MAX_OBJECTIVES.
    """
    objectives = []
    seen = set()
    for code, label in items:
        if not str(code).strip() and not str(label).strip():
            continue
        code = clean_code(code)
        if code in GENERAL_CODES:
            raise ObservationError(f"{code} ya es un codigo general; usa otro.")
        if code in seen:
            continue
        seen.add(code)
        objectives.append(Objective(code, clean_label(label) or code))
    if len(objectives) > MAX_OBJECTIVES:
        raise ObservationError(
            f"Una clase puede tener hasta {MAX_OBJECTIVES} objetivos."
        )
    return objectives


# ---------- notas ----------

def check_note(code, modifier, objectives=(), aspect=""):
    """Valida una nota y devuelve (codigo, modificador, aspecto) limpios."""
    code = clean_code(code)
    modifier = clean_modifier(modifier)
    objective_codes = {o.code for o in objectives}
    if code not in objective_codes and code not in GENERAL_CODES:
        raise ObservationError(f"El codigo {code} no existe en esta clase.")
    aspect = clean_code(aspect) if aspect else ""
    if aspect:
        if code not in objective_codes:
            raise ObservationError(
                "Solo un objetivo puede llevar un aspecto (por ejemplo PAST > PR)."
            )
        if aspect not in GENERAL_CODES:
            raise ObservationError(f"El aspecto {aspect} debe ser un codigo general.")
    return code, modifier, aspect


def new_observation(number, code, modifier, lesson, stage=None, detail="",
                    objectives=(), aspect="", created_at=""):
    """Crea una Observation valida o lanza ObservationError."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        raise ObservationError("Numero de estudiante no valido.") from None
    if number < 1:
        raise ObservationError("Numero de estudiante no valido.")
    code, modifier, aspect = check_note(code, modifier, objectives, aspect)
    return Observation(
        number=number,
        code=code,
        modifier=modifier,
        lesson=clamp_lesson(lesson),
        stage=stage or None,
        aspect=aspect,
        detail=clean_detail(detail),
        created_at=created_at,
    )


def stage_for(started, finished, index, stage_names):
    """Etapa de Class Flow para una nota nueva, o None.

    Sin clase iniciada o con la clase terminada no hay etapa (no se inventa
    "Objectives" solo porque el indice sea 0).
    """
    if not started or finished:
        return None
    if 0 <= index < len(stage_names):
        return stage_names[index]
    return None


def is_private(observation):
    """True si la nota es solo para el docente."""
    return (
        observation.modifier in PRIVATE_MODIFIERS
        or observation.code in PRIVATE_CODES
        or observation.aspect in PRIVATE_CODES
    )


def note_text(observation):
    """Texto corto de la nota: 'PR\u2013', 'PAST > PR\u2013', 'P+'."""
    symbol = MODIFIERS[observation.modifier]
    if observation.aspect:
        return f"{observation.code} > {observation.aspect}{symbol}"
    return f"{observation.code}{symbol}"


# ---------- resumenes ----------

def counts(observations):
    """{(numero, codigo, aspecto, modificador): veces}."""
    tally = {}
    for o in observations:
        key = (o.number, o.code, o.aspect, o.modifier)
        tally[key] = tally.get(key, 0) + 1
    return tally


def objective_summary(observations, objectives, numbers):
    """Por cada objetivo: que estudiantes quedaron en cada modificador y a
    quienes no se observo.

    `observations` debe venir en el orden en que se tomaron: si un estudiante
    tiene varias notas del mismo objetivo, cuenta la ultima (la mas reciente
    dice mejor como va). `numbers` son los estudiantes presentes.
    """
    present = set(numbers)
    summary = {}
    for objective in objectives:
        latest = {}
        for o in observations:
            if o.code == objective.code and o.number in present:
                latest[o.number] = o.modifier
        groups = {key: [] for key in MODIFIERS}
        for number in sorted(latest):
            groups[latest[number]].append(number)
        groups["not_observed"] = sorted(n for n in present if n not in latest)
        summary[objective.code] = groups
    return summary