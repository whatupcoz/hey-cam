"""Hilo que mira la camara y avisa que tarjetas ve (para Hands Up).

Trabaja aparte de la ventana para no trabarla. Solo se enciende cuando el
profesor lo pide, analiza unas pocas imagenes por segundo y NO guarda ni envia
nada: cada imagen se analiza en memoria y se descarta.
"""

import time

from PySide6.QtCore import QThread, Signal

from core import card_reader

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
        try:
            cv2, _ = card_reader.load_cv2()
            detector = card_reader.make_detector()
        except card_reader.CameraUnavailable as error:
            self.failed.emit(str(error))
            return
        capture = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not capture.isOpened():
            capture.release()
            self.failed.emit(f"Camera {self.index} did not open. Is another app using it?")
            return
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, REQUEST_WIDTH)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, REQUEST_HEIGHT)
        capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        pause = 1.0 / FRAMES_PER_SECOND
        fails = 0
        announced = False
        try:
            while self._running:
                started = time.monotonic()
                ok, frame = capture.read()
                if not ok or frame is None:
                    fails += 1
                    if fails >= FAIL_LIMIT:
                        self.failed.emit("The camera stopped sending images.")
                        return
                    time.sleep(0.05)
                    continue
                fails = 0
                if not announced:
                    announced = True
                    self.opened.emit(int(frame.shape[1]), int(frame.shape[0]))
                self.seen.emit(card_reader.read_numbers(frame, detector))
                wait = pause - (time.monotonic() - started)
                if wait > 0:
                    time.sleep(wait)
        finally:
            capture.release()
