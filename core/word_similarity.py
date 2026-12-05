"""Palabras que se parecen (logica pura, sin ventanas).

El reconocedor de voz solo conoce una lista cerrada de frases y las "pega" a
la mas cercana: si el docente dice "world" y "work" esta en la lista, puede
entender "work". Este modulo propone palabras parecidas por escritura y por
sonido para que la pantalla pida confirmacion SOLO cuando hay riesgo real.

Todo se calcula con texto: no necesita audio ni librerias externas.
"""

# Cuanto se tiene que parecer una palabra para preguntar. Las palabras que la
# app ya sabe definir (biblioteca y lista de la clase) preguntan antes; las
# comunes, que casi nunca estan en la lista de voz, exigen mas parecido porque
# el ingles tiene muchisimas palabras cortas casi iguales.
KNOWN_THRESHOLDS = {"low": 0.80, "medium": 0.60, "high": 0.50}
COMMON_THRESHOLDS = {"low": 1.01, "medium": 0.80, "high": 0.70}  # low: nunca
DEFAULT_SENSITIVITY = "medium"
MAX_CHOICES = 4          # la palabra reconocida + hasta 3 parecidas
PREFERRED_BONUS = 0.05   # entre varias parecidas, las que la app sabe pesan mas
SAME_SOUND = 0.95        # mismo sonido con otra escritura (night / knight)
OTHER_START = 0.8        # otra letra inicial: se confunden menos

# Sustituciones del ingles que cambian la escritura pero no el sonido.
_SOUND_RULES = (
    ("ough", "o"), ("tch", "ch"), ("dge", "j"), ("igh", "i"),
    ("ph", "f"), ("ck", "k"), ("kn", "n"), ("wr", "r"), ("wh", "w"),
    ("gh", ""), ("qu", "kw"), ("x", "ks"), ("c", "k"), ("q", "k"),
    ("z", "s"),
)
_VOWELS = "aeiouy"


def normalize(text):
    """Minusculas, sin signos y con espacios simples."""
    cleaned = "".join(
        ch if ch.isalnum() or ch in " '-" else " " for ch in str(text).lower()
    )
    return " ".join(cleaned.replace("-", " ").replace("'", "").split())


def edit_distance(a, b):
    """Cuantas letras hay que cambiar, quitar o poner para pasar de a a b."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(
                previous[j] + 1,
                current[j - 1] + 1,
                previous[j - 1] + (ca != cb),
            ))
        previous = current
    return previous[-1]


def sound_key(word):
    """Clave aproximada del sonido: letras mudas fuera y vocales seguidas en una."""
    text = normalize(word).replace(" ", "")
    if len(text) > 2 and text.endswith("e") and text[-2] not in _VOWELS:
        text = text[:-1]  # la "e" final casi nunca se pronuncia (write, live)
    for old, new in _SOUND_RULES:
        text = text.replace(old, new)
    key = []
    for ch in text:
        if key and key[-1] == ch:
            continue
        if ch in _VOWELS and key and key[-1] in _VOWELS:
            continue  # varias vocales seguidas cuentan como una (ea, ee, oo)
        key.append(ch)
    return "".join(key)


def _ratio(a, b):
    longest = max(len(a), len(b))
    if longest == 0:
        return 1.0
    return 1.0 - edit_distance(a, b) / longest


def similarity(a, b):
    """0 a 1: que tan parecidas son dos palabras (1 = iguales)."""
    a, b = normalize(a), normalize(b)
    if a == b:
        return 1.0
    key_a, key_b = sound_key(a), sound_key(b)
    if key_a == key_b:
        return SAME_SOUND
    score = max(_ratio(a, b), _ratio(key_a, key_b))
    if a[:1] != b[:1]:
        score *= OTHER_START
    return round(score, 4)


def threshold(sensitivity, known=True):
    table = KNOWN_THRESHOLDS if known else COMMON_THRESHOLDS
    return table.get(sensitivity, table[DEFAULT_SENSITIVITY])


def look_alikes(word, candidates, sensitivity=DEFAULT_SENSITIVITY,
                preferred=(), limit=MAX_CHOICES - 1):
    """Palabras de `candidates` que se confunden con `word`, de la mas
    parecida a la menos. `preferred` = palabras que la app ya sabe definir
    (preguntan con menos parecido). Nunca devuelve la misma palabra ni repetidas."""
    target = normalize(word)
    if not target:
        return []
    favored = {normalize(p) for p in preferred}
    scored = {}
    for candidate in candidates:
        other = normalize(candidate)
        if not other or other == target or other in scored:
            continue
        known = other in favored
        score = similarity(target, other)
        if score >= threshold(sensitivity, known):
            scored[other] = score + (PREFERRED_BONUS if known else 0.0)
    ranked = sorted(scored.items(), key=lambda item: (-item[1], item[0]))
    return [text for text, _ in ranked[:max(0, limit)]]


def needs_confirmation(word, candidates, sensitivity=DEFAULT_SENSITIVITY,
                       preferred=()):
    """True si hay palabras lo bastante parecidas como para preguntar."""
    return bool(look_alikes(word, candidates, sensitivity, preferred, limit=1))


def choices(word, candidates, sensitivity=DEFAULT_SENSITIVITY, preferred=()):
    """Opciones numeradas para la pantalla: la palabra reconocida primero y
    hasta tres parecidas. Con una sola opcion no hace falta confirmar."""
    first = normalize(word)
    if not first:
        return []
    return [first] + look_alikes(word, candidates, sensitivity, preferred)
