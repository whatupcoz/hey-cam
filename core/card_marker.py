"""Tarjetas de respuesta: de las esquinas de un marcador a la letra elegida.

Logica pura, sin camara ni OpenCV. Cada estudiante tiene una tarjeta con un
marcador (ArUco 4x4) que dice quien es (su numero). La respuesta es el lado
de la tarjeta que queda ARRIBA: la tarjeta impresa lleva A arriba, B a la
derecha, C abajo y D a la izquierda. Para contestar B, el estudiante gira la
tarjeta hasta dejar la B arriba.

Las esquinas llegan en el orden de OpenCV: arriba-izquierda, arriba-derecha,
abajo-derecha y abajo-izquierda, vistas desde el marcador (giran con el).
Las coordenadas son de imagen: x hacia la derecha, y hacia ABAJO.
"""

import math

LETTERS = ("A", "B", "C", "D")   # lado de la tarjeta: arriba, derecha, abajo, izquierda
MAX_DEVIATION = 30.0             # grados de la vertical a partir de los cuales no se confia


def rotation_degrees(corners):
    """Cuanto esta girada la tarjeta, en grados hacia la derecha (0 a 360).

    0 = derecha, 90 = girada un cuarto de vuelta hacia la derecha (como las
    agujas del reloj), 180 = al reves, 270 = un cuarto hacia la izquierda.
    """
    (x0, y0), (x1, y1) = corners[0], corners[1]
    return math.degrees(math.atan2(y1 - y0, x1 - x0)) % 360


def answer_for(corners, max_deviation=MAX_DEVIATION):
    """La letra elegida y que tan segura es: (letra, desviacion en grados).

    La desviacion es cuanto se aparta la tarjeta de estar derecha en una de
    las cuatro posiciones. Si pasa de max_deviation (tarjeta en diagonal), la
    letra es None: es mejor no contar la respuesta que adivinarla.
    """
    angle = rotation_degrees(corners)
    steps = round(angle / 90) % 4
    deviation = abs((angle - steps * 90 + 180) % 360 - 180)
    if deviation > max_deviation:
        return None, deviation
    return LETTERS[(-steps) % 4], deviation


def side_pixels(corners):
    """Lado medio del marcador en pixeles: dice si la camara lo ve bien."""
    total = 0.0
    for index in range(4):
        (x0, y0), (x1, y1) = corners[index], corners[(index + 1) % 4]
        total += math.hypot(x1 - x0, y1 - y0)
    return total / 4
