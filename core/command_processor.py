import re
from dataclasses import dataclass

from core.quick_help import CLOSE_PHRASE, TOPIC_PHRASES
from core.timer_phrases import duration_phrases
from core.word_categories import spoken_forms


@dataclass(frozen=True)
class Command:
    """Una acción de Hey Cam ya validada."""

    action: str      # por ejemplo "timer.start"
    value: int = 0   # segundos, cantidad o tamaño, cuando la acción lo necesita
    target: int = 0  # número de estudiante (o posición de la etapa), cuando la acción lo necesita
    text: str = ""   # una palabra, cuando la acción lo necesita
    heard: str = ""  # vocabulario: lo que oyó un segundo reconocedor, sin lista
    category: str = ""  # vocabulario: tipo de palabra (phrasal verb, noun...)
    heard_category: str = ""  # vocabulario: tipo de lo que oyó el segundo reconocedor
    options: tuple = ()  # vocabulario: lecturas posibles, como (frase, tipo)


# Frases principales de la lista blanca.
CANONICAL = {
    "start the timer": Command("timer.start"),
    "pause the timer": Command("timer.pause"),
    "resume the timer": Command("timer.resume"),
    "reset the timer": Command("timer.reset"),
    "add one minute": Command("timer.add", 60),
    "add two minutes": Command("timer.add", 120),
    "add five minutes": Command("timer.add", 300),
    "add thirty seconds": Command("timer.add", 30),
    "subtract one minute": Command("timer.subtract", 60),
    "subtract thirty seconds": Command("timer.subtract", 30),
    "set one minute": Command("timer.set", 60),
    "set two minutes": Command("timer.set", 120),
    "set three minutes": Command("timer.set", 180),
    "set five minutes": Command("timer.set", 300),
    "set ten minutes": Command("timer.set", 600),
    "set fifteen minutes": Command("timer.set", 900),
    "set twenty minutes": Command("timer.set", 1200),
    "start a one minute timer": Command("timer.start_with", 60),
    "start a two minute timer": Command("timer.start_with", 120),
    "start a three minute timer": Command("timer.start_with", 180),
    "start a five minute timer": Command("timer.start_with", 300),
    "start a ten minute timer": Command("timer.start_with", 600),
    "show timer": Command("window.show"),
    "hide timer": Command("window.hide"),
    "hide controls": Command("window.compact"),
    "show controls": Command("window.full"),
    "hide class flow": Command("display.hide", text="class_flow"),
    "show class flow": Command("display.show", text="class_flow"),
    "hide vocabulary": Command("display.hide", text="vocabulary"),
    "show vocabulary": Command("display.show", text="vocabulary"),
    "clear the screen": Command("window.clear"),
    "restore the screen": Command("window.restore"),
    "next student": Command("hands.next"),
    "clear hands up": Command("hands.clear"),
    "show hands up": Command("hands.show"),
    "hide hands up": Command("hands.hide"),
    "turn the camera on": Command("hands.camera_on"),
    "turn the camera off": Command("hands.camera_off"),
    "show tracker": Command("tracker.show"),
    "hide tracker": Command("tracker.hide"),
    "display leaderboard": Command("tracker.board_show"),
    "hide leaderboard": Command("tracker.board_hide"),
}

# Ayuda rápida en pantalla: "timer help", "class flow help", ... y "close help".
# Las frases y sus tarjetas viven en core/quick_help.py.
for _phrase, _topic in TOPIC_PHRASES.items():
    CANONICAL[_phrase] = Command("help.show", text=_topic)
CANONICAL[CLOSE_PHRASE] = Command("help.close")

# Versiones cortas: hacen exactamente lo mismo que la frase principal.
ALIASES = {
    "start timer": "start the timer",
    "pause timer": "pause the timer",
    "resume timer": "resume the timer",
    "reset timer": "reset the timer",
    "leaderboard on": "display leaderboard",
    "leaderboard off": "hide leaderboard",
    "hide tickets": "hide tracker",
    "show tickets": "show tracker",
    "clear the queue": "clear hands up",
}

# Lista blanca fija: frases principales y sus versiones cortas.
COMMANDS = {
    **CANONICAL,
    **{alias: CANONICAL[target] for alias, target in ALIASES.items()},
}

# Muchas más duraciones del timer (segundos, minutos, combinaciones), generadas
# en core/timer_phrases.py. Las de arriba se quedan tal cual.
DURATION_COMMANDS = {
    phrase: Command(action, seconds)
    for phrase, (action, seconds) in duration_phrases().items()
    if phrase not in COMMANDS
}

# ---------- comandos del seguimiento (dependen de los estudiantes) ----------

NUMBER_WORDS = [
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "twenty",
]
MAX_VOICE_NUMBER = len(NUMBER_WORDS)  # por voz solo se puede nombrar del 1 al 20
MAX_TICKETS = 10

GROUP_SIZES = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}

_tracker_commands = {}

# Mismo orden que los colores de los equipos en interface/groups_display.py
TEAM_COLOR_NAMES = [
    "blue", "green", "orange", "purple", "red",
    "yellow", "turquoise", "pink", "gray",
]


def group_commands():
    """Frases para crear y manejar los grupos."""
    commands = {}
    for word, size in GROUP_SIZES.items():
        commands[f"create groups of {word}"] = Command("groups.create", size)
    commands["make pairs"] = Command("groups.create", 2)
    commands["reshuffle the groups"] = Command("groups.reshuffle")
    commands["confirm the groups"] = Command("groups.confirm")
    commands["display groups"] = Command("groups.show")
    commands["show me the groups again"] = Command("groups.show")
    commands["hide groups"] = Command("groups.hide")
    # Ver un solo equipo: el valor es la posición del color (0 = blue)
    for position, color in enumerate(TEAM_COLOR_NAMES):
        commands[f"show me {color} team"] = Command("groups.team", position)
        commands[f"display {color} team"] = Command("groups.team", position)
    return commands


# Los grupos se manejan por voz aunque el seguimiento no esté abierto
_GROUP_COMMANDS = group_commands()


def tracker_commands(numbers):
    """Frases de tickets y congelamientos para los estudiantes dados.

    Solo se incluyen los números que se pueden decir (1 a 20). Si no hay
    ninguno, no hay frases.
    """
    commands = {}
    for number in numbers:
        if not 1 <= number <= MAX_VOICE_NUMBER:
            continue
        word = NUMBER_WORDS[number - 1]
        commands[f"freeze number {word}"] = Command("tracker.freeze", 1, number)
        commands[f"unfreeze number {word}"] = Command("tracker.unfreeze", 1, number)
        for amount in range(1, MAX_TICKETS + 1):
            noun = "ticket" if amount == 1 else "tickets"
            command = Command("tracker.tickets", amount, number)
            short = f"{NUMBER_WORDS[amount - 1]} {noun} to number {word}"
            commands[short] = command           # «three tickets to number seven»
            commands[f"give {short}"] = command  # y la forma de siempre
    if commands:
        commands["undo"] = Command("tracker.undo")
    return commands


def set_tracker_students(numbers):
    """Se llama cuando el seguimiento está abierto (con los números de sus
    estudiantes) o se cierra (con una lista vacía)."""
    global _tracker_commands
    _tracker_commands = tracker_commands(list(numbers))


# ---------- comandos del vocabulario (dependen de las palabras) ----------

MAX_VOCABULARY_WORDS = 300  # tope para que la lista de voz no crezca sin control
VOCABULARY_WORD = re.compile(r"[a-z][a-z' -]{0,39}")

VOCABULARY_CONTROLS = {
    "next word": Command("vocabulary.next"),
    "previous word": Command("vocabulary.previous"),
    "pause vocabulary": Command("vocabulary.pause"),
    "resume vocabulary": Command("vocabulary.resume"),
    "hide definitions": Command("vocabulary.compact"),
    "show definitions": Command("vocabulary.full"),
    "repeat the example": Command("vocabulary.repeat"),
    "change image": Command("vocabulary.change_image"),
    "remove word": Command("vocabulary.remove"),
    "show the word list": Command("vocabulary.list_show"),
    "hide the word list": Command("vocabulary.list_hide"),
}

_vocabulary_commands = {}


def clean_vocabulary_word(text):
    """La palabra lista para la lista de voz (minúsculas, sin espacios de más,
    solo letras, apóstrofes, guiones y espacios), o '' si no sirve."""
    word = " ".join(str(text).lower().split())
    return word if VOCABULARY_WORD.fullmatch(word) else ""


def vocabulary_commands(words, categories=None):
    """Frases de vocabulario para las palabras dadas. Si no hay ninguna
    palabra, no hay frases."""
    clean = []
    for word in words:
        cleaned = clean_vocabulary_word(word)
        if cleaned and cleaned not in clean:
            clean.append(cleaned)
        if len(clean) >= MAX_VOCABULARY_WORDS:
            break
    if not clean:
        return {}

    commands = dict(VOCABULARY_CONTROLS)
    for word in clean:
        category = (categories or {}).get(word, "")
        command = Command("vocabulary.show", text=word, category=category)
        commands[f"what's the meaning of {word}"] = command
        commands[f"what is the meaning of {word}"] = command
        commands[f"what does {word} mean"] = command
        commands[f"define {word}"] = command
        if category:
            # «phrasal verb pick up»: el tipo delante de la palabra
            for spoken in spoken_forms(category):
                commands[f"{spoken} {word}"] = command
    return commands


_vocabulary_words = []
_vocabulary_categories = {}


def _rebuild_vocabulary():
    global _vocabulary_commands
    _vocabulary_commands = vocabulary_commands(
        _vocabulary_words, _vocabulary_categories
    )


def set_vocabulary_words(words):
    """Se llama con las palabras que se pueden pedir por voz (las de la
    biblioteca y las de la lista de la clase). Sin palabras, no hay frases."""
    global _vocabulary_words
    _vocabulary_words = list(words)
    _rebuild_vocabulary()


def set_vocabulary_categories(categories):
    """El tipo de cada palabra que lo tiene ({palabra: tipo}). Con él se puede
    pedir «phrasal verb pick up»."""
    global _vocabulary_categories
    _vocabulary_categories = dict(categories)
    _rebuild_vocabulary()


# ---------- elegir entre palabras parecidas (solo mientras hay opciones) ----------

CHOICE_NUMBERS = ("one", "two", "three", "four")
CHOICE_CANCEL = "cancel options"
_choice_commands = {}


def choice_commands(count):
    """'option one' ... hasta `count` opciones, y 'cancel options'."""
    count = max(0, min(int(count), len(CHOICE_NUMBERS)))
    if count == 0:
        return {}
    commands = {
        f"option {CHOICE_NUMBERS[i]}": Command("vocabulary.choose", target=i + 1)
        for i in range(count)
    }
    commands[CHOICE_CANCEL] = Command("vocabulary.cancel_choice")
    return commands


def set_choice_count(count):
    """Con opciones a la vista (2 a 4) se pueden decir 'option one'...; con 0
    esas frases dejan de existir."""
    global _choice_commands
    _choice_commands = choice_commands(count)


def choice_open():
    """True mientras hay opciones a la vista esperando una respuesta."""
    return bool(_choice_commands)


def choice_grammar():
    """Frases de la escucha de seguimiento: solo las opciones, 'cancel options'
    y [unk]. Una lista tan pequeña se reconoce mucho mejor."""
    return list(_choice_commands) + ["[unk]"]


# ---------- comandos de Class Flow (dependen de las etapas) ----------

# Siempre disponible: es la forma de empezar la clase por voz.
CLASSFLOW_START = {"start class": Command("classflow.start")}

# Solo mientras la clase está en marcha.
CLASSFLOW_CONTROLS = {
    "pause class": Command("classflow.pause"),
    "resume class": Command("classflow.resume"),
}

_classflow_commands = {}


def spoken_stage_name(name):
    """El nombre de una etapa tal como se DICE en voz alta ('Warm-up' ->
    'warm up'), o '' si no se puede decir (números, símbolos, vacío)."""
    text = " ".join(re.sub(r"[-_]+", " ", str(name).lower()).split())
    return text if VOCABULARY_WORD.fullmatch(text) else ""


def classflow_commands(stage_names):
    """Frases de Class Flow para una clase en marcha: pausar, reanudar y
    'i'm in <etapa>' por cada etapa que se pueda decir. En la frase, el
    target es la posición de la etapa y el text es su nombre hablado."""
    commands = dict(CLASSFLOW_CONTROLS)
    for index, name in enumerate(stage_names):
        spoken = spoken_stage_name(name)
        phrase = f"i'm in {spoken}"
        if spoken and phrase not in commands:
            commands[phrase] = Command("classflow.stage", target=index, text=spoken)
    return commands


def set_classflow_stages(stage_names):
    """Se llama al empezar la clase (con los nombres de sus etapas) y con
    None cuando termina. Sin clase en marcha solo existe 'start class'."""
    global _classflow_commands
    if stage_names is None:
        _classflow_commands = {}
    else:
        _classflow_commands = classflow_commands(list(stage_names))


# ---------- comandos del Reward time ----------

# Siempre disponible: es la forma de empezar el Reward time por voz.
REWARD_START = {"reward time": Command("reward.start")}

# Solo mientras el Reward time esta en pantalla.
REWARD_CONTROLS = {
    "reveal the winner": Command("reward.draw"),
    "pass prize": Command("reward.pass"),
    "confirm prize": Command("reward.confirm"),
    "close reward time": Command("reward.close"),
}

_reward_commands = {}


def reward_commands(numbers):
    """Frases del Reward time en marcha: sortear, pasar, confirmar, cerrar y
    'remove student <numero>' por cada estudiante que puede ganar (se nombran
    por numero, del 1 al 20, como en el seguimiento)."""
    commands = dict(REWARD_CONTROLS)
    for number in numbers:
        if 1 <= number <= MAX_VOICE_NUMBER:
            word = NUMBER_WORDS[number - 1]
            commands[f"remove student {word}"] = Command(
                "reward.remove", target=number
            )
    return commands


def set_reward_students(numbers):
    """Se llama al empezar el Reward time (con los numeros de quienes pueden
    ganar) y con None cuando termina. Sin Reward time solo existe 'reward time'."""
    global _reward_commands
    _reward_commands = {} if numbers is None else reward_commands(list(numbers))


# ---------- reconocimiento ----------


def normalize(text):
    """Minúsculas y espacios simples, para comparar sin diferencias tontas."""
    return " ".join(text.lower().split())


def parse_command(text):
    """Devuelve el Command si el texto coincide EXACTAMENTE con la lista
    blanca. En cualquier otro caso (vacío, [unk], fragmentos) devuelve None.
    """
    phrase = normalize(text)
    command = COMMANDS.get(phrase)
    if command is not None:
        return command
    command = DURATION_COMMANDS.get(phrase)
    if command is not None:
        return command
    command = CLASSFLOW_START.get(phrase)
    if command is not None:
        return command
    command = _GROUP_COMMANDS.get(phrase)
    if command is not None:
        return command
    command = _classflow_commands.get(phrase)
    if command is not None:
        return command
    command = REWARD_START.get(phrase)
    if command is not None:
        return command
    command = _reward_commands.get(phrase)
    if command is not None:
        return command
    command = _tracker_commands.get(phrase)
    if command is not None:
        return command
    command = _choice_commands.get(phrase)
    if command is not None:
        return command
    return _vocabulary_commands.get(phrase)


def vosk_grammar():
    """Frases que se le entregan a Vosk, más [unk] para 'no es un comando'."""
    return (
        list(COMMANDS)
        + list(DURATION_COMMANDS)
        + list(CLASSFLOW_START)
        + list(_GROUP_COMMANDS)
        + list(_classflow_commands)
        + list(REWARD_START)
        + list(_reward_commands)
        + list(_tracker_commands)
        + list(_vocabulary_commands)
        + list(_choice_commands)
        + ["[unk]"]
    )


# ---------- lista de ayuda ----------

# Grupos para la lista de ayuda que se muestra en pantalla
HELP_GROUPS = [
    (
        "Control del timer",
        ("timer.start", "timer.pause", "timer.resume", "timer.reset"),
    ),
    ("Iniciar con una duración", ("timer.start_with",)),
    ("Sumar o restar tiempo", ("timer.add", "timer.subtract")),
    (
        "Fijar la duración (puedes decir cualquier duración: set twenty seconds, "
        "set forty five seconds, set one minute thirty seconds, "
        "set two and a half minutes, set ninety minutes; igual con add, "
        "subtract y start a ten second timer)",
        ("timer.set",),
    ),
    (
        "Mostrar u ocultar la ventana (y cada pieza por separado: "
        "hide class flow, hide vocabulary, hide tickets, hide groups, "
        "hide leaderboard; igual con show)",
        (
            "window.show", "window.hide", "window.compact", "window.full",
            "display.hide", "display.show",
        ),
    ),
    (
        "Despejar la pantalla de los estudiantes (el timer en marcha se queda)",
        ("window.clear", "window.restore"),
    ),
    (
        "Hands Up (quién levantó la mano): atender al primero, vaciar la cola, "
        "abrir o cerrar la lista completa, encender o apagar la cámara",
        ("hands.next", "hands.clear", "hands.show", "hands.hide",
         "hands.camera_on", "hands.camera_off"),
    ),
    (
        "Ayuda rápida en pantalla (una tarjeta de 10 segundos con las frases "
        "más útiles de esa función; «close help» la cierra antes)",
        ("help.show", "help.close"),
    ),
    (
        "Seguimiento: abrir y mostrar el marcador",
        (
            "tracker.show",
            "tracker.hide",
            "tracker.board_show",
            "tracker.board_hide",
        ),
    ),
]

# Frases que solo existen con el seguimiento abierto (se muestran como ejemplo)
TRACKER_HELP_PATTERNS = [
    "three tickets to number seven  /  give three tickets to number seven  (de 1 a 10 tickets; estudiantes 1 a 20)",
    "freeze number seven   /   unfreeze number seven",
    "undo  (deshace la última acción)",
]

# Frases de Smart Grouping: siempre disponibles, con o sin el seguimiento
GROUP_HELP_PATTERNS = [
    "create groups of three  (de dos a seis; o: make pairs)",
    "reshuffle the groups   /   confirm the groups",
    "display groups (o: show me the groups again)   /   hide groups",
    "show me yellow team  (o: display yellow team; con los nueve colores)",
]

# Frases que solo existen si hay palabras de vocabulario (se muestran como ejemplo)
VOCABULARY_HELP_PATTERNS = [
    "what's the meaning of harbor  (o: what is the meaning of harbor, "
    "what does harbor mean, define harbor)",
    "con palabras que NO están en la lista solo vale «what's the meaning of …» "
    "(se entienden algo peor)",
    "con el tipo delante: phrasal verb pick up  /  compound noun ice cream  /  "
    "adjective crowded  (tipos: noun, verb, adjective, adverb, phrasal verb, "
    "compound noun, expression, profession; en la lista de la clase se "
    "escribe «phrasal verb: pick up»)",
    "carreras: profession software engineering  (o: career …); la tarjeta "
    "muestra también el título: software engineer",
    "frases nuevas (que no están en la lista): di el tipo y la frase, de hasta "
    "4 palabras: phrasal verb come over  /  adjective crowded  (si hay duda "
    "aparecen opciones)",
    "next word   /   previous word",
    "pause vocabulary   /   resume vocabulary",
    "hide definitions   /   show definitions",
    "repeat the example",
    "change image   /   remove word",
    "show the word list   /   hide the word list  (todas las palabras de hoy, "
    "para repasar al final)",
    "si la palabra se parece a otra aparecen opciones numeradas: "
    "option one … option four   /   cancel options",
]

# Frases de Class Flow (se muestran como ejemplo)
CLASSFLOW_HELP_PATTERNS = [
    "start class  (abre la preparación de la clase)",
    "pause class   /   resume class  (con la clase en marcha)",
    "i'm in analysis  (con el nombre de cada etapa de tu plan; "
    "«Warm-up» se dice «warm up»)",
]


# Frases del Reward time (se muestran como ejemplo)
REWARD_HELP_PATTERNS = [
    "reward time  (al final de la clase; solo si toca y ya elegiste el premio "
    "en Rewards)",
    "remove student four  (saca del sorteo a quien no quiere el premio)",
    "reveal the winner  (sortea entre los que quedan)",
    "pass prize  (el ganador no lo quiere: se sortea de nuevo, sin costo)",
    "confirm prize  (entregado: se descuentan los tickets al ganador)",
    "close reward time  (sin entregar; el premio queda para otra vez)",
]


def command_help():
    """Lista de (título, [textos]) para mostrar al profesor.

    Se arma a partir de CANONICAL y ALIASES, así que la ayuda nunca se
    desactualiza. Cada versión corta se muestra junto a su frase principal.
    """
    aliases_of = {}
    for alias, target in ALIASES.items():
        aliases_of.setdefault(target, []).append(alias)

    def label(phrase):
        short = aliases_of.get(phrase)
        return f"{phrase} (o: {', '.join(short)})" if short else phrase

    grouped = set()
    groups = []
    for title, actions in HELP_GROUPS:
        phrases = [p for p, c in CANONICAL.items() if c.action in actions]
        grouped.update(phrases)
        if phrases:
            groups.append((title, [label(p) for p in phrases]))

    others = [label(p) for p in CANONICAL if p not in grouped]
    if others:
        groups.append(("Otros", others))

    groups.append(("Smart Grouping", list(GROUP_HELP_PATTERNS)))
    groups.append(("Con el seguimiento abierto", list(TRACKER_HELP_PATTERNS)))
    groups.append(
        ("Vocabulario (palabras de la biblioteca o de la clase)",
         list(VOCABULARY_HELP_PATTERNS))
    )
    groups.append(("Class Flow", list(CLASSFLOW_HELP_PATTERNS)))
    groups.append(("Reward time", list(REWARD_HELP_PATTERNS)))
    return groups
