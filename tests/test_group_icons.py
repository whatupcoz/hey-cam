import unittest

from core.group_icons import MIN_ICON, group_icon_size, name_icon_size, name_indent
from core.icon_source import load_svg


class NameIconTests(unittest.TestCase):
    def test_the_icon_grows_with_the_letter_but_never_gets_tiny(self):
        self.assertGreater(name_icon_size(40), name_icon_size(20))
        self.assertEqual(name_icon_size(5), MIN_ICON)

    def test_the_name_always_clears_the_icon(self):
        for size in (6, 12, 24, 44, 64):
            self.assertGreater(name_indent(size), name_icon_size(size))


class GroupIconTests(unittest.TestCase):
    def test_it_fits_the_free_space(self):
        size = group_icon_size(400, 300)
        self.assertGreater(size, 0)
        self.assertLessEqual(size, 400)
        self.assertLessEqual(size, 300)

    def test_no_icon_when_there_is_no_room(self):
        self.assertEqual(group_icon_size(40, 300), 0)
        self.assertEqual(group_icon_size(400, 20), 0)
        self.assertEqual(group_icon_size(0, 0), 0)


class LucideFilesTests(unittest.TestCase):
    def test_the_icons_used_by_the_groups_exist_and_can_be_tinted(self):
        for name in ("user", "users", "book-open", "message-circle-more"):
            text = load_svg(name)
            self.assertIn("<svg", text)
            self.assertIn("currentColor", text)


if __name__ == "__main__":
    unittest.main()
