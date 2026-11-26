import unittest

from modules.timer.timer_logic import CountdownTimer


class FakeClock:
    """Reloj falso: el tiempo solo avanza cuando nosotros lo decimos."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class CountdownTimerTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.timer = CountdownTimer(duration=300, clock=self.clock)

    def test_starts_idle_with_full_duration(self):
        self.assertEqual(self.timer.state, CountdownTimer.IDLE)
        self.assertAlmostEqual(self.timer.remaining(), 300)

    def test_counts_down_while_running(self):
        self.timer.start()
        self.clock.advance(10)
        self.assertAlmostEqual(self.timer.remaining(), 290)

    def test_late_update_is_still_accurate(self):
        # Aunque la interfaz se demore 100 segundos en preguntar,
        # el cálculo sigue siendo correcto
        self.timer.start()
        self.clock.advance(100)
        self.assertAlmostEqual(self.timer.remaining(), 200)

    def test_pause_freezes_time(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.pause()
        self.clock.advance(50)
        self.assertEqual(self.timer.state, CountdownTimer.PAUSED)
        self.assertAlmostEqual(self.timer.remaining(), 290)

    def test_resume_continues_from_where_it_stopped(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.pause()
        self.clock.advance(50)
        self.timer.resume()
        self.clock.advance(5)
        self.assertAlmostEqual(self.timer.remaining(), 285)

    def test_finishes_at_zero(self):
        self.timer.set_duration(5)
        self.timer.start()
        self.clock.advance(6)
        self.assertEqual(self.timer.state, CountdownTimer.FINISHED)
        self.assertEqual(self.timer.remaining(), 0)

    def test_add_time_while_running(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.add_time(60)
        self.assertAlmostEqual(self.timer.remaining(), 350)

    def test_subtract_time_while_running(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.subtract_time(60)
        self.assertAlmostEqual(self.timer.remaining(), 230)

    def test_subtract_more_than_remaining_finishes(self):
        self.timer.set_duration(30)
        self.timer.start()
        self.timer.subtract_time(60)
        self.assertEqual(self.timer.state, CountdownTimer.FINISHED)
        self.assertEqual(self.timer.remaining(), 0)

    def test_add_time_while_paused(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.pause()
        self.timer.add_time(30)
        self.assertAlmostEqual(self.timer.remaining(), 320)

    def test_add_time_after_finish_allows_resume(self):
        self.timer.set_duration(5)
        self.timer.start()
        self.clock.advance(6)
        self.timer.add_time(10)
        self.assertEqual(self.timer.state, CountdownTimer.PAUSED)
        self.assertAlmostEqual(self.timer.remaining(), 10)

    def test_reset_returns_to_full_duration(self):
        self.timer.start()
        self.clock.advance(10)
        self.timer.reset()
        self.assertEqual(self.timer.state, CountdownTimer.IDLE)
        self.assertAlmostEqual(self.timer.remaining(), 300)

    def test_set_duration_updates_and_resets(self):
        self.timer.set_duration(60)
        self.assertEqual(self.timer.state, CountdownTimer.IDLE)
        self.assertAlmostEqual(self.timer.remaining(), 60)

    def test_invalid_duration_is_rejected(self):
        with self.assertRaises(ValueError):
            self.timer.set_duration(0)
        with self.assertRaises(ValueError):
            self.timer.set_duration(-5)


if __name__ == "__main__":
    unittest.main()