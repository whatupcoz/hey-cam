"""Hey Cam: hoja de tarjetas de respuesta (PDF para imprimir).

Uso, desde la carpeta del proyecto:
    python tools\\make_cards.py prueba
        -> prueba_tarjetas.pdf: la tarjeta 1 en cuatro tamanos, para medir
           hasta que distancia lee tu camara.
    python tools\\make_cards.py grupo --ids 1-18 --size 14
        -> tarjetas_grupo.pdf: una tarjeta por estudiante (un marcador de
           14 cm de lado; con --size 19 el marcador ocupa casi toda la hoja).

Cada tarjeta es una hoja carta con un marcador ArUco 4x4 (dice quien es) y
una letra en cada lado. La respuesta es el lado que queda ARRIBA: A arriba,
B a la derecha, C abajo, D a la izquierda. Imprime en blanco y negro,
laminado MATE (el brillo arruina la lectura).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DPI = 200
PAGE_W, PAGE_H = int(8.5 * DPI), int(11 * DPI)     # hoja carta
LETTER_ROOM_CM = 2.4          # espacio libre a cada lado para poner las letras
MODULES = 6                   # el marcador 4x4 son 6x6 cuadritos con su borde


def cm(value):
    return int(round(value / 2.54 * DPI))


def font(size):
    for name in ("arialbd.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def marker_image(number, size_cm):
    """El marcador como imagen en grises, con cuadritos de pixeles enteros."""
    module = max(1, cm(size_cm) // MODULES)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.generateImageMarker(dictionary, number, module * MODULES)


def letter_tile(text, angle, size):
    tile = Image.new("L", (size, size), 255)
    draw = ImageDraw.Draw(tile)
    draw.text((size // 2, size // 2), text, fill=0, font=font(size), anchor="mm")
    return tile.rotate(angle)


def card_page(number, size_cm):
    """Una hoja carta con la tarjeta del estudiante 'number'."""
    page = Image.new("L", (PAGE_W, PAGE_H), 255)
    draw = ImageDraw.Draw(page)
    marker = Image.fromarray(marker_image(number, size_cm))
    side = marker.width
    left = (PAGE_W - side) // 2
    top = (PAGE_H - side) // 2
    page.paste(marker, (left, top))

    room = (PAGE_W - side) // 2
    if room >= cm(LETTER_ROOM_CM):
        tile = min(cm(2.0), room - cm(0.4))
        centre_x, centre_y = PAGE_W // 2, PAGE_H // 2
        gap = side // 2 + cm(0.5) + tile // 2
        # cada letra con su "arriba" hacia afuera: asi se lee derecha al subirla
        for text, angle, dx, dy in (
            ("A", 0, 0, -gap), ("B", -90, gap, 0), ("C", 180, 0, gap), ("D", 90, -gap, 0),
        ):
            page.paste(letter_tile(text, angle, tile),
                       (centre_x + dx - tile // 2, centre_y + dy - tile // 2))
    else:   # sin espacio para letras: se recuerdan abajo
        draw.text((cm(1.2), PAGE_H - cm(2.6)),
                  "A arriba - B derecha - C abajo - D izquierda", fill=0, font=font(cm(0.5)))
    draw.text((cm(1.2), cm(1.0)), f"Estudiante {number}", fill=0, font=font(cm(0.6)))
    draw.text((cm(1.2), PAGE_H - cm(1.6)),
              f"Hey Cam - marcador de {size_cm:g} cm", fill=0, font=font(cm(0.45)))
    return page


def parse_ids(text):
    ids = []
    for part in text.split(","):
        if "-" in part:
            first, last = part.split("-")
            ids.extend(range(int(first), int(last) + 1))
        else:
            ids.append(int(part))
    if not ids or min(ids) < 0 or max(ids) > 49:
        raise SystemExit("Los numeros deben estar entre 0 y 49.")
    return ids


def save(pages, path):
    pages[0].save(path, save_all=True, append_images=pages[1:], resolution=DPI)
    print(f"Listo: {path} ({len(pages)} hojas)")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=("prueba", "grupo"))
    parser.add_argument("--ids", default="1-18")
    parser.add_argument("--size", type=float, default=14.0)
    parser.add_argument("--out")
    args = parser.parse_args()

    if args.mode == "prueba":
        pages = [card_page(1, size) for size in (8, 11, 14, 19)]
        save(pages, args.out or "prueba_tarjetas.pdf")
    else:
        pages = [card_page(number, args.size) for number in parse_ids(args.ids)]
        save(pages, args.out or "tarjetas_grupo.pdf")


if __name__ == "__main__":
    main()
