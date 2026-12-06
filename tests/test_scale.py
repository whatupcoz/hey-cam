import unittest

from core.layout import (
    AMBIENT_HEIGHT,
    AMBIENT_WIDTH,
    BADGE_WIDTH,
    BOTTOM_RESERVE,
    TOP_BAND,
    fit_in_main,
    main_area,
    strip_position,
    top_band,
)
from core.placement import SCREEN_MARGIN, top_right
from core.scale import MAX_SCALE, MIN_SCALE, ui_scale

TASKBAR = 40
# (ancho lógico, alto lógico) de pantallas posibles en un salón
SIZES = [
    (3840, 2160),
    (2560, 1440),
    (1920, 1200),
    (1920, 1080),
    (1600, 900),
    (1536, 864),
    (1440, 900),
    (1366, 768),
    (1280, 720),
    (1024, 768),
]
BADGE_H, STRIP_W, STRIP_H = 56, 440, 48


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


class UiScaleTests(unittest.TestCase):
    def test_reference_screen_is_exactly_one(self):
        self.assertEqual(ui_scale(1920, 1080), 1.0)

    def test_close_to_reference_is_one(self):
        self.assertEqual(ui_scale(1920, 1071), 1.0)   # captura de 1071 px de alto
        self.assertEqual(ui_scale(1920, 1200), 1.0)   # 16:10
        self.assertEqual(ui_scale(2544, 1071), 1.0)   # pantalla muy ancha

    def test_common_screens(self):
        self.assertEqual(ui_scale(1366, 768), 0.7)
        self.assertEqual(ui_scale(1536, 864), 0.8)    # 1080p con escala de Windows 125 %
        self.assertEqual(ui_scale(1280, 720), 0.65)   # 1080p con escala de Windows 150 %
        self.assertEqual(ui_scale(1600, 900), 0.85)
        self.assertEqual(ui_scale(2560, 1440), 1.35)

    def test_narrow_screen_uses_the_tighter_side(self):
        self.assertEqual(ui_scale(1024, 768), 0.55)   # 4:3 por el ancho

    def test_limits(self):
        self.assertEqual(ui_scale(3840, 2160), MAX_SCALE)
        self.assertEqual(ui_scale(640, 360), MIN_SCALE)

    def test_bad_sizes_fall_back_to_one(self):
        self.assertEqual(ui_scale(0, 0), 1.0)
        self.assertEqual(ui_scale(-5, 100), 1.0)

    def test_always_within_limits_and_in_steps(self):
        for width, height in SIZES:
            scale = ui_scale(width, height)
            self.assertGreaterEqual(scale, MIN_SCALE)
            self.assertLessEqual(scale, MAX_SCALE)
            self.assertAlmostEqual(scale * 20, round(scale * 20), places=6)

    def test_smaller_screen_never_gives_a_bigger_scale(self):
        scales = [ui_scale(w, h) for w, h in sorted(SIZES)]
        self.assertEqual(scales, sorted(scales))


class ScaledBandTests(unittest.TestCase):
    def test_band_at_scale_one_is_the_old_value(self):
        self.assertEqual(top_band(1.0), TOP_BAND)
        self.assertEqual(top_band(), 172)

    def test_band_shrinks_with_the_scale(self):
        self.assertEqual(top_band(0.5), SCREEN_MARGIN + 75 + 10)
        self.assertLess(top_band(0.65), top_band(1.0))
        self.assertGreater(top_band(1.5), top_band(1.0))

    def test_main_area_uses_the_scaled_band(self):
        self.assertEqual(
            main_area((0, 0, 1280, 680), 0.65),
            (0, top_band(0.65), 1280, 680 - top_band(0.65) - BOTTOM_RESERVE),
        )

    def test_default_scale_keeps_old_results(self):
        area = (0, 0, 1920, 1040)
        self.assertEqual(
            fit_in_main(area, 1100, 820), fit_in_main(area, 1100, 820, scale=1.0)
        )
        self.assertEqual(
            strip_position(area, 440), strip_position(area, 440, 1.0)
        )


class EverythingFitsTests(unittest.TestCase):
    """Con la escala de cada pantalla, lo de la banda de arriba cabe junto y las
    ventanas grandes quedan debajo, incluso en 1024x768."""

    def band_items(self, area, scale):
        badge = (
            area[0] + SCREEN_MARGIN,
            area[1] + SCREEN_MARGIN,
            round(BADGE_WIDTH * scale),
            round(BADGE_H * scale),
        )
        strip_w = round(STRIP_W * scale)
        sx, sy = strip_position(area, strip_w, scale)
        strip = (sx, sy, strip_w, round(STRIP_H * scale))
        vw, vh = round(AMBIENT_WIDTH * scale), round(AMBIENT_HEIGHT * scale)
        vx, vy = top_right(area, vw)
        vocab = (vx, vy, vw, vh)
        return badge, strip, vocab

    def test_band_items_never_overlap(self):
        for width, height in SIZES:
            area = (0, 0, width, height - TASKBAR)
            scale = ui_scale(width, height)
            badge, strip, vocab = self.band_items(area, scale)
            with self.subTest(size=(width, height), scale=scale):
                self.assertFalse(overlap(badge, strip))
                self.assertFalse(overlap(badge, vocab))
                self.assertFalse(overlap(strip, vocab))
                for item in (badge, strip, vocab):
                    self.assertGreaterEqual(item[0], area[0])
                    self.assertLessEqual(item[0] + item[2], area[0] + area[2])

    def test_big_windows_start_below_the_band(self):
        for width, height in SIZES:
            area = (0, 0, width, height - TASKBAR)
            scale = ui_scale(width, height)
            items = self.band_items(area, scale)
            rect = fit_in_main(
                area,
                min(int(area[2] * 0.62), round(1100 * scale)),
                min(int(area[3] * 0.80), round(820 * scale)),
                scale=scale,
            )
            choice = fit_in_main(
                area,
                min(int(area[2] * 0.8), round(1500 * scale)),
                round(200 * scale),
                top_aligned=True,
                scale=scale,
            )
            with self.subTest(size=(width, height), scale=scale):
                for window in (rect, choice):
                    self.assertGreaterEqual(window[1], area[1] + top_band(scale))
                    self.assertLessEqual(window[1] + window[3], area[1] + area[3])
                    for item in items:
                        self.assertFalse(overlap(window, item))

    def test_known_limit_of_the_old_layout_is_gone(self):
        # Antes (sin escala) en 1024x768 la franja chocaba con el vocabulario
        area = (0, 0, 1024, 768 - TASKBAR)
        scale = ui_scale(1024, 768)
        _badge, strip, vocab = self.band_items(area, scale)
        self.assertFalse(overlap(strip, vocab))


if __name__ == "__main__":
    unittest.main()
