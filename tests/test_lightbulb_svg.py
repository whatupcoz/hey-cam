import xml.etree.ElementTree as ET
import unittest

from core.lightbulb_svg import ASPECT, SVG


class LightbulbSvgTests(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(SVG.encode("utf-8"))

    def test_it_is_a_valid_svg_with_a_view_box_and_no_fixed_size(self):
        self.assertTrue(self.root.tag.endswith("svg"))
        self.assertIn("viewBox", self.root.attrib)
        self.assertNotIn("width", self.root.attrib)
        self.assertNotIn("height", self.root.attrib)

    def test_only_drawing_shapes_no_scripts_or_links(self):
        tags = {element.tag.split("}")[-1] for element in self.root.iter()}
        self.assertEqual(tags, {"svg", "g", "path"})
        lowered = SVG.lower()
        for word in ("script", "href", "onload", "<image", "foreignobject"):
            self.assertNotIn(word, lowered)

    def test_it_is_small(self):
        self.assertLess(len(SVG), 8000)

    def test_aspect_matches_the_view_box(self):
        _, _, width, height = (float(v) for v in self.root.attrib["viewBox"].split())
        self.assertAlmostEqual(ASPECT, width / height, places=3)


if __name__ == "__main__":
    unittest.main()
