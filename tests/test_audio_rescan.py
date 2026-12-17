import unittest

from core.audio_rescan import refresh_message, rescan_audio


class FakeSd:
    def __init__(self, fail=False):
        self.calls = []
        self.fail = fail

    def _terminate(self):
        self.calls.append("terminate")

    def _initialize(self):
        self.calls.append("initialize")
        if self.fail:
            raise RuntimeError("boom")


class RescanAudioTests(unittest.TestCase):
    def test_restarts_portaudio_between_before_and_after(self):
        sd = FakeSd()
        log = sd.calls
        ok = rescan_audio(
            sd, lambda: log.append("before"), lambda: log.append("after")
        )
        self.assertTrue(ok)
        self.assertEqual(log, ["before", "terminate", "initialize", "after"])

    def test_a_failure_returns_false_and_still_runs_after(self):
        sd = FakeSd(fail=True)
        log = sd.calls
        ok = rescan_audio(sd, None, lambda: log.append("after"))
        self.assertFalse(ok)
        self.assertEqual(log[-1], "after")

    def test_hooks_are_optional(self):
        self.assertTrue(rescan_audio(FakeSd()))

    def test_refresh_message_counts_and_pluralizes(self):
        self.assertEqual(refresh_message(1), "List updated: 1 microphone found")
        self.assertEqual(refresh_message(3), "List updated: 3 microphones found")


if __name__ == "__main__":
    unittest.main()
