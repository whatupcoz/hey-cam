import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core.settings import DEFAULTS, Settings, default_settings_path


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)
        self.path = self.folder / "HeyCam" / "settings.json"

    def tearDown(self):
        self._tmp.cleanup()

    def write_raw(self, text):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(text, encoding="utf-8")

    def test_missing_file_uses_defaults(self):
        settings = Settings(self.path)
        settings.load()
        self.assertEqual(settings.data, DEFAULTS)
        self.assertIsNone(settings.problem)

    def test_save_and_load_round_trip(self):
        settings = Settings(self.path)
        settings.set("microphone", "Micrófono (HyperX SoloCast)")
        settings.set("always_on_top", True)
        settings.set("sound_enabled", False)
        settings.set("window", {"x": 100, "y": 50, "width": 400, "height": 600})
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertEqual(loaded.get("microphone"), "Micrófono (HyperX SoloCast)")
        self.assertTrue(loaded.get("always_on_top"))
        self.assertFalse(loaded.get("sound_enabled"))
        self.assertEqual(
            loaded.get("window"), {"x": 100, "y": 50, "width": 400, "height": 600}
        )

    def test_save_creates_missing_folders(self):
        self.assertFalse(self.path.parent.exists())
        self.assertTrue(Settings(self.path).save())
        self.assertTrue(self.path.exists())

    def test_no_temp_file_left_after_save(self):
        Settings(self.path).save()
        self.assertEqual(os.listdir(self.path.parent), ["settings.json"])

    def test_corrupted_json_uses_defaults(self):
        self.write_raw("{esto no es json")
        settings = Settings(self.path)
        settings.load()
        self.assertEqual(settings.data, DEFAULTS)
        self.assertIsNotNone(settings.problem)

    def test_json_that_is_not_an_object_uses_defaults(self):
        self.write_raw("[1, 2, 3]")
        settings = Settings(self.path)
        settings.load()
        self.assertEqual(settings.data, DEFAULTS)
        self.assertIsNotNone(settings.problem)

    def test_wrong_types_are_ignored(self):
        self.write_raw(
            '{"microphone": 123, "always_on_top": "yes", "sound_enabled": 1}'
        )
        settings = Settings(self.path)
        settings.load()
        self.assertEqual(settings.get("microphone"), "")
        self.assertFalse(settings.get("always_on_top"))
        self.assertTrue(settings.get("sound_enabled"))

    def test_partial_file_keeps_defaults_for_the_rest(self):
        self.write_raw('{"microphone": "Mi micrófono"}')
        settings = Settings(self.path)
        settings.load()
        self.assertEqual(settings.get("microphone"), "Mi micrófono")
        self.assertEqual(settings.get("window"), DEFAULTS["window"])
        self.assertFalse(settings.get("always_on_top"))

    def test_invalid_window_values_fall_back_to_defaults(self):
        self.write_raw(
            '{"window": {"x": "izquierda", "y": 10, "width": -5, "height": 0}}'
        )
        settings = Settings(self.path)
        settings.load()
        window = settings.get("window")
        self.assertIsNone(window["x"])
        self.assertEqual(window["y"], 10)
        self.assertEqual(window["width"], DEFAULTS["window"]["width"])
        self.assertEqual(window["height"], DEFAULTS["window"]["height"])

    def test_boolean_is_not_accepted_as_a_number(self):
        self.write_raw('{"window": {"x": true, "width": true}}')
        settings = Settings(self.path)
        settings.load()
        window = settings.get("window")
        self.assertIsNone(window["x"])
        self.assertEqual(window["width"], DEFAULTS["window"]["width"])

    def test_unknown_key_is_rejected(self):
        settings = Settings(self.path)
        with self.assertRaises(KeyError):
            settings.set("opcion_inventada", 1)

    def test_get_returns_a_copy(self):
        settings = Settings(self.path)
        settings.get("window")["width"] = 999
        self.assertEqual(settings.get("window")["width"], DEFAULTS["window"]["width"])

    def test_save_failure_returns_false_and_reports_problem(self):
        # Una carpeta no se puede crear dentro de un archivo
        blocker = self.folder / "bloqueo"
        blocker.write_text("x", encoding="utf-8")
        settings = Settings(blocker / "sub" / "settings.json")
        self.assertFalse(settings.save())
        self.assertIsNotNone(settings.problem)
    
    def test_compact_defaults_to_false_and_round_trips(self):
        settings = Settings(self.path)
        settings.load()
        self.assertFalse(settings.get("compact"))
        settings.set("compact", True)
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertTrue(loaded.get("compact"))
    
    def test_tracker_state_round_trips_and_bad_values_are_ignored(self):
        settings = Settings(self.path)
        state = {"visible": True, "expanded": True, "x": 40, "y": 60}
        settings.set("tracker", state)
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertEqual(loaded.get("tracker"), state)

        self.write_raw('{"tracker": {"visible": "si", "x": "izquierda", "y": 5}}')
        bad = Settings(self.path)
        bad.load()
        self.assertEqual(
            bad.get("tracker"),
            {"visible": False, "expanded": False, "x": None, "y": 5},
        )

    def test_classroom_screen_round_trips_and_bad_values_are_ignored(self):
        settings = Settings(self.path)
        settings.set("classroom_screen", r"\\.\DISPLAY2")
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertEqual(loaded.get("classroom_screen"), r"\\.\DISPLAY2")

        self.write_raw('{"classroom_screen": 5}')
        bad = Settings(self.path)
        bad.load()
        self.assertEqual(bad.get("classroom_screen"), "")

    def test_vocabulary_widget_position_round_trips_and_bad_values_are_ignored(self):
        settings = Settings(self.path)
        self.assertIsNone(settings.get("vocabulary_widget"))
        settings.set("vocabulary_widget", {"cx": 960.5, "top": 24.0})
        self.assertTrue(settings.save())

        loaded = Settings(self.path)
        loaded.load()
        self.assertEqual(loaded.get("vocabulary_widget"), {"cx": 960.5, "top": 24.0})

        bad_files = (
            '{"vocabulary_widget": 5}',
            '{"vocabulary_widget": {"cx": "a", "top": 1}}',
            '{"vocabulary_widget": {"cx": 1}}',
            '{"vocabulary_widget": {"cx": true, "top": 1}}',
        )
        for text in bad_files:
            self.write_raw(text)
            broken = Settings(self.path)
            broken.load()
            self.assertIsNone(broken.get("vocabulary_widget"), text)

    def test_default_path_is_in_heycam_folder(self):
        with mock.patch.dict(os.environ, {"APPDATA": str(self.folder)}):
            self.assertEqual(
                default_settings_path(), self.folder / "HeyCam" / "settings.json"
            )


if __name__ == "__main__":
    unittest.main()