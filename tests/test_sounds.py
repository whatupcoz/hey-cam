import sys
import unittest
import wave
from unittest.mock import MagicMock, patch

from core import sounds


class FakeWinsound:
    SND_FILENAME = 1
    SND_ASYNC = 2

    def __init__(self, error=None):
        self.PlaySound = MagicMock(side_effect=error)


class SoundFilesTests(unittest.TestCase):
    def test_every_sound_has_a_wav_file(self):
        for name in sounds.SOUND_NAMES:
            with self.subTest(name=name):
                self.assertTrue(sounds.sound_path(name).exists())

    def test_wav_files_are_valid(self):
        for name in sounds.SOUND_NAMES:
            with self.subTest(name=name):
                with wave.open(str(sounds.sound_path(name)), "rb") as wav:
                    self.assertEqual(wav.getnchannels(), 1)
                    self.assertEqual(wav.getsampwidth(), 2)
                    self.assertGreater(wav.getnframes(), 0)


class NewSoundsTests(unittest.TestCase):
    def test_ticket_and_freeze_are_registered(self):
        self.assertIn("ticket", sounds.SOUND_NAMES)
        self.assertIn("freeze", sounds.SOUND_NAMES)
        self.assertIn("hand", sounds.SOUND_NAMES)

    def test_their_lengths_are_reasonable(self):
        limits = {"ticket": 2.0, "freeze": 3.2}
        for name, limit in limits.items():
            with self.subTest(name=name):
                with wave.open(str(sounds.sound_path(name)), "rb") as wav:
                    seconds = wav.getnframes() / wav.getframerate()
                self.assertGreater(seconds, 0.3)
                self.assertLessEqual(seconds, limit)

    def test_the_freeze_sound_is_cut_at_three_seconds(self):
        with wave.open(str(sounds.sound_path("freeze")), "rb") as wav:
            seconds = wav.getnframes() / wav.getframerate()
        self.assertAlmostEqual(seconds, 3.0, places=2)


class SoundForChangeTests(unittest.TestCase):
    def test_adding_tickets_or_freezes_makes_a_sound(self):
        self.assertEqual(sounds.sound_for_change("tickets", 1), "ticket")
        self.assertEqual(sounds.sound_for_change("tickets", 5), "ticket")
        self.assertEqual(sounds.sound_for_change("freezes", 1), "freeze")

    def test_removing_or_no_change_is_silent(self):
        self.assertIsNone(sounds.sound_for_change("tickets", -1))
        self.assertIsNone(sounds.sound_for_change("freezes", -1))
        self.assertIsNone(sounds.sound_for_change("tickets", 0))

    def test_an_unknown_kind_is_silent(self):
        self.assertIsNone(sounds.sound_for_change("stars", 1))

    def test_every_sound_it_returns_exists(self):
        for kind in ("tickets", "freezes"):
            self.assertIn(sounds.sound_for_change(kind, 1), sounds.SOUND_NAMES)


class PlayTests(unittest.TestCase):
    def test_unknown_sound_is_not_played(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake):
            self.assertFalse(sounds.play("no_existe"))
        fake.PlaySound.assert_not_called()

    def test_disabled_sound_is_not_played(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake):
            self.assertFalse(sounds.play("wake", enabled=False))
        fake.PlaySound.assert_not_called()

    def test_play_uses_the_wav_file_asynchronously(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake):
            self.assertTrue(sounds.play("wake"))
        fake.PlaySound.assert_called_once()
        path, flags = fake.PlaySound.call_args[0]
        self.assertTrue(path.endswith("wake.wav"))
        self.assertEqual(flags, fake.SND_FILENAME | fake.SND_ASYNC)

    def test_play_without_winsound_does_nothing(self):
        with patch.object(sounds, "winsound", None):
            self.assertFalse(sounds.play("wake"))

    def test_audio_error_is_ignored(self):
        fake = FakeWinsound(error=RuntimeError("sin audio"))
        with patch.object(sounds, "winsound", fake):
            self.assertFalse(sounds.play("ok"))

    def test_missing_file_is_ignored(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake), patch.object(
            sounds, "sound_path"
        ) as fake_path:
            fake_path.return_value.exists.return_value = False
            self.assertFalse(sounds.play("wake"))
        fake.PlaySound.assert_not_called()


class KeepAliveTests(unittest.TestCase):
    def setUp(self):
        sounds._keepalive_stream = None

    def tearDown(self):
        sounds._keepalive_stream = None

    def test_without_winsound_it_does_not_start(self):
        with patch.object(sounds, "winsound", None):
            self.assertFalse(sounds.start_keepalive())
        self.assertIsNone(sounds._keepalive_stream)

    def test_stop_without_stream_is_safe(self):
        sounds.stop_keepalive()
        self.assertIsNone(sounds._keepalive_stream)

    def test_failure_opening_the_output_is_ignored(self):
        fake_sd = MagicMock()
        fake_sd.OutputStream.side_effect = OSError("sin salida")
        with patch.object(sounds, "winsound", FakeWinsound()), patch.dict(
            sys.modules, {"sounddevice": fake_sd}
        ):
            self.assertFalse(sounds.start_keepalive())
        self.assertIsNone(sounds._keepalive_stream)

    def test_start_and_stop(self):
        fake_sd = MagicMock()
        stream = fake_sd.OutputStream.return_value
        with patch.object(sounds, "winsound", FakeWinsound()), patch.dict(
            sys.modules, {"sounddevice": fake_sd}
        ):
            self.assertTrue(sounds.start_keepalive())
            self.assertFalse(sounds.start_keepalive())  # ya estaba activo
            stream.start.assert_called_once()
            sounds.stop_keepalive()
            sounds.stop_keepalive()  # una segunda vez no hace nada
        stream.stop.assert_called_once()
        stream.close.assert_called_once()
        self.assertIsNone(sounds._keepalive_stream)

    def test_silence_callback_fills_with_zeros(self):
        buffer = MagicMock()
        sounds._keepalive_callback(buffer, 512, None, None)
        buffer.fill.assert_called_once_with(0)


if __name__ == "__main__":
    unittest.main()