import json
import tempfile
import unittest
from pathlib import Path

from core.settings import DEFAULTS, Settings


class GroupsAnimationSettingTests(unittest.TestCase):
    def _load(self, content):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "settings.json"
        if content is not None:
            path.write_text(json.dumps(content), encoding="utf-8")
        settings = Settings(path)
        settings.load()
        return settings

    def test_the_default_is_random(self):
        self.assertEqual(DEFAULTS["groups_animation"], "random")
        self.assertEqual(self._load(None).get("groups_animation"), "random")

    def test_a_saved_choice_is_kept(self):
        for choice in ("random", "deal", "slide"):
            settings = self._load({"groups_animation": choice})
            self.assertEqual(settings.get("groups_animation"), choice)

    def test_a_wrong_value_falls_back_to_the_default(self):
        for bad in ("fast", 3, None, True, ["deal"]):
            settings = self._load({"groups_animation": bad})
            self.assertEqual(settings.get("groups_animation"), "random")

    def test_the_choice_survives_save_and_load(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "settings.json"
        settings = Settings(path)
        settings.set("groups_animation", "deal")
        self.assertTrue(settings.save())
        again = Settings(path)
        again.load()
        self.assertEqual(again.get("groups_animation"), "deal")


if __name__ == "__main__":
    unittest.main()
