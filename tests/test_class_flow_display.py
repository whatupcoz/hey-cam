import json
import tempfile
import unittest
from pathlib import Path

from core.settings import DEFAULTS, Settings


class ClassFlowDisplayTests(unittest.TestCase):
    def test_hidden_by_default(self):
        self.assertIs(DEFAULTS["show_class_flow_to_students"], False)

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            settings = Settings(path)
            settings.set("show_class_flow_to_students", True)
            self.assertTrue(settings.save())
            loaded = Settings(path)
            loaded.load()
            self.assertIs(loaded.get("show_class_flow_to_students"), True)

    def test_non_bool_is_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(
                json.dumps({"show_class_flow_to_students": "yes"}),
                encoding="utf-8",
            )
            settings = Settings(path)
            settings.load()
            self.assertIs(settings.get("show_class_flow_to_students"), False)

    def test_old_file_keeps_default(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({"sound_enabled": False}),
                            encoding="utf-8")
            settings = Settings(path)
            settings.load()
            self.assertIs(settings.get("show_class_flow_to_students"), False)


if __name__ == "__main__":
    unittest.main()
