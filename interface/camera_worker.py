"""Hilo que mira la camara y avisa que tarjetas ve (para Hands Up).

Trabaja aparte de la ventana para no trabarla. Solo se enciende cuando el
profesor lo pide, analiza unas pocas imagenes por segundo y NO guarda ni envia
nada: cada imagen se analiza en memoria y se descarta.
"""

import logging
import time

from PySide6.QtCore import QThread, Signal

from core import card_reader

log = logging.getLogger(__name__)
LOG_EVERY = 5.0   # segundos entre resumenes en heycam.log (sin imagenes ni datos personales)

FRAMES_PER_SECOND = 6
REQUEST_WIDTH, REQUEST_HEIGHT = 1920, 1080   # la camara da lo que pueda
FAIL_LIMIT = 30                              # lecturas seguidas sin imagen antes de rendirse


class CameraWorker(QThread):
    seen = Signal(list)       # numeros de tarjeta que se ven ahora
    failed = Signal(str)      # no se pudo abrir o se perdio la camara
    opened = Signal(int, int) # ancho y alto reales de la imagen

    def __init__(self, index, parent=None):
        super().__init__(parent)
        self.index = index
        self._running = True

    def stop(self):
        self._running = False
        if not self.wait(4000):
            self.terminate()

    def run(self):
        """Mira la camara. Cualquier error inesperado se anota en heycam.log y
        se avisa en el panel (antes el hilo se paraba sin decir nada)."""
        log.info("Camara %s: encendiendo", self.index)
        try:
            self._watch()
        except Exception as error:   # noqa: BLE001 - se anota y se avisa
            log.exception("Camara: error inesperado")
            self.failed.emit(f"Camera error: {error}")

    def _watch(self):
        try:
            cv2, _ = card_reader.load_cv2()
            detector = card_reader.make_detector()
        except card_reader.CameraUnavailable as error:
            self.failed.emit(str(error))
            return
        capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not capture.isOpened():
            capture.release()
            log.warning("Camara %s no abrio", self.index)
            self.failed.emit(f"Camera {self.index} did not open. Is another app using it?")
            return
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, REQUEST_WIDTH)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, REQUEST_HEIGHT)
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        pause = 1.0 / FRAMES_PER_SECOND
        fails = 0
        announced = False
        frames = 0
        biggest = {}            # numero -> lado mas grande visto en este periodo
        last_log = time.monotonic()
        try:
            while self._running:
                started = time.monotonic()
                ok, frame = capture.read()
                if not ok or frame is None:
                    fails += 1
                    if fails >= FAIL_LIMIT:
                        log.warning("Camara %s dejo de enviar imagenes", self.index)
                        self.failed.emit("The camera stopped sending images.")
                        return
                    time.sleep(0.05)
                    continue
                fails = 0
                if not announced:
                    announced = True
                    self.opened.emit(int(frame.shape[1]), int(frame.shape[0]))
                    log.info(
                        "Camara %s abierta: %sx%s", self.index,
                        int(frame.shape[1]), int(frame.shape[0]),
                    )
                markers = card_reader.read_markers(frame, detector)
                frames += 1
                for number, side in markers:
                    biggest[number] = max(biggest.get(number, 0), round(side))
                self.seen.emit(card_reader.accepted_numbers(markers))
                if started - last_log >= LOG_EVERY:
                    log.info(
                        "Camara: %s imagenes; marcadores vistos (numero: lado en px, "
                        "minimo %s): %s", frames, card_reader.MIN_SIDE, biggest or "ninguno",
                    )
                    frames, biggest, last_log = 0, {}, started
                wait = pause - (time.monotonic() - started)
                if wait > 0:
                    time.sleep(wait)
        finally:
            capture.release()
