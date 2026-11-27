import unittest

from core.command_processor import Command
from interface.command_actions import execute_timer_command
from modules.timer.timer_logic import CountdownTimer


class FakeTimerWidget:
    """Imita lo mínimo del panel del timer, sin ventanas."""

    def __init__(self):
        self.timer = CountdownTimer(duration=300)

    def refresh(self):
        pass

    def reset(self):
        self.timer.reset()

    def change_time(self, delta_seconds):
        if delta_seconds > 0:
            self.timer.add_time(delta_seconds)
        else:
            self.timer.subtract_time(-delta_seconds)


class ExecuteTimerCommandTests(unittest.TestCase):
    def test_start_with_sets_the_duration_and_starts(self):
        widget = FakeTimerWidget()
        message = execute_timer_command(widget, Command("timer.start_with", 120))
        self.assertEqual(widget.timer.state, CountdownTimer.RUNNING)
        self.assertEqual(widget.timer.duration, 120)
        self.assertAlmostEqual(widget.timer.remaining(), 120, delta=1)
        self.assertIn("2 min", message)

    def test_start_with_restarts_a_running_timer(self):
        widget = FakeTimerWidget()
        widget.timer.start()
        execute_timer_command(widget, Command("timer.start_with", 60))
        self.assertEqual(widget.timer.state, CountdownTimer.RUNNING)
        self.assertEqual(widget.timer.duration, 60)


if __name__ == "__main__":
    unittest.main()