import importlib.util
import tempfile
import unittest
from pathlib import Path

from core import fonts


class FontFilesTests(unittest.TestCase):
    def test_the_packaged_fonts_exist(self):
        names = [path.name for path in fonts.font_files()]
        self.assertEqual(names, list(fonts.FILES))

    def test_the_license_travels_with_the_fonts(self):
        license_file = fonts.fonts_folder() / "OFL.txt"
        self.assertTrue(license_file.is_file())
        self.assertIn("SIL OPEN FONT LICENSE", license_file.read_text(encoding="utf-8"))

    def test_missing_files_are_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "Nunito-Regular.ttf").write_bytes(b"x")
            found = fonts.font_files(Path(folder))
            self.assertEqual([p.name for p in found], ["Nunito-Regular.ttf"])

    def test_an_empty_folder_gives_no_fonts(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(fonts.font_files(Path(folder)), [])

    def test_the_names(self):
        self.assertEqual(fonts.FAMILY, "Nunito")
        self.assertEqual(fonts.FALLBACK_FAMILY, "Segoe UI")

    @unittest.skipUnless(
        importlib.util.find_spec("fontTools"),
        "fontTools no esta instalado (solo hace falta para esta revision)",
    )
    def test_the_fonts_have_the_family_and_the_spanish_letters(self):
        from fontTools.ttLib import TTFont

        for path in fonts.font_files():
            font = TTFont(str(path))
            family = font["name"].getDebugName(1)
            self.assertEqual(family, fonts.FAMILY)
            cmap = font.getBestCmap()
            for char in "ñáéíóúüÑ¿¡":
                self.assertIn(ord(char), cmap, f"{char} falta en {path.name}")


if __name__ == "__main__":
    unittest.main()
