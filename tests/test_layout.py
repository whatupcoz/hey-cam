import re
import unittest
from pathlib import Path

from core import layout
from core.layout import (
    AMBIENT_HEIGHT,
    AMBIENT_WIDTH,
    BADGE_WIDTH,
    BOTTOM_RESERVE,
    GAP,
    TOP_BAND,
    fit_in_main,
    main_area,
    strip_position,
)
from core.placement import SCREEN_MARGIN, top_center, top_right

TASKBAR = 40
# Pantallas que pueden aparecer en un salón (ancho, alto), sin la barra de tareas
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
]
STRIP_W, STRIP_H = 440, 48
BADGE_H = 56


def area_of(width, height, left=0, top=0):
    return (left, top, width, height - TASKBAR)


def overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


def vocab_rect(area):
    x, y = top_right(area, AMBIENT_WIDTH)
    return x, y, AMBIENT_WIDTH, AMBIENT_HEIGHT


def badge_rect(area):
    return area[0] + SCREEN_MARGIN, area[1] + SCREEN_MARGIN, BADGE_WIDTH, BADGE_H


def inside_area(rect, area):
    x, y, w, h = rect
    left, top, aw, ah = area
    return x >= left and y >= top and x + w <= left + aw and y + h <= top + ah


class MainAreaTests(unittest.TestCase):
    def test_band_covers_the_vocabulary_widget(self):
        self.assertEqual(TOP_BAND, 172)
        self.assertGreater(TOP_BAND, SCREEN_MARGIN + AMBIENT_HEIGHT)

    def test_main_area_values(self):
        self.assertEqual(main_area((0, 0, 1920, 1040)), (0, 172, 1920, 844))

    def test_main_area_never_negative(self):
        self.assertEqual(main_area((0, 0, 800, 100))[3], 0)


class FitInMainTests(unittest.TestCase):
    def test_leaderboard_like_window_clears_the_band_on_every_size(self):
        for width, height in SIZES:
            area = area_of(width, height)
            want_w = min(int(area[2] * 0.62), 1100)
            want_h = min(int(area[3] * 0.80), 820)
            rect = fit_in_main(area, want_w, want_h)
            with self.subTest(size=(width, height)):
                self.assertGreaterEqual(rect[1], area[1] + TOP_BAND)
                self.assertTrue(inside_area(rect, area))
                self.assertFalse(overlap(rect, vocab_rect(area)))
                self.assertFalse(overlap(rect, badge_rect(area)))

    def test_choice_like_window_clears_the_band_on_every_size(self):
        for width, height in SIZES:
            area = area_of(width, height)
            rect = fit_in_main(
                area, min(int(area[2] * 0.8), 1500), 200, top_aligned=True
            )
            with self.subTest(size=(width, height)):
                self.assertEqual(rect[1], area[1] + TOP_BAND)
                self.assertEqual(rect[3], 200)
                self.assertTrue(inside_area(rect, area))
                self.assertFalse(overlap(rect, vocab_rect(area)))

    def test_centered_when_there_is_room(self):
        area = area_of(3840, 2160)
        x, y, w, h = fit_in_main(area, 1100, 820)
        self.assertEqual(x, (3840 - 1100) // 2)
        self.assertEqual(y, area[1] + (area[3] - 820) // 2)

    def test_shrinks_when_the_screen_is_low(self):
        area = area_of(1366, 768)  # alto útil 728
        _x, y, _w, h = fit_in_main(area, 900, 820)
        self.assertEqual(y, TOP_BAND)
        self.assertEqual(h, 728 - TOP_BAND - BOTTOM_RESERVE)

    def test_never_wider_than_the_screen(self):
        area = area_of(1280, 720)
        _x, _y, w, _h = fit_in_main(area, 5000, 100)
        self.assertEqual(w, 1280 - 2 * SCREEN_MARGIN)

    def test_tiny_screen_does_not_break(self):
        x, y, w, h = fit_in_main((0, 0, 400, 150), 300, 300)
        self.assertGreaterEqual(w, 1)
        self.assertGreaterEqual(h, 1)

    def test_second_screen_with_an_offset(self):
        base = fit_in_main(area_of(1920, 1080), 1100, 820)
        moved = fit_in_main(area_of(1920, 1080, left=1920, top=100), 1100, 820)
        self.assertEqual(moved[0], base[0] + 1920)
        self.assertEqual(moved[1], base[1] + 100)
        self.assertEqual(moved[2:], base[2:])


class StripPositionTests(unittest.TestCase):
    def test_wide_screens_keep_the_strip_centered(self):
        for width, height in [(3840, 2160), (2560, 1440), (1920, 1080)]:
            area = area_of(width, height)
            with self.subTest(size=(width, height)):
                self.assertEqual(
                    strip_position(area, STRIP_W), top_center(area, STRIP_W)
                )

    def test_strip_never_overlaps_vocabulary_or_badge_from_1280_wide(self):
        for width, height in SIZES:
            area = area_of(width, height)
            x, y = strip_position(area, STRIP_W)
            rect = (x, y, STRIP_W, STRIP_H)
            with self.subTest(size=(width, height)):
                self.assertFalse(overlap(rect, vocab_rect(area)))
                self.assertFalse(overlap(rect, badge_rect(area)))
                self.assertTrue(inside_area(rect, area))

    def test_narrow_screen_moves_the_strip_left(self):
        area = area_of(1366, 768)
        x, _y = strip_position(area, STRIP_W)
        self.assertLess(x, top_center(area, STRIP_W)[0])

    def test_known_limit_below_about_1250_px(self):
        # No caben insignia + franja + vocabulario: queda pegada a la insignia
        area = area_of(1024, 768)
        x, _y = strip_position(area, STRIP_W)
        self.assertEqual(x, SCREEN_MARGIN + BADGE_WIDTH + GAP)

    def test_second_screen_with_an_offset(self):
        base = strip_position(area_of(1366, 768), STRIP_W)
        moved = strip_position(area_of(1366, 768, left=1920), STRIP_W)
        self.assertEqual(moved[0], base[0] + 1920)
        self.assertEqual(moved[1], base[1])


class SourceInSyncTests(unittest.TestCase):
    """Las medidas de core/layout.py repiten las de la interfaz (que no se puede
    importar sin Qt): si alguien cambia una, este test avisa."""

    root = Path(__file__).resolve().parents[1]

    def _read(self, name):
        path = self.root / name
        if not path.exists():
            self.skipTest(f"{name} no está")
        return path.read_text(encoding="utf-8")

    def test_ambient_size(self):
        text = self._read("interface/vocabulary_display.py")
        match = re.search(r"^AMBIENT_SIZE = \((\d+), (\d+)\)", text, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(
            (int(match.group(1)), int(match.group(2))),
            (AMBIENT_WIDTH, AMBIENT_HEIGHT),
        )

    def test_badge_width(self):
        text = self._read("interface/hey_cam_badge.py")
        match = re.search(r"^CARD_W = (\d+)", text, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)), BADGE_WIDTH)


if __name__ == "__main__":
    unittest.main()
