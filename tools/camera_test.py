"""Hey Cam: prueba de la camara con tarjetas (prototipo, aparte de la app).

Abre la camara y muestra, en vivo, que tarjetas ve: el numero del estudiante,
la letra que marca y cuantos pixeles mide el marcador en la imagen (si mide
menos de unos 45 px, la lectura es poco confiable). Al cerrar (tecla Q)
imprime un resumen por tarjeta.

NO guarda fotos ni video, y no envia nada: cada imagen se analiza en la
memoria y se descarta.

Uso, desde la carpeta del proyecto:
    python tools\\camera_test.py --list           (ver que camaras hay)
    python tools\\camera_test.py                  (camara 0, 1920x1080)
    python tools\\camera_test.py --camera 1 --width 3840 --height 2160
    python tools\\camera_test.py --image foto.png (analiza una imagen guardada)
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import cv2
import numpy as np

from core.card_marker import answer_for, side_pixels

RELIABLE_SIDE = 45      # pixeles de lado del marcador a partir de los cuales confiamos
WINDOW = "Hey Cam - prueba de tarjetas"


def make_detector():
    parameters = cv2.aruco.DetectorParameters()
    parameters.minMarkerPerimeterRate = 0.005   # deja leer marcadores pequenos y lejanos
    parameters.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.ArucoDetector(dictionary, parameters)


def read_cards(frame, detector):
    """Las tarjetas que se ven en la imagen: lista de dicts, ordenada por numero."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    corners, ids, _ = detector.detectMarkers(gray)
    cards = []
    if ids is None:
        return cards
    for marker, number in zip(corners, np.array(ids).flatten()):
        points = np.array(marker).reshape(4, 2)
        letter, deviation = answer_for([tuple(p) for p in points])
        cards.append({
            "number": int(number),
            "letter": letter,
            "deviation": deviation,
            "side": side_pixels([tuple(p) for p in points]),
            "points": points,
        })
    return sorted(cards, key=lambda card: card["number"])


def draw(frame, cards, fps, scale):
    shown = cv2.resize(frame, None, fx=scale, fy=scale) if scale != 1 else frame.copy()
    for card in cards:
        points = (card["points"] * scale).astype(np.int32)
        good = card["side"] >= RELIABLE_SIDE and card["letter"] is not None
        color = (0, 200, 0) if good else (0, 140, 255)
        cv2.polylines(shown, [points], True, color, 3)
        x, y = points[0]
        label = f"#{card['number']} {card['letter'] or '?'}  {card['side']:.0f}px"
        cv2.putText(shown, label, (int(x), max(25, int(y) - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)
    banner = f"Camara activa - no se guarda nada - {fps:.0f} fps - Q para salir"
    cv2.rectangle(shown, (0, 0), (shown.shape[1], 36), (40, 30, 20), -1)
    cv2.putText(shown, banner, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                (255, 255, 255), 1, cv2.LINE_AA)
    return shown


class Summary:
    """Cuenta, por tarjeta, cuantas veces se leyo y con que letras."""

    def __init__(self):
        self.frames = 0
        self.cards = {}

    def add(self, cards):
        self.frames += 1
        for card in cards:
            entry = self.cards.setdefault(
                card["number"], {"seen": 0, "letters": {}, "min": 1e9, "max": 0}
            )
            entry["seen"] += 1
            key = card["letter"] or "?"
            entry["letters"][key] = entry["letters"].get(key, 0) + 1
            entry["min"] = min(entry["min"], card["side"])
            entry["max"] = max(entry["max"], card["side"])

    def lines(self):
        out = [f"Imagenes analizadas: {self.frames}"]
        if not self.cards:
            out.append("No se leyo ninguna tarjeta.")
        for number, entry in sorted(self.cards.items()):
            share = 100 * entry["seen"] / max(1, self.frames)
            letters = ", ".join(f"{k}: {v}" for k, v in sorted(entry["letters"].items()))
            out.append(
                f"Tarjeta {number}: vista en {share:.0f}% de las imagenes; "
                f"lado del marcador {entry['min']:.0f}-{entry['max']:.0f} px; "
                f"letras ({letters})"
            )
        return out


def list_cameras():
    print("Buscando camaras (0 a 5)...")
    found = False
    for index in range(6):
        capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if capture.isOpened():
            ok, frame = capture.read()
            size = f"{frame.shape[1]}x{frame.shape[0]}" if ok else "sin imagen"
            print(f"  Camara {index}: abre ({size} por defecto)")
            found = True
        capture.release()
    if not found:
        print("  No se encontro ninguna camara.")


def run_image(path, detector):
    frame = cv2.imread(path)
    if frame is None:
        raise SystemExit(f"No pude abrir la imagen: {path}")
    summary = Summary()
    cards = read_cards(frame, detector)
    summary.add(cards)
    for line in summary.lines():
        print(line)


def run_camera(args, detector):
    capture = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not capture.isOpened():
        raise SystemExit(f"No se pudo abrir la camara {args.camera}. Usa --list para ver cuales hay.")
    capture.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    capture.set(cv2.CAP_PROP_AUTOFOCUS, 1)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"Camara {args.camera}: {width}x{height} (pediste {args.width}x{args.height}).")
    print("Sosten las tarjetas frente a la camara. Q para salir.")

    scale = min(1.0, 1280 / width)
    summary = Summary()
    cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
    last, fps = time.monotonic(), 0.0
    while True:
        ok, frame = capture.read()
        if not ok:
            print("La camara dejo de enviar imagen.")
            break
        cards = read_cards(frame, detector)
        summary.add(cards)
        now = time.monotonic()
        fps = 0.9 * fps + 0.1 / max(1e-3, now - last) if fps else 1 / max(1e-3, now - last)
        last = now
        cv2.imshow(WINDOW, draw(frame, cards, fps, scale))
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27):
            break
    capture.release()
    cv2.destroyAllWindows()
    print()
    for line in summary.lines():
        print(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--height", type=int, default=1080)
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--image")
    args = parser.parse_args()

    if args.list:
        list_cameras()
    elif args.image:
        run_image(args.image, make_detector())
    else:
        run_camera(args, make_detector())


if __name__ == "__main__":
    main()
