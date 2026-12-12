import unittest

from core.sounds import PRIORITY_HOLD, should_skip


class SoundPriorityTests(unittest.TestCase):
    def test_ok_is_silenced_right_after_a_ticket(self):
        self.assertTrue(should_skip("ok", 10.2, 10.0))

    def test_ok_plays_again_after_the_hold(self):
        self.assertFalse(should_skip("ok", 10.0 + PRIORITY_HOLD + 0.1, 10.0))

    def test_ok_plays_when_there_was_no_ticket(self):
        self.assertFalse(should_skip("ok", 10.0, None))

    def test_other_sounds_are_never_silenced(self):
        for name in ("wake", "error", "ticket", "freeze"):
            self.assertFalse(should_skip(name, 10.2, 10.0))


if __name__ == "__main__":
    unittest.main()