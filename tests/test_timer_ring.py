import unittest

from core import timer_ring as tr


class FractionTests(unittest.TestCase):
    def test_full_half_and_empty(self):
        self.assertEqual(tr.ring_fraction(300, 300), 1.0)
        self.assertEqual(tr.ring_fraction(150, 300), 0.5)
        self.assertEqual(tr.ring_fraction(0, 300), 0.0)

    def test_it_never_leaves_the_range(self):
        self.assertEqual(tr.ring_fraction(400, 300), 1.0)   # sumaron tiempo
        self.assertEqual(tr.ring_fraction(-5, 300), 0.0)

    def test_a_bad_duration_gives_an_empty_ring(self):
        self.assertEqual(tr.ring_fraction(10, 0), 0.0)
        self.assertEqual(tr.ring_fraction(10, -3), 0.0)
        self.assertEqual(tr.ring_fraction(None, 300), 0.0)


class ArcTests(unittest.TestCase):
    def test_the_track_is_270_degrees_clockwise_from_the_bottom_left(self):
        start, span = tr.track_arc()
        self.assertEqual(start, 225 * 16)
        self.assertEqual(span, -270 * 16)

    def test_the_progress_is_a_part_of_the_track(self):
        start, span = tr.progress_arc(0.5)
        self.assertEqual(start, tr.track_arc()[0])
        self.assertEqual(span, -135 * 16)

    def test_a_full_progress_is_the_whole_track(self):
        self.assertEqual(tr.progress_arc(1.0), tr.track_arc())

    def test_an_empty_progress_has_no_length(self):
        self.assertEqual(tr.progress_arc(0.0)[1], 0)

    def test_the_progress_is_clamped(self):
        self.assertEqual(tr.progress_arc(5.0), tr.track_arc())
        self.assertEqual(tr.progress_arc(-1.0)[1], 0)


if __name__ == "__main__":
    unittest.main()
