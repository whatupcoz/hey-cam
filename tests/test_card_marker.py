import unittest

from core.card_marker import (
    LETTERS,
    answer_for,
    rotation_degrees,
    side_pixels,
)

# Un marcador derecho de 100 px: arriba-izq, arriba-der, abajo-der, abajo-izq
UPRIGHT = [(0, 0), (100, 0), (100, 100), (0, 100)]


def rotated(corners, quarter_turns_right):
    """Las mismas esquinas con la tarjeta girada hacia la derecha (reloj)."""
    result = list(corners)
    for _ in range(quarter_turns_right % 4):
        # un giro a la derecha lleva (x, y) a (-y, x) en coordenadas de imagen
        result = [(-y, x) for x, y in result]
    return result


class AnswerTests(unittest.TestCase):
    def test_upright_card_is_a(self):
        self.assertEqual(answer_for(UPRIGHT)[0], "A")

    def test_each_quarter_turn(self):
        # girada a la derecha: queda arriba el lado izquierdo (D), luego C, luego B
        self.assertEqual(answer_for(rotated(UPRIGHT, 1))[0], "D")
        self.assertEqual(answer_for(rotated(UPRIGHT, 2))[0], "C")
        self.assertEqual(answer_for(rotated(UPRIGHT, 3))[0], "B")

    def test_turning_left_puts_b_on_top(self):
        self.assertEqual(answer_for(rotated(UPRIGHT, -1))[0], "B")

    def test_slightly_tilted_card_still_counts(self):
        tilted = [(0, 0), (99, 17), (82, 116), (-17, 99)]   # unos 10 grados
        letter, deviation = answer_for(tilted)
        self.assertEqual(letter, "A")
        self.assertAlmostEqual(deviation, 9.8, delta=0.5)

    def test_diagonal_card_is_not_guessed(self):
        diagonal = [(0, 0), (70, 70), (0, 140), (-70, 70)]   # 45 grados
        letter, deviation = answer_for(diagonal)
        self.assertIsNone(letter)
        self.assertAlmostEqual(deviation, 45, delta=0.5)

    def test_deviation_near_a_full_turn(self):
        almost = [(0, 0), (99, -10), (110, 90), (10, 100)]   # -5.8 grados
        letter, deviation = answer_for(almost)
        self.assertEqual(letter, "A")
        self.assertLess(deviation, 10)

    def test_letters_are_the_four_options(self):
        self.assertEqual(LETTERS, ("A", "B", "C", "D"))


class GeometryTests(unittest.TestCase):
    def test_rotation_degrees(self):
        self.assertEqual(rotation_degrees(UPRIGHT), 0)
        self.assertEqual(rotation_degrees(rotated(UPRIGHT, 1)), 90)
        self.assertEqual(rotation_degrees(rotated(UPRIGHT, 2)), 180)
        self.assertEqual(rotation_degrees(rotated(UPRIGHT, 3)), 270)

    def test_side_pixels(self):
        self.assertEqual(side_pixels(UPRIGHT), 100)
        self.assertEqual(side_pixels(rotated(UPRIGHT, 1)), 100)


class OpenCvAgreesTests(unittest.TestCase):
    """Con OpenCV instalado: un marcador real, girado, da la letra esperada."""

    @classmethod
    def setUpClass(cls):
        try:
            import cv2
            import numpy
            cls.cv2, cls.np = cv2, numpy
            cls.dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        except Exception:
            raise unittest.SkipTest("OpenCV no esta instalado")

    def detect(self, image):
        detector = self.cv2.aruco.ArucoDetector(
            self.dictionary, self.cv2.aruco.DetectorParameters()
        )
        corners, ids, _ = detector.detectMarkers(image)
        self.assertIsNotNone(ids)
        points = self.np.array(corners[0]).reshape(4, 2)
        return int(self.np.array(ids).flatten()[0]), [tuple(p) for p in points]

    def test_real_marker_turns_give_the_right_letters(self):
        np, cv2 = self.np, self.cv2
        marker = cv2.aruco.generateImageMarker(self.dictionary, 7, 300)
        marker = cv2.copyMakeBorder(marker, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=255)
        expected = {0: "A", 1: "D", 2: "C", 3: "B"}   # giros a la derecha
        for turns, letter in expected.items():
            image = np.rot90(marker, -turns).copy()   # rot90 negativo = a la derecha
            number, corners = self.detect(image)
            self.assertEqual(number, 7)
            self.assertEqual(answer_for(corners)[0], letter, f"{turns} giros")


if __name__ == "__main__":
    unittest.main()
