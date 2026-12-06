"""Mostrar y ocultar piezas de la pantalla de los estudiantes por voz (sin Qt).

Cada pieza se controla con el MISMO interruptor que ya tiene en Display Settings,
así hay una sola verdad: lo que diga la voz se ve en el panel y viceversa.
Aquí solo se decide qué hacer y qué mensaje mostrar; AppController lo aplica.
"""

# nombre en el comando -> (clave en settings.json, nombre para el mensaje)
TARGETS = {
    "class_flow": ("show_class_flow_to_students", "Class Flow"),
    "vocabulary": ("show_vocabulary_to_students", "Vocabulario"),
}


def plan_display(target, show, current, cleared=False):
    """Decide qué hacer con "show/hide <pieza>".

    target: nombre en TARGETS; show: True para mostrar; current: si hoy está
    visible según Display Settings; cleared: si la pantalla está despejada.
    Devuelve (clave, cambiar, mensaje) o None si la pieza no se conoce.
    """
    if target not in TARGETS:
        return None
    key, name = TARGETS[target]
    show = bool(show)
    if bool(current) == show:
        return key, False, f"{name} ya estaba {'visible' if show else 'oculto'}"
    if show:
        message = f"{name} visible para los estudiantes"
        if cleared:
            message += " (se verá al restaurar la pantalla)"
    else:
        message = f"{name} oculto para los estudiantes (nada se detiene)"
    return key, True, message
