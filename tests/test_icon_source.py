import unittest

from core import icon_source
from core.icon_source import IconError, colored_svg, icon_path, load_svg, tint_svg

ICON_NAMES = (
    "trophy",
    "users",
    "book-open",
    "settings",
    "audio-lines",
    "timer",
    "layers",
    "eye",
    "chevron-right",
    "chevron-down",
    "play",
    "pause",
    "rotate-ccw",
    "clock",
    "ticket",
    "ticket-star",
    "snowflake",
    "plus",
    "minus",
    "x",
    "pencil",
    "trash-2",
    "refresh-cw",
    "undo-2",
    "shuffle",
    "check",
    "arrow-right",
    "arrow-left-right",
    "eye-off",
    "info",
    "lock",
    "triangle-alert",
    "image",
    "star",
    "package",
    "arrow-left",
    "list",
    "file-text",
    "folder",
    "mail",
    "mic",
    "target",
    "rocket",
    "chart-column",
    "dumbbell",
    "flag",
    "calendar-check",
    "chevron-up",
    "monitor",
    "circle-question-mark",
    "minimize-2",
    "panel-left-close",
)


class IconPathTests(unittest.TestCase):
    def test_path_points_to_the_icons_folder(self):
        path = icon_path("trophy")
        self.assertEqual(path.name, "trophy.svg")
        self.assertEqual(path.parent.name, "icons")
        self.assertEqual(path.parent.parent.name, "assets")

    def test_invalid_names_are_rejected(self):
        for name in ("", "../secreto", "Trophy", "a b", "a/b", "a.svg"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    icon_path(name)


class LoadSvgTests(unittest.TestCase):
    def test_every_planned_icon_exists_and_can_be_tinted(self):
        for name in ICON_NAMES:
            with self.subTest(name=name):
                text = load_svg(name)
                self.assertIn("<svg", text)
                self.assertIn("currentColor", text)

    def test_every_svg_in_the_folder_is_readable(self):
        folder = icon_path("trophy").parent
        files = sorted(folder.glob("*.svg"))
        self.assertGreaterEqual(len(files), len(ICON_NAMES))
        for file in files:
            with self.subTest(file=file.name):
                self.assertIn("<svg", load_svg(file.stem))

    def test_missing_icon_raises_icon_error(self):
        with self.assertRaises(IconError):
            load_svg("no-existe")

    def test_icon_is_read_only_once(self):
        icon_source.load_svg.cache_clear()
        load_svg("trophy")
        load_svg("trophy")
        self.assertEqual(icon_source.load_svg.cache_info().hits, 1)


class TintTests(unittest.TestCase):
    def test_current_color_is_replaced(self):
        svg = '<svg stroke="currentColor"><path stroke="currentColor"/></svg>'
        self.assertEqual(
            tint_svg(svg, "#1F8A8A"),
            '<svg stroke="#1F8A8A"><path stroke="#1F8A8A"/></svg>',
        )

    def test_invalid_colors_are_rejected(self):
        for color in ("red", "#12", "#GGGGGG", "url(x)", "", '#FFFFFF" onload="x'):
            with self.subTest(color=color):
                with self.assertRaises(ValueError):
                    tint_svg("<svg/>", color)

    def test_colored_svg_has_the_requested_color_and_no_placeholder(self):
        text = colored_svg("timer", "#FAF6EC")
        self.assertIn("#FAF6EC", text)
        self.assertNotIn("currentColor", text)


if __name__ == "__main__":
    unittest.main()