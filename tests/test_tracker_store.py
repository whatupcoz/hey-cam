import tempfile
import unittest
from datetime import date
from pathlib import Path

from core.tracker_store import TrackerError, TrackerStore


class TrackerStoreTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo de prueba")
        self.store.add_students(
            self.class_id, ["Student A", "Student B", "Student C"]
        )

    def tearDown(self):
        self.store.close()

    def totals(self, number, class_id=None):
        rows = self.store.students(class_id or self.class_id)
        row = next(s for s in rows if s.number == number)
        return row.tickets, row.freezes

    # ----- Hands Up -----

    def test_hand_events_are_counted_per_student(self):
        self.store.log_hand_event(self.class_id, 1, "raised")
        self.store.log_hand_event(self.class_id, 1, "raised")
        self.store.log_hand_event(self.class_id, 1, "attended")
        self.store.log_hand_event(self.class_id, 3, "raised")
        counts = self.store.hand_event_counts(self.class_id)
        self.assertEqual(counts[1], {"raised": 2, "attended": 1, "camera": 0})
        self.assertEqual(counts[3], {"raised": 1, "attended": 0, "camera": 0})
        self.assertNotIn(2, counts)

    def test_hand_events_can_be_filtered_by_day(self):
        self.store.log_hand_event(self.class_id, 2, "raised")
        self.assertEqual(self.store.hand_event_counts(self.class_id, "2001-01-01"), {})
        today = self.store.hand_event_counts(self.class_id, date.today().isoformat())
        self.assertEqual(today[2]["raised"], 1)

    def test_hand_event_rejects_unknown_kind_and_student(self):
        with self.assertRaises(TrackerError):
            self.store.log_hand_event(self.class_id, 1, "waved")
        with self.assertRaises(TrackerError):
            self.store.log_hand_event(self.class_id, 99, "raised")

    def test_hand_events_remember_what_came_from_the_camera(self):
        self.store.log_hand_event(self.class_id, 1, "raised", "camera")
        self.store.log_hand_event(self.class_id, 1, "raised", "manual")
        self.store.log_hand_event(self.class_id, 1, "attended")
        counts = self.store.hand_event_counts(self.class_id)
        self.assertEqual(counts[1], {"raised": 2, "attended": 1, "camera": 1})
        with self.assertRaises(TrackerError):
            self.store.log_hand_event(self.class_id, 1, "raised", "telepathy")

    def test_hands_are_counted_only_since_the_class_started(self):
        self.assertIsNone(self.store.last_class_start(self.class_id))
        self.store.log_hand_event(self.class_id, 1, "raised")   # prueba antes de la clase
        self.store._db.execute("UPDATE hand_events SET created_at = '2000-01-01T00:00:00'")
        self.store.mark_class_start(self.class_id)
        start = self.store.last_class_start(self.class_id)
        self.assertIsNotNone(start)
        self.store.log_hand_event(self.class_id, 2, "raised")
        counts = self.store.hand_event_counts(self.class_id, since=start)
        self.assertNotIn(1, counts)
        self.assertEqual(counts[2]["raised"], 1)
        # sin 'since' se ven todas
        self.assertIn(1, self.store.hand_event_counts(self.class_id))

    def test_undo_removes_only_the_last_raise_of_that_student(self):
        self.store.log_hand_event(self.class_id, 2, "raised")
        self.store.log_hand_event(self.class_id, 2, "raised")
        self.store.log_hand_event(self.class_id, 3, "raised")
        self.assertTrue(self.store.undo_hand_raise(self.class_id, 2))
        counts = self.store.hand_event_counts(self.class_id)
        self.assertEqual(counts[2]["raised"], 1)
        self.assertEqual(counts[3]["raised"], 1)
        self.assertTrue(self.store.undo_hand_raise(self.class_id, 2))
        self.assertFalse(self.store.undo_hand_raise(self.class_id, 2))
        self.assertNotIn(2, self.store.hand_event_counts(self.class_id))

    def test_old_files_without_the_source_column_are_upgraded(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "old.db"
            store = TrackerStore(path)
            class_id = store.add_class("G")
            store.add_students(class_id, ["A"])
            store._db.execute("DROP TABLE hand_events")
            store._db.execute(
                "CREATE TABLE hand_events (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "class_id INTEGER NOT NULL, student_id INTEGER NOT NULL, "
                "kind TEXT NOT NULL, created_at TEXT NOT NULL)"
            )
            store._db.commit()
            store.close()
            store = TrackerStore(path)
            store.log_hand_event(class_id, 1, "raised", "camera")
            self.assertEqual(store.hand_event_counts(class_id)[1]["camera"], 1)
            store.close()

    def test_hand_events_do_not_touch_tickets(self):
        self.store.log_hand_event(self.class_id, 1, "attended")
        self.assertEqual(self.totals(1), (0, 0))

    # ----- grupos -----

    def test_rename_class(self):
        self.store.rename_class(self.class_id, "  Mi   grupo ")
        self.assertEqual(self.store.classes()[0].name, "Mi grupo")

    def test_rename_class_rejects_empty_name(self):
        with self.assertRaises(TrackerError):
            self.store.rename_class(self.class_id, "   ")

    def test_delete_class_hides_it_and_keeps_the_rest(self):
        other = self.store.add_class("Otro")
        self.store.set_active_class(other)
        self.store.delete_class(other)
        self.assertEqual([c.id for c in self.store.classes()], [self.class_id])
        self.assertEqual(self.store.active_class_id(), self.class_id)
        self.assertEqual(len(self.store.students(self.class_id)), 3)

    def test_the_last_class_cannot_be_deleted(self):
        with self.assertRaises(TrackerError):
            self.store.delete_class(self.class_id)
        self.assertEqual(len(self.store.classes()), 1)

    def test_deleted_class_stays_deleted_after_reopening(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "t.db"
            store = TrackerStore(path)
            first = store.add_class("A")
            second = store.add_class("B")
            store.delete_class(first)
            store.close()
            store = TrackerStore(path)
            self.assertEqual([c.id for c in store.classes()], [second])
            store.close()

    # ----- estudiantes -----

    def test_students_get_consecutive_numbers(self):
        rows = self.store.students(self.class_id)
        self.assertEqual([s.number for s in rows], [1, 2, 3])
        self.assertEqual([s.name for s in rows], ["Student A", "Student B", "Student C"])

    def test_blank_lines_and_extra_spaces_are_cleaned(self):
        added = self.store.add_students(self.class_id, ["  Student   D  ", "", "   "])
        self.assertEqual(added, 1)
        last = self.store.students(self.class_id)[-1]
        self.assertEqual((last.number, last.name), (4, "Student D"))

    def test_long_names_are_trimmed(self):
        self.store.add_students(self.class_id, ["x" * 100])
        self.assertEqual(len(self.store.students(self.class_id)[-1].name), 40)

    def test_numbers_are_never_reused(self):
        self.store.remove_student(self.class_id, 3)
        self.store.add_students(self.class_id, ["Student D"])
        numbers = [s.number for s in self.store.students(self.class_id)]
        self.assertEqual(numbers, [1, 2, 4])

    def test_removed_student_cannot_receive_anything(self):
        self.store.remove_student(self.class_id, 2)
        with self.assertRaises(TrackerError):
            self.store.give(self.class_id, 2, "tickets", 1)

    def test_rename_student(self):
        self.store.rename_student(self.class_id, 1, "  Student Z ")
        self.assertEqual(self.store.students(self.class_id)[0].name, "Student Z")
        with self.assertRaises(TrackerError):
            self.store.rename_student(self.class_id, 1, "   ")

    def test_unknown_student_class_and_kind_are_rejected(self):
        with self.assertRaises(TrackerError):
            self.store.give(self.class_id, 99, "tickets", 1)
        with self.assertRaises(TrackerError):
            self.store.give(999, 1, "tickets", 1)
        with self.assertRaises(TrackerError):
            self.store.give(self.class_id, 1, "puntos", 1)
        with self.assertRaises(TrackerError):
            self.store.students(999)

    # ----- tickets y congelamientos -----

    def test_tickets_accumulate(self):
        self.store.give(self.class_id, 1, "tickets", 3)
        result = self.store.give(self.class_id, 1, "tickets", 2)
        self.assertEqual(result.total, 5)
        self.assertEqual(self.totals(1), (5, 0))

    def test_amount_is_validated(self):
        for bad in (0, 11, -11, 1.5, True, "3"):
            with self.assertRaises(TrackerError):
                self.store.give(self.class_id, 1, "tickets", bad)

    def test_all_amounts_up_to_ten_work(self):
        self.store.give(self.class_id, 1, "tickets", 10)
        self.assertEqual(self.totals(1), (10, 0))

    def test_freezes_can_go_up_and_down(self):
        self.store.give(self.class_id, 1, "freezes", 2)
        self.store.give(self.class_id, 1, "freezes", -1)
        self.assertEqual(self.totals(1), (0, 1))

    def test_counters_never_go_below_zero(self):
        self.store.give(self.class_id, 1, "freezes", 1)
        result = self.store.give(self.class_id, 1, "freezes", -3)
        self.assertEqual((result.requested, result.applied, result.total), (-3, -1, 0))
        again = self.store.give(self.class_id, 1, "freezes", -1)
        self.assertEqual((again.applied, again.total, again.event_id), (0, 0, 0))
        self.assertEqual(self.totals(1), (0, 0))

    def test_tickets_and_freezes_are_independent(self):
        self.store.give(self.class_id, 1, "tickets", 4)
        self.store.give(self.class_id, 1, "freezes", 1)
        self.assertEqual(self.totals(1), (4, 1))

    def test_students_are_independent(self):
        self.store.give(self.class_id, 1, "tickets", 4)
        self.assertEqual(self.totals(2), (0, 0))

    # ----- deshacer -----

    def test_undo_reverses_actions_in_order(self):
        self.store.give(self.class_id, 1, "tickets", 3)
        self.store.give(self.class_id, 2, "freezes", 1)

        first = self.store.undo(self.class_id)
        self.assertEqual((first.number, first.kind), (2, "freezes"))
        self.assertEqual(self.totals(2), (0, 0))

        second = self.store.undo(self.class_id)
        self.assertEqual((second.number, second.kind), (1, "tickets"))
        self.assertEqual(self.totals(1), (0, 0))

        self.assertIsNone(self.store.undo(self.class_id))

    def test_undo_of_a_clamped_action_is_exact(self):
        self.store.give(self.class_id, 1, "freezes", 1)
        self.store.give(self.class_id, 1, "freezes", -3)  # solo restó 1
        self.store.undo(self.class_id)
        self.assertEqual(self.totals(1), (0, 1))

    def test_last_event_follows_undo(self):
        self.assertIsNone(self.store.last_event(self.class_id))
        self.store.give(self.class_id, 1, "tickets", 3)
        self.store.give(self.class_id, 2, "tickets", 5)
        self.assertEqual(self.store.last_event(self.class_id).number, 2)
        self.store.undo(self.class_id)
        last = self.store.last_event(self.class_id)
        self.assertEqual((last.number, last.applied, last.total), (1, 3, 3))

    # ----- grupos y periodos -----

    def test_classes_are_independent(self):
        other = self.store.add_class("Otro grupo")
        self.store.add_students(other, ["Student X"])
        self.store.give(other, 1, "tickets", 7)
        self.assertEqual(self.totals(1, other), (7, 0))
        self.assertEqual(self.totals(1), (0, 0))
        self.store.undo(other)
        self.assertEqual(self.totals(1, other), (0, 0))

    def test_active_class(self):
        other = self.store.add_class("Otro grupo")
        self.assertEqual(self.store.active_class_id(), self.class_id)
        self.store.set_active_class(other)
        self.assertEqual(self.store.active_class_id(), other)
        with self.assertRaises(TrackerError):
            self.store.set_active_class(999)

    def test_no_classes_means_no_active_class(self):
        empty = TrackerStore(":memory:")
        self.assertIsNone(empty.active_class_id())
        empty.close()

    def test_new_period_resets_totals_but_keeps_students(self):
        self.store.give(self.class_id, 1, "tickets", 5)
        self.assertEqual(self.store.new_period(self.class_id), 2)
        self.assertEqual(self.totals(1), (0, 0))
        self.assertEqual(len(self.store.students(self.class_id)), 3)
        self.assertIsNone(self.store.undo(self.class_id))  # no toca el periodo anterior
        self.store.give(self.class_id, 1, "tickets", 2)
        self.assertEqual(self.totals(1), (2, 0))


class TrackerFileTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_data_survives_closing_and_reopening(self):
        path = self.folder / "datos" / "tracker.db"
        store = TrackerStore(path)
        class_id = store.add_class("Grupo")
        store.add_students(class_id, ["Student A"])
        store.give(class_id, 1, "tickets", 6)
        store.give(class_id, 1, "freezes", 2)
        store.close()

        reopened = TrackerStore(path)
        row = reopened.students(class_id)[0]
        self.assertEqual((row.name, row.tickets, row.freezes), ("Student A", 6, 2))
        reopened.close()

    def test_backup_has_the_same_data(self):
        store = TrackerStore(self.folder / "tracker.db")
        class_id = store.add_class("Grupo")
        store.add_students(class_id, ["Student A"])
        store.give(class_id, 1, "tickets", 4)
        copy_path = self.folder / "respaldos" / "copia.db"
        store.backup_to(copy_path)
        store.close()

        copy = TrackerStore(copy_path)
        self.assertEqual(copy.students(class_id)[0].tickets, 4)
        copy.close()

    def test_a_corrupt_file_is_reported(self):
        path = self.folder / "tracker.db"
        path.write_bytes(b"esto no es una base de datos " * 50)
        with self.assertRaises(TrackerError):
            TrackerStore(path)


if __name__ == "__main__":
    unittest.main()