"""Prueba de la camara y de las tarjetas, sin abrir Hey Cam.

Uso (con el entorno activado):
    python tools\\camera_check.py        -> camara 0
    python tools\\camera_check.py 1      -> camara 1

Abre una ventana con lo que ve la camara y marca cada tarjeta que reconoce:
verde = se acepta, rojo = se ve pero es muy chica (la ignora Hey Cam).
Arriba aparecen la resolucion real y, por cada tarjeta, su numero y su tamano
en pixeles. Tecla Q o Esc para cerrar. No se guarda ninguna imagen.
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import card_reader  # noqa: E402


def main():
    index = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    cv2, np = card_reader.load_cv2()
    detector = card_reader.make_detector()
    capture = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not capture.isOpened():
        print(f"La camara {index} no abre. Hay otra aplicacion usandola?")
        return 1
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    print(f"OpenCV {cv2.__version__}. Camara {index}. Q o Esc para salir.")
    last_print = 0.0
    while True:
        ok, frame = capture.read()
        if not ok or frame is None:
            print("La camara no entrega imagen.")
            time.sleep(0.2)
            continue
        height, width = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = detector.detectMarkers(gray)
        lines = [f"{width}x{height}  (minimo aceptado: {card_reader.MIN_SIDE} px)"]
        if ids is not None:
            for marker, number in zip(corners, np.array(ids).flatten()):
                points = np.array(marker).reshape(4, 2)
                side = card_reader.side_pixels([tuple(p) for p in points])
                good = side >= card_reader.MIN_SIDE and 0 < int(number) <= card_reader.MAX_NUMBER
                color = (0, 200, 0) if good else (0, 0, 255)
                cv2.polylines(frame, [points.astype(np.int32)], True, color, 3)
                x, y = int(points[0][0]), int(points[0][1])
                cv2.putText(frame, f"#{int(number)}", (x, max(25, y - 8)),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, color, 3)
                lines.append(
                    f"tarjeta {int(number)}: {side:.0f} px - "
                    + ("SE ACEPTA" if good else "muy chica, se ignora")
                )
        else:
            lines.append("no se ve ninguna tarjeta")
        for row, text in enumerate(lines):
            cv2.putText(frame, text, (12, 32 + row * 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (255, 255, 255), 4)
            cv2.putText(frame, text, (12, 32 + row * 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.8, (0, 0, 0), 2)
        now = time.monotonic()
        if now - last_print >= 1.0:
            print(" | ".join(lines))
            last_print = now
        shown = frame
        if width > 1280:
            shown = cv2.resize(frame, (1280, int(height * 1280 / width)))
        cv2.imshow("Hey Cam - camera check (Q para salir)", shown)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q"), 27):
            break
    capture.release()
    cv2.destroyAllWindows()
    return 0


if __name__ == "__main__":
    sys.exit(main())
