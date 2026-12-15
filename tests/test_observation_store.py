import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.observation_store import ObservationStore, ObservationStoreError
from core.observations import Objective, ObservationError, new_observation

PAST = Objective("PAST", "Past verbs")


def note(number, code="P", modifier="plus", lesson=4, stage=None,
         objectives=(), aspect=""):
    return new_observation(number, code, modifier, lesson, stage=stage,
                           objectives=objectives, aspect=aspect)


class ObjectiveStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = ObservationStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_objectives_are_saved_per_group_and_lesson(self):
        self.store.set_objectives(1, 4, [("past", "Past verbs")])
        self.store.set_objectives(2, 4, [("be", "Verb to be")])
        self.assertEqual(self.store.objectives(1, 4), [PAST])
        self.assertEqual(self.store.objectives(2, 4), [Objective("BE", "Verb to be")])
        self.assertEqual(self.store.objectives(1, 5), [])

    def test_saving_again_replaces_and_empty_clears(self):
        self.store.set_objectives(1, 4, [("past", "Past verbs"), ("be", "")])
        self.store.set_objectives(1, 4, [("be", "Verb to be")])
        self.assertEqual(self.store.objectives(1, 4), [Objective("BE", "Verb to be")])
        self.store.set_objectives(1, 4, [])
        self.assertEqual(self.store.objectives(1, 4), [])

    def test_invalid_objectives_change_nothing(self):
        self.store.set_objectives(1, 4, [("past", "Past verbs")])
        with self.assertRaises(ObservationError):
            self.store.set_objectives(1, 4, [("sp", "Spanish")])
        self.assertEqual(self.store.objectives(1, 4), [PAST])

    def test_lesson_is_kept_in_range(self):
        self.store.set_objectives(1, 40, [("past", "Past verbs")])
        self.assertEqual(self.store.objectives(1, 18), [PAST])

    def test_planned_lessons(self):
        self.store.set_objectives(1, 4, [("past", "Past verbs")])
        self.store.set_objectives(1, 2, [("be", "Verb to be")])
        plan = self.store.planned_lessons(1)
        self.assertEqual(sorted(plan), [2, 4])
        self.assertEqual(plan[4], [PAST])


class ObservationStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = ObservationStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_notes_come_back_in_order_with_their_data(self):
        self.store.add(1, 1, note(3, "PAST", "minus", stage="Free Practice",
                                  objectives=[PAST], aspect="PR"))
        self.store.add(1, 1, note(5, "SP", "minus"))
        notes = self.store.observations(1)
        self.assertEqual([n.number for n in notes], [3, 5])
        first = notes[0]
        self.assertEqual((first.code, first.aspect, first.modifier),
                         ("PAST", "PR", "minus"))
        self.assertEqual(first.stage, "Free Practice")
        self.assertTrue(first.created_at)   # la hora se pone sola

    def test_notes_since_a_moment_leave_out_the_earlier_ones(self):
        early = new_observation(1, "P", "plus", 4, created_at="2026-12-15T13:35:00")
        late = new_observation(2, "P", "plus", 4, created_at="2026-12-15T14:30:00")
        self.store.add(1, 1, early)
        self.store.add(1, 1, late)
        since = self.store.observations(1, since="2026-12-15T14:00:00")
        self.assertEqual([n.number for n in since], [2])
        self.assertEqual(len(self.store.observations(1)), 2)

    def test_note_without_stage_stays_without_stage(self):
        self.store.add(1, 1, note(2))
        self.assertIsNone(self.store.observations(1)[0].stage)

    def test_filters_by_group_period_and_lesson(self):
        self.store.add(1, 1, note(1, lesson=4))
        self.store.add(1, 1, note(2, lesson=5))
        self.store.add(1, 2, note(3, lesson=4))
        self.store.add(2, 1, note(4, lesson=4))
        self.assertEqual([n.number for n in self.store.observations(1)], [1, 2, 3])
        self.assertEqual(
            [n.number for n in self.store.observations(1, period=1, lesson=4)], [1]
        )
        self.assertEqual([n.number for n in self.store.observations(2)], [4])

    def test_undo_hides_the_last_note_of_that_group(self):
        self.store.add(1, 1, note(1))
        self.store.add(2, 1, note(9))
        self.store.add(1, 1, note(2))
        undone = self.store.undo_last(1)
        self.assertEqual(undone.number, 2)
        self.assertEqual([n.number for n in self.store.observations(1)], [1])
        self.assertEqual([n.number for n in self.store.observations(2)], [9])

    def test_undo_with_nothing_returns_none(self):
        self.assertIsNone(self.store.undo_last(1))


class FileTests(unittest.TestCase):
    def test_data_survives_closing_and_opening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "observations.db"
            store = ObservationStore(path)
            store.set_objectives(1, 4, [("past", "Past verbs")])
            store.add(1, 1, note(7))
            store.close()
            again = ObservationStore(path)
            self.assertEqual(again.objectives(1, 4), [PAST])
            self.assertEqual([n.number for n in again.observations(1)], [7])
            again.close()

    def test_file_from_a_newer_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "observations.db"
            db = sqlite3.connect(str(path))
            db.execute("PRAGMA user_version = 99")
            db.close()
            with self.assertRaises(ObservationStoreError):
                ObservationStore(path)


if __name__ == "__main__":
    unittest.main()