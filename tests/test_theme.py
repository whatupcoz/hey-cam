import unittest

from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter

from interface import theme


def _luminance(hex_color):
    h = hex_color.lstrip("#")
    parts = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [p / 12.92 if p <= 0.03928 else ((p + 0.055) / 1.055) ** 2.4
           for p in parts]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a, b):
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


COLOR_NAMES = [
    "CREAM", "NAVY", "NAVY_HOVER", "TEAL", "TEAL_HOVER", "BEIGE",
    "BEIGE_HOVER", "RED", "CORAL", "TEAL_DISABLED", "GRAY_DISABLED",
    "WARNING_TEXT", "WARNING_BG", "TEAL_BRIGHT", "GOLD", "GREEN",
    "MUTED", "PENDING",
]


class PaletteTests(unittest.TestCase):
    def test_every_color_is_a_valid_hex(self):
        for name in COLOR_NAMES:
            value = getattr(theme, name)
            with self.subTest(name=name):
                self.assertRegex(value, r"^#[0-9A-Fa-f]{6}$")

    def test_base_palette_matches_the_dashboard(self):
        self.assertEqual(theme.CREAM, "#FAF6EC")
        self.assertEqual(theme.NAVY, "#12263A")
        self.assertEqual(theme.TEAL, "#1F8A8A")
        self.assertEqual(theme.BEIGE, "#E4DDCB")

    def test_text_colors_are_readable_on_navy(self):
        for name in ("CREAM", "MUTED", "GOLD", "GREEN",
                     "TEAL_BRIGHT", "CORAL"):
            with self.subTest(name=name):
                ratio = _contrast(getattr(theme, name), theme.NAVY)
                self.assertGreaterEqual(ratio, 4.5)

    def test_button_text_is_readable_on_teal_hover(self):
        self.assertGreaterEqual(_contrast(theme.CREAM, theme.TEAL_HOVER), 4.5)

    def test_pending_gray_is_not_for_text(self):
        # Documenta la regla: el gris de pendientes no llega a 4.5.
        self.assertLess(_contrast(theme.PENDING, theme.NAVY), 4.5)


class HelperTests(unittest.TestCase):
    def test_color_sets_alpha(self):
        self.assertAlmostEqual(theme.color(theme.NAVY, 0.5).alphaF(), 0.5,
                               places=2)

    def test_color_clamps_alpha(self):
        self.assertAlmostEqual(theme.color(theme.NAVY, 3).alphaF(), 1.0,
                               places=2)
        self.assertAlmostEqual(theme.color(theme.NAVY, -1).alphaF(), 0.0,
                               places=2)

    def test_font_uses_family_and_bold(self):
        f = theme.font(12, bold=True)
        self.assertTrue(f.bold())
        self.assertEqual(f.pointSize(), 12)
        self.assertFalse(theme.font(12).bold())

    def test_idle_is_dimmer_than_active(self):
        self.assertLess(theme.OPACITY_IDLE, theme.OPACITY_ACTIVE)
        self.assertGreater(theme.OPACITY_IDLE, 0)


class PaintTests(unittest.TestCase):
    def _image(self):
        image = QImage(100, 60, QImage.Format_ARGB32)
        image.fill(0)
        return image

    def test_paint_card_fills_center_and_borders_edge(self):
        image = self._image()
        painter = QPainter(image)
        theme.paint_card(painter, QRectF(0, 0, 100, 60))
        painter.end()
        self.assertEqual(image.pixelColor(50, 30).name().upper(),
                         theme.NAVY)
        self.assertEqual(image.pixelColor(50, 0).name().upper(),
                         theme.TEAL)

    def test_paint_card_leaves_rounded_corner_transparent(self):
        image = self._image()
        painter = QPainter(image)
        theme.paint_card(painter, QRectF(0, 0, 100, 60))
        painter.end()
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)

    def test_paint_dot_draws_at_center(self):
        image = self._image()
        painter = QPainter(image)
        theme.paint_dot(painter, QRectF(0, 0, 100, 60).center(), 8,
                        theme.GREEN)
        painter.end()
        self.assertEqual(image.pixelColor(50, 30).name().upper(),
                         theme.GREEN)
        self.assertEqual(image.pixelColor(2, 2).alpha(), 0)


if __name__ == "__main__":
    unittest.main()