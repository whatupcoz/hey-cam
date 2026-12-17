import sys
import unittest
import wave
from pathlib import Path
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


class ConfirmAndRunTests(unittest.TestCase):
    def setUp(self):
        sounds._last_priority = None

    def tearDown(self):
        sounds._last_priority = None

    def test_ticket_and_freeze_commands_sound_themselves(self):
        self.assertTrue(sounds.sounds_itself("tracker.tickets"))
        self.assertTrue(sounds.sounds_itself("tracker.freeze"))
        self.assertFalse(sounds.sounds_itself("tracker.unfreeze"))
        self.assertFalse(sounds.sounds_itself("timer.start"))

    def test_those_actions_are_real_commands(self):
        from core.command_processor import parse_command, set_tracker_students
        set_tracker_students([7])
        try:
            self.assertEqual(
                parse_command("three tickets to number seven").action,
                "tracker.tickets",
            )
            self.assertEqual(
                parse_command("freeze number seven").action, "tracker.freeze"
            )
        finally:
            set_tracker_students([])

    def test_a_normal_command_confirms_first(self):
        order = []
        result = sounds.confirm_and_run(
            "timer.start", lambda: order.append("run") or "done",
            lambda: order.append("ok"),
        )
        self.assertEqual(result, "done")
        self.assertEqual(order, ["ok", "run"])

    def test_a_ticket_command_confirms_after_running(self):
        order = []
        result = sounds.confirm_and_run(
            "tracker.tickets", lambda: order.append("run") or "done",
            lambda: order.append("ok"),
        )
        self.assertEqual(result, "done")
        self.assertEqual(order, ["run", "ok"])

    def test_the_confirmation_still_sounds_if_the_command_fails(self):
        order = []

        def broken():
            raise RuntimeError("boom")

        with self.assertRaises(RuntimeError):
            sounds.confirm_and_run(
                "tracker.freeze", broken, lambda: order.append("ok")
            )
        self.assertEqual(order, ["ok"])

    def test_with_a_ticket_only_the_ticket_sound_is_played(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake):
            sounds.confirm_and_run(
                "tracker.tickets",
                lambda: sounds.play("ticket"),
                lambda: sounds.play("ok"),
            )
        played = [Path(call.args[0]).stem for call in fake.PlaySound.call_args_list]
        self.assertEqual(played, ["ticket"])

    def test_if_nothing_was_applied_the_ok_still_sounds(self):
        fake = FakeWinsound()
        with patch.object(sounds, "winsound", fake):
            sounds.confirm_and_run(
                "tracker.tickets", lambda: None, lambda: sounds.play("ok"),
            )
        played = [Path(call.args[0]).stem for call in fake.PlaySound.call_args_list]
        self.assertEqual(played, ["ok"])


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