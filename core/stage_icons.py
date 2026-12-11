"""El icono de cada etapa de la clase, segun su nombre. Una etapa con un
nombre propio (que el profesor escribio) usa el icono generico."""

DEFAULT_ICON = "layers"

# fragmento del nombre (en minusculas) -> icono; gana el primero que coincide
_ICONS = (
    ("objective", "target"),
    ("warm", "rocket"),
    ("exposure", "play"),
    ("analysis", "chart-column"),
    ("controlled", "dumbbell"),
    ("free", "users"),
    ("assessment", "flag"),
)


def stage_icon(name):
    text = str(name).lower()
    for fragment, icon in _ICONS:
        if fragment in text:
            return icon
    return DEFAULT_ICON


def difference_text(difference, target):
    """Cuanto falta o sobra respecto a la duracion de la clase (en ingles)."""
    if difference == 0:
        return f"Matches the {target} min class"
    if difference < 0:
        return f"{-difference} min short of {target}"
    return f"{difference} min over {target}"
