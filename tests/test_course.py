import unittest

from core.class_plan import default_plan
from core.class_session import ClassSession, MasterClock
from core.course import (
    TOTAL_LESSONS,
    clamp_every,
    clamp_lesson,
    is_reward_lesson,
    lesson_text,
    next_lesson,
)
from core.tracker_store import TrackerError, TrackerStore


class FakeTime:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class CourseMathTests(unittest.TestCase):
    def test_lessons_stay_between_1_and_18(self):
        self.assertEqual(clamp_lesson(0), 1)
        self.assertEqual(clamp_lesson(25), TOTAL_LESSONS)
        self.assertEqual(clamp_lesson("7"), 7)
        self.assertEqual(clamp_lesson("abc"), 1)
        self.assertEqual(clamp_lesson(None), 1)

    def test_next_lesson_stops_at_the_last_one(self):
        self.assertEqual(next_lesson(4), 5)
        self.assertEqual(next_lesson(18), 18)

    def test_reward_every_two_classes_by_default(self):
        rewards = [n for n in range(1, 19) if is_reward_lesson(n)]
        self.assertEqual(rewards, [2, 4, 6, 8, 10, 12, 14, 16, 18])

    def test_reward_every_four_classes(self):
        rewards = [n for n in range(1, 19) if is_reward_lesson(n, 4)]
        self.assertEqual(rewards, [4, 8, 12, 16])

    def test_every_is_kept_in_range(self):
        self.assertEqual(clamp_every(0), 1)
        self.assertEqual(clamp_every(99), 18)
        self.assertEqual(clamp_every("x"), 2)

    def test_text_says_when_there_is_reward_time(self):
        self.assertEqual(lesson_text(3), "Clase 3 de 18")
        self.assertEqual(lesson_text(4), "Clase 4 de 18 · hoy hay Reward time")


class StoreLessonTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo 1")

    def tearDown(self):
        self.store.close()

    def test_starts_at_lesson_one_with_reward_every_two(self):
        self.assertEqual(self.store.lesson(self.class_id), 1)
        self.assertEqual(self.store.reward_every(), 2)

    def test_lesson_is_saved_per_group(self):
        other = self.store.add_class("Grupo 2")
        self.store.set_lesson(self.class_id, 7)
        self.assertEqual(self.store.lesson(self.class_id), 7)
        self.assertEqual(self.store.lesson(other), 1)

    def test_lesson_is_kept_in_range(self):
        self.store.set_lesson(self.class_id, 40)
        self.assertEqual(self.store.lesson(self.class_id), 18)

    def test_reward_every_is_saved(self):
        self.store.set_reward_every(4)
        self.assertEqual(self.store.reward_every(), 4)

    def test_unknown_group_is_rejected(self):
        with self.assertRaises(TrackerError):
            self.store.lesson(999)


class CompletedTests(unittest.TestCase):
    def make(self):
        fake = FakeTime()
        session = ClassSession(default_plan(), MasterClock(fake))
        session.start()
        return fake, session

    def test_running_out_of_time_completes_the_class(self):
        fake, session = self.make()
        fake.t += 10 * 3600
        session.tick()
        self.assertTrue(session.finished)
        self.assertTrue(session.completed)
        self.assertTrue(session.record()["completed"])

    def test_ending_early_does_not_complete_it(self):
        _, session = self.make()
        session.finish()
        self.assertTrue(session.finished)
        self.assertFalse(session.completed)

    def test_skipping_the_last_stage_completes_it(self):
        _, session = self.make()
        for _ in range(len(session.plan.stages)):
            session.next_stage()
        self.assertTrue(session.completed)

    def test_a_running_class_is_not_completed(self):
        _, session = self.make()
        self.assertFalse(session.completed)


if __name__ == "__main__":
    unittest.main()
