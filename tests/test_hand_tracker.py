import unittest

from core.hand_tracker import HandTracker


def feed(tracker, readings):
    """readings: [(tiempo, [numeros])]; devuelve [(tiempo, numero)] que contaron."""
    out = []
    for now, numbers in readings:
        out += [(now, n) for n in tracker.update(numbers, now)]
    return out


class HandTrackerTests(unittest.TestCase):
    def test_a_flash_does_not_count(self):
        tracker = HandTracker()
        self.assertEqual(feed(tracker, [(0.0, [3]), (0.2, [3]), (0.4, [])]), [])

    def test_a_card_held_long_enough_counts_once(self):
        tracker = HandTracker()
        readings = [(t / 10, [3]) for t in range(0, 30)]
        self.assertEqual(feed(tracker, readings), [(0.6, 3)])

    def test_a_missed_frame_does_not_cut_the_hold(self):
        tracker = HandTracker()
        readings = [(0.0, [3]), (0.2, [3]), (0.4, []), (0.6, [3]), (0.8, [3])]
        self.assertEqual([n for _, n in feed(tracker, readings)], [3])

    def test_a_long_gap_starts_the_hold_again(self):
        tracker = HandTracker()
        readings = [(0.0, [3]), (0.3, [3]), (1.0, [3]), (1.2, [3])]   # hueco de 0.7 s
        self.assertEqual(feed(tracker, readings), [])
        self.assertEqual([n for _, n in feed(tracker, [(1.7, [3])])], [3])

    def test_holding_the_card_does_not_count_twice(self):
        tracker = HandTracker()
        readings = [(t / 10, [3]) for t in range(0, 100)]
        self.assertEqual(len(feed(tracker, readings)), 1)

    def test_lowering_the_card_rearms_it(self):
        tracker = HandTracker()
        feed(tracker, [(t / 10, [3]) for t in range(0, 10)])
        feed(tracker, [(1.0 + t / 10, []) for t in range(0, 25)])    # baja la tarjeta
        again = feed(tracker, [(3.6 + t / 10, [3]) for t in range(0, 10)])
        self.assertEqual([n for _, n in again], [3])

    def test_a_short_lowering_does_not_rearm(self):
        tracker = HandTracker()
        feed(tracker, [(t / 10, [3]) for t in range(0, 10)])
        again = feed(tracker, [(1.0, []), (1.5, []), (1.6, [3]), (2.4, [3]), (3.0, [3])])
        self.assertEqual(again, [])

    def test_release_blocks_until_the_card_goes_down(self):
        tracker = HandTracker()
        feed(tracker, [(t / 10, [3]) for t in range(0, 10)])
        tracker.release(3)
        still = feed(tracker, [(1.0 + t / 10, [3]) for t in range(0, 30)])
        self.assertEqual(still, [])

    def test_release_before_counting_blocks_too(self):
        tracker = HandTracker()
        tracker.update([3], 0.0)
        tracker.release(3)
        self.assertEqual(feed(tracker, [(0.8, [3]), (1.2, [3])]), [])

    def test_two_students_are_independent_and_ordered(self):
        tracker = HandTracker()
        got = feed(tracker, [(0.0, [5, 2]), (0.4, [5, 2]), (0.7, [5, 2])])
        self.assertEqual(got, [(0.7, 2), (0.7, 5)])

    def test_reset_forgets_everything(self):
        tracker = HandTracker()
        feed(tracker, [(0.0, [3]), (0.4, [3]), (0.7, [3])])
        tracker.reset()
        self.assertEqual(feed(tracker, [(1.0, [3])]), [])


if __name__ == "__main__":
    unittest.main()
