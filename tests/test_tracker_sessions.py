import sqlite3
import tempfile
import unittest
from pathlib import Path

from core.class_plan import ClassPlan, Stage, default_plan, load_plan
from core.class_session import ClassSession, MasterClock
from core.tracker_store import SCHEMA_VERSION, TrackerError, TrackerStore

_STORES = []


def tearDownModule():
    for store in _STORES:
        store.close()


def make_store():
    store = TrackerStore(":memory:")
    _STORES.append(store)
    class_id = store.add_class("Group A")
    store.add_students(class_id, ["Ana", "Beto", "Carla", "Diego"])
    return store, class_id


class FakeTime:
    def __init__(self):
        self.t = 500.0

    def __call__(self):
        return self.t


class SavedPlanTests(unittest.TestCase):
    def test_no_plan_saved_yet(self):
        store, _ = make_store()
        self.assertIsNone(store.load_class_plan())

    def test_round_trip(self):
        store, _ = make_store()
        store.save_class_plan(default_plan().to_dict())
        self.assertEqual(load_plan(store.load_class_plan()), default_plan())

    def test_new_plan_replaces_the_old_one(self):
        store, _ = make_store()
        store.save_class_plan(default_plan().to_dict())
        mine = ClassPlan((Stage("Only", 30, True, 20),))
        store.save_class_plan(mine.to_dict())
        self.assertEqual(load_plan(store.load_class_plan()), mine)

    def test_damaged_plan_falls_back_to_default(self):
        store, _ = make_store()
        with store._db:
            store._db.execute(
                "INSERT OR REPLACE INTO meta (key, value) "
                "VALUES ('class_plan', 'not json')")
        self.assertIsNone(store.load_class_plan())
        self.assertEqual(load_plan(store.load_class_plan()), default_plan())

    def test_plan_survives_closing_the_file(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "tracker.db"
            first = TrackerStore(path)
            first.save_class_plan(default_plan().to_dict())
            first.close()
            second = TrackerStore(path)
            self.assertEqual(load_plan(second.load_class_plan()),
                             default_plan())
            second.close()


class SavedSessionTests(unittest.TestCase):
    def _record(self):
        fake = FakeTime()
        session = ClassSession(default_plan(), MasterClock(fake))
        session.start()
        fake.t += 600
        session.move_to(1)
        fake.t += 300
        session.finish()
        return session.record()

    def test_save_and_read_back(self):
        store, class_id = make_store()
        record = self._record()
        new_id = store.save_class_session(class_id, record, day="2026-12-01")
        found = store.class_sessions(class_id)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["id"], new_id)
        self.assertEqual(found[0]["day"], "2026-12-01")
        self.assertEqual(found[0]["record"], record)

    def test_most_recent_first_and_limit(self):
        store, class_id = make_store()
        for day in ("2026-11-29", "2026-11-30", "2026-12-01"):
            store.save_class_session(class_id, self._record(), day=day)
        days = [s["day"] for s in store.class_sessions(class_id)]
        self.assertEqual(days, ["2026-12-01", "2026-11-30", "2026-11-29"])
        self.assertEqual(len(store.class_sessions(class_id, limit=2)), 2)

    def test_sessions_belong_to_their_group(self):
        store, first = make_store()
        second = store.add_class("Group B")
        store.save_class_session(first, self._record())
        self.assertEqual(store.class_sessions(second), [])

    def test_unknown_group_is_rejected(self):
        store, _ = make_store()
        with self.assertRaises(TrackerError):
            store.save_class_session(999, self._record())
        with self.assertRaises(TrackerError):
            store.class_sessions(999)

    def test_a_damaged_record_does_not_break_the_list(self):
        store, class_id = make_store()
        store.save_class_session(class_id, self._record())
        with store._db:
            store._db.execute(
                "INSERT INTO class_sessions (class_id, day, saved_at, record) "
                "VALUES (?, '2026-12-02', 'x', 'garbage')", (class_id,))
        self.assertEqual(len(store.class_sessions(class_id)), 1)


class AttendanceTests(unittest.TestCase):
    def test_no_attendance_saved_means_everyone_is_present(self):
        store, class_id = make_store()
        self.assertEqual(store.absent_numbers(class_id, "2026-12-01"), [])

    def test_attendance_is_per_day(self):
        store, class_id = make_store()
        store.set_absent(class_id, [2], day="2026-12-01")
        store.set_absent(class_id, [3, 4], day="2026-12-02")
        self.assertEqual(store.absent_numbers(class_id, "2026-12-01"), [2])
        self.assertEqual(store.absent_numbers(class_id, "2026-12-02"), [3, 4])

    def test_absent_students_leave_present_levels(self):
        store, class_id = make_store()
        store.set_level(class_id, 1, "high")
        store.set_absent(class_id, [1], day="2026-12-01")
        self.assertNotIn(1, store.present_levels(class_id, "2026-12-01"))


class SchemaUpgradeTests(unittest.TestCase):
    def test_version_is_3(self):
        self.assertEqual(SCHEMA_VERSION, 3)

    def test_old_v2_file_is_upgraded_without_losing_data(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "tracker.db"
            store = TrackerStore(path)
            class_id = store.add_class("Old group")
            store.add_students(class_id, ["Ana"])
            store._db.execute("DROP TABLE class_sessions")
            store._db.execute("PRAGMA user_version = 2")
            store._db.commit()
            store.close()

            upgraded = TrackerStore(path)
            self.assertEqual([s.name for s in upgraded.students(class_id)],
                             ["Ana"])
            upgraded.save_class_session(class_id, {"ok": True})
            self.assertEqual(len(upgraded.class_sessions(class_id)), 1)
            version = upgraded._db.execute(
                "PRAGMA user_version").fetchone()[0]
            self.assertEqual(version, 3)
            upgraded.close()

    def test_backup_includes_the_new_tables(self):
        store, class_id = make_store()
        store.save_class_plan(default_plan().to_dict())
        store.save_class_session(class_id, {"ok": True})
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            target = Path(folder) / "backup.db"
            store.backup_to(target)
            copy = sqlite3.connect(str(target))
            count = copy.execute(
                "SELECT COUNT(*) FROM class_sessions").fetchone()[0]
            copy.close()
            self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()