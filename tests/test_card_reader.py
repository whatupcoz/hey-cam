import unittest

try:
    import cv2
    import numpy as np
except ImportError:           # sin OpenCV se omiten estas pruebas
    cv2 = None

from core import card_reader


def picture(numbers, size=900, side=140):
    """Imagen blanca con una tarjeta (marcador) por cada numero."""
    canvas = np.full((size, size), 255, dtype=np.uint8)
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    for index, number in enumerate(numbers):
        marker = cv2.aruco.generateImageMarker(dictionary, number, side)
        x = 40 + index * (side + 60)
        canvas[100:100 + side, x:x + side] = marker
    return canvas


@unittest.skipIf(cv2 is None, "OpenCV no esta instalado")
class CardReaderTests(unittest.TestCase):
    def setUp(self):
        self.detector = card_reader.make_detector()

    def test_reads_the_numbers_in_the_picture(self):
        found = card_reader.read_numbers(picture([3, 12, 7]), self.detector)
        self.assertEqual(found, [3, 7, 12])

    def test_empty_picture_reads_nothing(self):
        blank = np.full((400, 400), 255, dtype=np.uint8)
        self.assertEqual(card_reader.read_numbers(blank, self.detector), [])

    def test_reads_a_color_frame_too(self):
        color = cv2.cvtColor(picture([5]), cv2.COLOR_GRAY2BGR)
        self.assertEqual(card_reader.read_numbers(color, self.detector), [5])

    def test_tiny_markers_are_ignored(self):
        self.assertEqual(
            card_reader.read_numbers(picture([4], size=400, side=24), self.detector), []
        )

    def test_markers_report_every_size_but_only_big_ones_are_accepted(self):
        frame = picture([4], size=400, side=24)
        markers = card_reader.read_markers(frame, self.detector)
        self.assertEqual([number for number, _ in markers], [4])
        self.assertLess(markers[0][1], card_reader.MIN_SIDE)
        self.assertEqual(card_reader.accepted_numbers(markers), [])
        self.assertEqual(card_reader.accepted_numbers([(7, 50.0), (9, 10.0)]), [7])


if __name__ == "__main__":
    unittest.main()
