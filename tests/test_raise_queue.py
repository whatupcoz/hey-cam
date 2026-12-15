import unittest

from core.raise_queue import COMPACT_LIMIT, RaiseQueue


def queue_of(*numbers):
    queue = RaiseQueue()
    for number in numbers:
        queue.add(number)
    return queue


class OrderTests(unittest.TestCase):
    def test_keeps_the_order_of_arrival(self):
        self.assertEqual(queue_of(7, 12, 5).numbers(), [7, 12, 5])

    def test_repeat_keeps_the_first_place(self):
        queue = queue_of(7, 12)
        self.assertFalse(queue.add(7))
        self.assertEqual(queue.numbers(), [7, 12])
        self.assertEqual(queue.position(7), 1)

    def test_add_reports_new_students(self):
        queue = RaiseQueue()
        self.assertTrue(queue.add(3))
        self.assertTrue(queue.add("4"))       # llega como texto desde la voz o la UI
        self.assertEqual(queue.numbers(), [3, 4])

    def test_numbers_is_a_copy(self):
        queue = queue_of(1, 2)
        queue.numbers().append(9)
        self.assertEqual(queue.numbers(), [1, 2])


class LeavingTests(unittest.TestCase):
    def test_next_takes_the_first(self):
        queue = queue_of(7, 12, 5)
        self.assertEqual(queue.next(), 7)
        self.assertEqual(queue.numbers(), [12, 5])
        self.assertEqual(queue.first(), 12)

    def test_next_on_an_empty_queue(self):
        self.assertIsNone(RaiseQueue().next())

    def test_remove(self):
        queue = queue_of(7, 12, 5)
        self.assertTrue(queue.remove(12))
        self.assertEqual(queue.numbers(), [7, 5])
        self.assertFalse(queue.remove(12))

    def test_clear_counts_who_was_waiting(self):
        queue = queue_of(7, 12, 5)
        self.assertEqual(queue.clear(), 3)
        self.assertEqual(len(queue), 0)
        self.assertEqual(queue.clear(), 0)

    def test_someone_attended_can_raise_again_at_the_end(self):
        queue = queue_of(7, 12)
        queue.next()
        queue.add(7)
        self.assertEqual(queue.numbers(), [12, 7])


class ViewTests(unittest.TestCase):
    def test_compact_view_shows_two_and_counts_the_rest(self):
        queue = queue_of(1, 2, 3, 4, 5)
        shown, extra = queue.view()
        self.assertEqual(shown, [1, 2])
        self.assertEqual(extra, 3)
        self.assertEqual(COMPACT_LIMIT, 2)

    def test_small_queue_has_no_extra(self):
        self.assertEqual(queue_of(4, 9).view(), ([4, 9], 0))
        self.assertEqual(queue_of(4).view(), ([4], 0))
        self.assertEqual(RaiseQueue().view(), ([], 0))

    def test_position_and_membership(self):
        queue = queue_of(7, 12)
        self.assertEqual(queue.position(12), 2)
        self.assertEqual(queue.position(99), 0)
        self.assertIn(7, queue)
        self.assertNotIn(99, queue)

    def test_drop_missing_after_a_group_change(self):
        queue = queue_of(7, 12, 5)
        self.assertEqual(queue.drop_missing([5, 7, 8]), 1)
        self.assertEqual(queue.numbers(), [7, 5])


if __name__ == "__main__":
    unittest.main()
