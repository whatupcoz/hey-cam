import unittest

from core.layout import PANEL_FRAME_H, panel_rect, strip_band
from core.scale import ui_scale

START = (940, 660)


class PanelBelowStripTests(unittest.TestCase):
    def test_strip_band_at_normal_scale(self):
        self.assertEqual(strip_band(1.0), 70)

    def test_band_shrinks_with_the_screen(self):
        self.assertLess(strip_band(0.65), strip_band(1.0))

    def test_panel_starts_below_the_strip(self):
        for w, h in [(1920, 1080), (1707, 720), (1366, 768), (1024, 768)]:
            area = (0, 0, w, h - 40)
            reserve = strip_band(ui_scale(w, h))
            x, y, pw, ph = panel_rect(area, START, reserve)
            self.assertGreaterEqual(y, reserve, (w, h))
            self.assertLessEqual(y + ph + PANEL_FRAME_H, area[3], (w, h))

    def test_without_reserve_nothing_changes(self):
        area = (0, 0, 1920, 1040)
        self.assertEqual(panel_rect(area, START), panel_rect(area, START, 0))


if __name__ == "__main__":
    unittest.main()
