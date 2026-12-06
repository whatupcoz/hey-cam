import unittest

from core.layout import PANEL_FRAME_H, PANEL_FRAME_W, panel_rect

START = (940, 660)
TASKBAR = 40
# (ancho lógico, alto lógico) de pantallas posibles
SIZES = [
    (3840, 2160),
    (2560, 1440),
    (1920, 1080),
    (1707, 960),
    (1707, 720),   # 2560x1080 con escala de Windows 150%
    (1536, 864),
    (1366, 768),
    (1280, 720),
    (1024, 768),
]


def work_area(width, height):
    return 0, 0, width, height - TASKBAR


class PanelFitTests(unittest.TestCase):
    def test_big_screen_keeps_the_normal_size(self):
        x, y, w, h = panel_rect(work_area(1920, 1080), START)
        self.assertEqual((w, h), START)

    def test_never_bigger_than_the_normal_size(self):
        for size in SIZES:
            _, _, w, h = panel_rect(work_area(*size), START)
            self.assertLessEqual(w, START[0], size)
            self.assertLessEqual(h, START[1], size)

    def test_whole_window_fits_inside_the_work_area(self):
        for size in SIZES:
            area = work_area(*size)
            x, y, w, h = panel_rect(area, START)
            self.assertGreaterEqual(x, area[0], size)
            self.assertGreaterEqual(y, area[1], size)
            self.assertLessEqual(x + w + PANEL_FRAME_W, area[0] + area[2], size)
            self.assertLessEqual(y + h + PANEL_FRAME_H, area[1] + area[3], size)

    def test_wide_short_screen_does_not_touch_the_taskbar(self):
        # el caso de la laptop: 1707x720 lógicos con la barra de tareas
        area = work_area(1707, 720)
        x, y, w, h = panel_rect(area, START)
        self.assertLess(h, START[1])
        self.assertLessEqual(y + h + PANEL_FRAME_H, area[1] + area[3])

    def test_it_is_centered(self):
        area = work_area(1920, 1080)
        x, y, w, h = panel_rect(area, START)
        self.assertLessEqual(abs(x - (area[2] - (w + PANEL_FRAME_W)) // 2), 1)
        self.assertLessEqual(abs(y - (area[3] - (h + PANEL_FRAME_H)) // 2), 1)

    def test_second_monitor_offset_is_respected(self):
        area = (1920, 0, 1280, 720 - TASKBAR)
        x, y, w, h = panel_rect(area, START)
        self.assertGreaterEqual(x, 1920)
        self.assertLessEqual(x + w + PANEL_FRAME_W, 1920 + 1280)

    def test_tiny_area_never_gives_a_zero_size(self):
        _, _, w, h = panel_rect((0, 0, 10, 10), START)
        self.assertGreaterEqual(w, 1)
        self.assertGreaterEqual(h, 1)


if __name__ == "__main__":
    unittest.main()
