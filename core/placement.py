"""Dónde van las ventanas que ven los estudiantes (sin Qt, para poder probarlo).

Todas se miden contra el área útil de la pantalla del aula, dada como
(izquierda, arriba, ancho, alto), y comparten un mismo margen al borde para
que se vean como una sola familia.
"""

# Distancia al borde de la pantalla de todo lo que ven los estudiantes. Con 20
# px un proyector que recorte un poco la imagen no corta nada.
SCREEN_MARGIN = 12


def top_right(area, width, margin=SCREEN_MARGIN):
    """(x, y) de una ventana de ancho `width` pegada a la esquina de arriba a
    la derecha."""
    left, top, area_width, _height = area
    return left + area_width - width - margin, top + margin


def top_center(area, width, margin=SCREEN_MARGIN):
    """(x, y) de una ventana de ancho `width` centrada arriba."""
    left, top, area_width, _height = area
    return left + (area_width - width) // 2, top + margin


def bottom_left(area, height, margin=SCREEN_MARGIN):
    """(x, y) de una ventana de alto `height` pegada a la esquina de abajo a
    la izquierda."""
    left, top, _width, area_height = area
    return left + margin, top + area_height - height - margin


def clamp(x, y, width, height, area, margin=SCREEN_MARGIN):
    """El (x, y) más cercano con el que la ventana queda ENTERA dentro del área
    y a `margin` del borde. Si la ventana es más grande que el área, se pega a
    la esquina de arriba a la izquierda."""
    left, top, area_width, area_height = area
    x = min(x, left + area_width - width - margin)
    y = min(y, top + area_height - height - margin)
    return max(x, left + margin), max(y, top + margin)


SNAP_DISTANCE = 40  # una ventana a menos de esto del borde se pega al margen


def settle(x, y, width, height, area, margin=SCREEN_MARGIN, snap=SNAP_DISTANCE):
    """clamp() y, además, pega la ventana al margen si quedó cerca de un borde,
    para que todo lo que ven los estudiantes quede a la misma distancia."""
    left, top, area_width, area_height = area
    x, y = clamp(x, y, width, height, area, margin)
    near_x, near_y = left + margin, top + margin
    far_x = left + area_width - width - margin
    far_y = top + area_height - height - margin
    if x - near_x <= snap:
        x = near_x
    elif far_x - x <= snap:
        x = far_x
    if y - near_y <= snap:
        y = near_y
    elif far_y - y <= snap:
        y = far_y
    return x, y


def inside(area, x, y):
    """True si el punto (x, y) cae dentro del área."""
    left, top, area_width, area_height = area
    return left <= x < left + area_width and top <= y < top + area_height
