"""Lee las tarjetas que hay en una imagen de la camara (necesita OpenCV).

OpenCV se importa solo cuando se usa: sin el, la app funciona igual y solo la
camara de Hands Up avisa que falta. Cada imagen se analiza en memoria y se
descarta; nada se guarda ni se envia.
"""

from core.card_marker import side_pixels

MIN_SIDE = 28          # un marcador mas chico que esto (en pixeles) se ignora
MAX_NUMBER = 50        # el diccionario 4x4_50 tiene 50 marcadores (0 a 49)


class CameraUnavailable(Exception):
    """Falta OpenCV o la camara no abre."""


def load_cv2():
    try:
        import cv2
        import numpy
        return cv2, numpy
    except ImportError as error:
        raise CameraUnavailable(
            "Camera needs OpenCV. Run: pip install opencv-python"
        ) from error


def make_detector():
    cv2, _ = load_cv2()
    parameters = cv2.aruco.DetectorParameters()
    parameters.minMarkerPerimeterRate = 0.005   # deja leer marcadores pequenos y lejanos
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    return cv2.aruco.ArucoDetector(dictionary, parameters)


def read_numbers(frame, detector):
    """Los numeros de las tarjetas que se ven bien en la imagen (sin repetir)."""
    cv2, np = load_cv2()
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    corners, ids, _ = detector.detectMarkers(gray)
    found = set()
    if ids is None:
        return []
    for marker, number in zip(corners, np.array(ids).flatten()):
        points = [tuple(p) for p in np.array(marker).reshape(4, 2)]
        if side_pixels(points) >= MIN_SIDE and 0 < int(number) <= MAX_NUMBER:
            found.add(int(number))
    return sorted(found)
