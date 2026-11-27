import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from core.tracker_backup import (
    AUTO_PREFIX,
    PERIOD_PREFIX,
    backup_if_needed,
    make_period_backup,
    start_new_period,
)
from core.tracker_store import TrackerError, TrackerStore


def tickets_in(path):
    """Los tickets del grupo 1 en un archivo de copia."""
    store = TrackerStore(path)
    try:
        return [s.tickets for s in store.students(1)]
    finally:
        store.close()


class TrackerBackupTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name) / "respaldos"
        self.store = TrackerStore(":memory:")

    def tearDown(self):
        self.store.close()
        self._tmp.cleanup()

    def fill(self):
        self.class_id = self.store.add_class("Grupo de prueba")
        self.store.add_students(self.class_id, ["Student A", "Student B"])
        self.store.give(self.class_id, 1, "tickets", 4)

    def auto_copies(self):
        return sorted(self.folder.glob(AUTO_PREFIX + "*.db"))

    def test_fresh_store_has_no_changes(self):
        self.assertFalse(self.store.has_changes)
        self.fill()
        self.assertTrue(self.store.has_changes)

    def test_no_backup_without_changes(self):
        result = backup_if_needed(
            self.store, self.folder, now=datetime(2026, 11, 28, 10, 0)
        )
        self.assertIsNone(result)
        self.assertFalse(self.folder.exists())

    def test_one_file_per_day_with_the_latest_data(self):
        self.fill()
        morning = datetime(2026, 11, 28, 10, 0)
        first = backup_if_needed(self.store, self.folder, now=morning)
        self.store.give(self.class_id, 1, "tickets", 3)
        second = backup_if_needed(
            self.store, self.folder, now=morning.replace(hour=15)
        )
        self.assertEqual(first, second)
        self.assertEqual(len(self.auto_copies()), 1)
        self.assertEqual(tickets_in(second), [7, 0])

    def test_only_the_most_recent_copies_are_kept(self):
        self.fill()
        for day in range(1, 13):
            self.store.give(self.class_id, 2, "tickets", 1)
            backup_if_needed(
                self.store, self.folder, now=datetime(2026, 12, day, 9, 0), keep=3
            )
        names = [p.name for p in self.auto_copies()]
        self.assertEqual(
            names, [f"{AUTO_PREFIX}202612{day:02d}.db" for day in (10, 11, 12)]
        )

    def test_period_copies_are_never_deleted(self):
        self.fill()
        period_copy = make_period_backup(
            self.store, self.folder, now=datetime(2026, 11, 1, 8, 0)
        )
        for day in range(1, 6):
            backup_if_needed(
                self.store, self.folder, now=datetime(2026, 12, day, 9, 0), keep=2
            )
        self.assertTrue(period_copy.exists())
        self.assertTrue(period_copy.name.startswith(PERIOD_PREFIX))
        self.assertEqual(len(self.auto_copies()), 2)

    def test_new_period_saves_the_old_totals_and_resets(self):
        self.fill()
        period, path = start_new_period(
            self.store, self.class_id, self.folder,
            now=datetime(2026, 11, 28, 18, 0),
        )
        self.assertEqual(period, 2)
        self.assertTrue(path.name.startswith(PERIOD_PREFIX))
        self.assertEqual(tickets_in(path), [4, 0])  # la copia conserva lo anterior
        self.assertEqual([s.tickets for s in self.store.students(self.class_id)], [0, 0])

    def test_new_period_is_not_applied_if_the_copy_fails(self):
        self.fill()
        blocker = Path(self._tmp.name) / "bloqueo"
        blocker.write_text("x", encoding="utf-8")  # un archivo donde iría la carpeta
        with self.assertRaises(TrackerError):
            start_new_period(self.store, self.class_id, blocker / "sub")
        self.assertEqual([s.tickets for s in self.store.students(self.class_id)], [4, 0])
        self.assertEqual(self.store.classes()[0].period, 1)


if __name__ == "__main__":
    unittest.main()