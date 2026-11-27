import dataclasses
import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.grouping import HIGH, LOW, MEDIUM, NONE
from core.tracker_store import StudentRow, TrackerError, TrackerStore

DAY = "2026-12-05"


class LevelTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo de prueba")
        self.store.add_students(
            self.class_id, ["Student A", "Student B", "Student C", "Student D"]
        )

    def tearDown(self):
        self.store.close()

    def test_levels_default_to_none(self):
        self.assertEqual(
            self.store.levels(self.class_id), {1: NONE, 2: NONE, 3: NONE, 4: NONE}
        )

    def test_set_and_change_level(self):
        self.store.set_level(self.class_id, 1, HIGH)
        self.store.set_level(self.class_id, 2, LOW)
        self.assertEqual(self.store.levels(self.class_id)[1], HIGH)
        self.store.set_level(self.class_id, 1, MEDIUM)
        self.assertEqual(self.store.levels(self.class_id)[1], MEDIUM)
        self.assertEqual(self.store.levels(self.class_id)[2], LOW)

    def test_setting_none_clears_the_level(self):
        self.store.set_level(self.class_id, 1, HIGH)
        self.store.set_level(self.class_id, 1, NONE)
        self.assertEqual(self.store.levels(self.class_id)[1], NONE)

    def test_invalid_level_and_unknown_student(self):
        with self.assertRaises(TrackerError):
            self.store.set_level(self.class_id, 1, "genio")
        with self.assertRaises(TrackerError):
            self.store.set_level(self.class_id, 99, HIGH)

    def test_removed_students_are_not_listed(self):
        self.store.set_level(self.class_id, 3, LOW)
        self.store.remove_student(self.class_id, 3)
        self.assertNotIn(3, self.store.levels(self.class_id))

    def test_levels_are_not_part_of_the_student_rows(self):
        names = [field.name for field in dataclasses.fields(StudentRow)]
        self.assertEqual(names, ["number", "name", "tickets", "freezes"])

    def test_levels_are_per_class(self):
        other = self.store.add_class("Otro grupo")
        self.store.add_students(other, ["Student X"])
        self.store.set_level(other, 1, HIGH)
        self.assertEqual(self.store.levels(self.class_id)[1], NONE)
        self.assertEqual(self.store.levels(other), {1: HIGH})


class AbsenceTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo de prueba")
        self.store.add_students(
            self.class_id, ["Student A", "Student B", "Student C", "Student D"]
        )

    def tearDown(self):
        self.store.close()

    def test_nobody_is_absent_by_default(self):
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [])

    def test_set_absent_replaces_the_list_for_that_day(self):
        self.store.set_absent(self.class_id, [4, 2], DAY)
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [2, 4])
        self.store.set_absent(self.class_id, [3], DAY)
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [3])
        self.store.set_absent(self.class_id, [], DAY)
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [])

    def test_duplicates_in_the_absent_list_are_ignored(self):
        self.store.set_absent(self.class_id, [2, 2, 2], DAY)
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [2])

    def test_days_are_independent(self):
        self.store.set_absent(self.class_id, [1], "2026-12-05")
        self.store.set_absent(self.class_id, [2], "2026-12-12")
        self.assertEqual(self.store.absent_numbers(self.class_id, "2026-12-05"), [1])
        self.assertEqual(self.store.absent_numbers(self.class_id, "2026-12-12"), [2])

    def test_unknown_student_is_rejected_and_nothing_changes(self):
        self.store.set_absent(self.class_id, [1], DAY)
        with self.assertRaises(TrackerError):
            self.store.set_absent(self.class_id, [99], DAY)
        self.assertEqual(self.store.absent_numbers(self.class_id, DAY), [1])

    def test_present_levels_exclude_absent_students(self):
        self.store.set_level(self.class_id, 1, HIGH)
        self.store.set_level(self.class_id, 2, LOW)
        self.store.set_absent(self.class_id, [2], DAY)
        self.assertEqual(
            self.store.present_levels(self.class_id, DAY),
            {1: HIGH, 3: NONE, 4: NONE},
        )


class GroupingHistoryTests(unittest.TestCase):
    FIRST = [[1, 2], [3, 4], [5, 6]]
    SECOND = [[1, 3], [2, 5], [4, 6]]
    THIRD = [[1, 4], [2, 6], [3, 5]]

    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo de prueba")
        self.store.add_students(self.class_id, [f"Student {n}" for n in "ABCDEF"])

    def tearDown(self):
        self.store.close()

    def test_history_is_oldest_first(self):
        self.store.save_grouping(self.class_id, self.FIRST)
        self.store.save_grouping(self.class_id, self.SECOND)
        self.assertEqual(
            self.store.grouping_history(self.class_id), [self.FIRST, self.SECOND]
        )

    def test_history_limit_keeps_the_most_recent(self):
        for arrangement in (self.FIRST, self.SECOND, self.THIRD):
            self.store.save_grouping(self.class_id, arrangement)
        self.assertEqual(
            self.store.grouping_history(self.class_id, limit=2),
            [self.SECOND, self.THIRD],
        )

    def test_history_belongs_to_the_current_period(self):
        self.store.save_grouping(self.class_id, self.FIRST)
        self.store.new_period(self.class_id)
        self.assertEqual(self.store.grouping_history(self.class_id), [])
        self.store.save_grouping(self.class_id, self.SECOND)
        self.assertEqual(self.store.grouping_history(self.class_id), [self.SECOND])

    def test_invalid_groupings_are_rejected(self):
        with self.assertRaises(TrackerError):
            self.store.save_grouping(self.class_id, [[1, 2], [2, 3]])
        with self.assertRaises(TrackerError):
            self.store.save_grouping(self.class_id, [[1, 99]])
        with self.assertRaises(TrackerError):
            self.store.save_grouping(self.class_id, [])
        with self.assertRaises(TrackerError):
            self.store.save_grouping(self.class_id, [[1, 2], []])
        self.assertEqual(self.store.grouping_history(self.class_id), [])

    def test_history_of_other_classes_is_separate(self):
        other = self.store.add_class("Otro grupo")
        self.store.add_students(other, ["Student X", "Student Y"])
        self.store.save_grouping(other, [[1, 2]])
        self.assertEqual(self.store.grouping_history(self.class_id), [])
        self.assertEqual(self.store.grouping_history(other), [[[1, 2]]])


V1_FILE = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
    period INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL
);
CREATE TABLE students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id),
    number INTEGER NOT NULL, name TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1, UNIQUE (class_id, number)
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL REFERENCES classes(id),
    student_id INTEGER NOT NULL REFERENCES students(id),
    period INTEGER NOT NULL, kind TEXT NOT NULL, delta INTEGER NOT NULL,
    created_at TEXT NOT NULL, undone INTEGER NOT NULL DEFAULT 0
);
INSERT INTO classes (name, created_at) VALUES ('Grupo viejo', '2026-01-01T00:00:00');
INSERT INTO students (class_id, number, name) VALUES (1, 1, 'Student A');
INSERT INTO events (class_id, student_id, period, kind, delta, created_at)
    VALUES (1, 1, 1, 'tickets', 5, '2026-01-01T00:00:00');
PRAGMA user_version = 1;
"""


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_levels_absences_and_history_survive_reopening(self):
        path = self.folder / "tracker.db"
        store = TrackerStore(path)
        class_id = store.add_class("Grupo")
        store.add_students(class_id, ["Student A", "Student B", "Student C"])
        store.set_level(class_id, 1, HIGH)
        store.set_absent(class_id, [3], DAY)
        store.save_grouping(class_id, [[1, 2]])
        store.close()

        reopened = TrackerStore(path)
        self.assertEqual(reopened.levels(class_id)[1], HIGH)
        self.assertEqual(reopened.absent_numbers(class_id, DAY), [3])
        self.assertEqual(reopened.grouping_history(class_id), [[[1, 2]]])
        reopened.close()

    def test_old_files_are_upgraded_keeping_their_data(self):
        path = self.folder / "viejo.db"
        old = sqlite3.connect(str(path))
        old.executescript(V1_FILE)
        old.close()

        store = TrackerStore(path)
        self.assertEqual(store.students(1)[0].tickets, 5)
        self.assertEqual(store.levels(1), {1: NONE})
        store.set_level(1, 1, LOW)
        self.assertEqual(store.levels(1), {1: LOW})
        store.close()

        raw = sqlite3.connect(str(path))
        version = raw.execute("PRAGMA user_version").fetchone()[0]
        raw.close()
        self.assertEqual(version, 2)

    def test_backup_keeps_the_levels(self):
        store = TrackerStore(self.folder / "tracker.db")
        class_id = store.add_class("Grupo")
        store.add_students(class_id, ["Student A"])
        store.set_level(class_id, 1, MEDIUM)
        copy_path = self.folder / "respaldos" / "copia.db"
        store.backup_to(copy_path)
        store.close()

        copy = TrackerStore(copy_path)
        self.assertEqual(copy.levels(class_id), {1: MEDIUM})
        copy.close()


if __name__ == "__main__":
    unittest.main()