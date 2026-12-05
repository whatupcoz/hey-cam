"""Cuentas del fondo difuminado (sin Qt).

La foto de la pantalla se reduce mucho y se vuelve a agrandar de a poco: al
agrandarla con suavizado queda borrosa, sin necesidad de librerías de imagen."""

DOWN_FACTOR = 20   # la foto se reduce a 1/20 de su tamaño
MIN_SIDE = 6       # ningún lado queda más pequeño que esto


def blur_sizes(width, height, factor=DOWN_FACTOR):
    """(tamaño pequeño, pasos): primero se reduce la foto al tamaño pequeño y
    luego se agranda pasando por cada paso (como mucho el doble cada vez) hasta
    el tamaño original."""
    width, height = max(1, int(width)), max(1, int(height))
    small_w = min(width, max(MIN_SIDE, width // factor))
    small_h = min(height, max(MIN_SIDE, height // factor))
    steps = []
    w, h = small_w, small_h
    while (w, h) != (width, height):
        w = min(width, w * 2)
        h = min(height, h * 2)
        steps.append((w, h))
    return (small_w, small_h), steps
