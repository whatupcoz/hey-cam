"""Control de la presentacion desde el celular: que tecla presionar y cuando
es seguro hacerlo.

Logica pura (sin ventanas ni teclado). La regla de seguridad: solo se envia
una tecla si la ventana al frente es la presentacion de PowerPoint en curso
(clase "screenClass"). En el modo de edicion (PPTFrameClass) o en cualquier
otra ventana, una flecha o una "B" podria escribir o mover algo: ahi NO.
"""

# Ventanas donde es seguro enviar las teclas. Si la vista del presentador
# usa otra clase, el aviso al docente dira su nombre para agregarla aqui.
SLIDESHOW_CLASSES = frozenset({"screenClass"})

VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_B = 0x42
VK_W = 0x57

# orden -> (tecla virtual, es tecla extendida)
KEYS = {
    "next": (VK_RIGHT, True),
    "previous": (VK_LEFT, True),
    "black": (VK_B, False),
    "white": (VK_W, False),
}

LABELS = {
    "next": "Siguiente",
    "previous": "Anterior",
    "black": "Pantalla negra (otra vez para volver)",
    "white": "Pantalla blanca (otra vez para volver)",
}


def plan_key(action, window_class):
    """((tecla, extendida), None) si se puede enviar, o (None, motivo)."""
    if action not in KEYS:
        return None, "Orden de slides desconocida."
    if window_class not in SLIDESHOW_CLASSES:
        shown = window_class or "ninguna"
        return None, (
            "La presentaci\u00f3n no est\u00e1 al frente "
            f"(ventana: {shown}). Haz clic una vez en la presentaci\u00f3n."
        )
    return KEYS[action], None