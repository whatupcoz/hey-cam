import tempfile
import unittest
from pathlib import Path

from core.rewards import (
    MAX_NAME_LENGTH,
    RewardError,
    clean_name,
    clean_price,
    clean_quantity,
    quantity_text,
    image_path,
    import_image,
    price_text,
    remove_image,
)
from core.tracker_store import TrackerError, TrackerStore


class PriceAndNameTests(unittest.TestCase):
    def test_price_must_be_a_whole_number_of_tickets(self):
        self.assertEqual(clean_price("12"), 12)
        for bad in (0, -3, 1000, "abc", None):
            with self.assertRaises(RewardError):
                clean_price(bad)

    def test_price_text_uses_singular_and_plural(self):
        self.assertEqual(price_text(1), "1 ticket")
        self.assertEqual(price_text(15), "15 tickets")

    def test_name_is_tidied_and_cut(self):
        self.assertEqual(clean_name("  Choco   late "), "Choco late")
        self.assertEqual(len(clean_name("x" * 100)), MAX_NAME_LENGTH)


class ImageTests(unittest.TestCase):
    def test_image_is_copied_to_the_rewards_folder(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "My Photo.PNG"
            source.write_bytes(b"fake image")
            rewards = Path(folder) / "rewards"
            name = import_image(source, rewards)
            self.assertTrue(name.endswith(".png"))
            self.assertEqual(image_path(rewards, name).read_bytes(), b"fake image")
            source.unlink()   # el original ya no hace falta
            self.assertIsNotNone(image_path(rewards, name))

    def test_other_file_types_are_rejected(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "virus.exe"
            source.write_bytes(b"x")
            with self.assertRaises(RewardError):
                import_image(source, Path(folder) / "rewards")

    def test_missing_file_is_rejected(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            with self.assertRaises(RewardError):
                import_image(Path(folder) / "none.png", Path(folder) / "r")

    def test_removing_twice_or_empty_is_harmless(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            source = Path(folder) / "a.jpg"
            source.write_bytes(b"x")
            name = import_image(source, folder)
            remove_image(folder, name)
            remove_image(folder, name)
            remove_image(folder, "")
            self.assertIsNone(image_path(folder, name))
            self.assertIsNone(image_path(folder, ""))


class StoreRewardTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_rewards_keep_the_order_they_were_added(self):
        self.store.add_reward("Sticker", 5)
        self.store.add_reward("Candy", 12, "candy.png")
        rewards = self.store.rewards()
        self.assertEqual([r.name for r in rewards], ["Sticker", "Candy"])
        self.assertEqual([r.price for r in rewards], [5, 12])
        self.assertEqual(rewards[1].image, "candy.png")

    def test_a_reward_needs_a_name_and_a_valid_price(self):
        with self.assertRaises(TrackerError):
            self.store.add_reward("   ", 5)
        with self.assertRaises(TrackerError):
            self.store.add_reward("Candy", 0)
        self.assertEqual(self.store.rewards(), [])

    def test_update_keeps_the_image_unless_a_new_one_is_given(self):
        reward_id = self.store.add_reward("Candy", 5, "a.png")
        self.store.update_reward(reward_id, "Big candy", 8)
        reward = self.store.reward(reward_id)
        self.assertEqual((reward.name, reward.price, reward.image),
                         ("Big candy", 8, "a.png"))
        self.store.update_reward(reward_id, "Big candy", 8, "b.png")
        self.assertEqual(self.store.reward(reward_id).image, "b.png")
        self.store.update_reward(reward_id, "Big candy", 8, "")
        self.assertEqual(self.store.reward(reward_id).image, "")

    def test_next_reward_is_chosen_with_one_call(self):
        first = self.store.add_reward("Sticker", 5)
        second = self.store.add_reward("Candy", 12)
        self.assertIsNone(self.store.next_reward_id())
        self.store.set_next_reward(second)
        self.assertEqual(self.store.next_reward_id(), second)
        self.store.set_next_reward(first)
        self.assertEqual(self.store.next_reward_id(), first)
        self.store.set_next_reward(None)
        self.assertIsNone(self.store.next_reward_id())

    def test_deleting_the_next_reward_clears_the_choice(self):
        reward_id = self.store.add_reward("Sticker", 5)
        self.store.set_next_reward(reward_id)
        self.store.delete_reward(reward_id)
        self.assertIsNone(self.store.next_reward_id())
        self.assertEqual(self.store.rewards(), [])

    def test_unknown_reward_is_rejected(self):
        with self.assertRaises(TrackerError):
            self.store.set_next_reward(99)
        with self.assertRaises(TrackerError):
            self.store.delete_reward(99)

    def test_rewards_survive_in_a_file(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "t.db"
            store = TrackerStore(path)
            reward_id = store.add_reward("Sticker", 5)
            store.set_next_reward(reward_id)
            store.close()
            again = TrackerStore(path)
            self.assertEqual(again.rewards()[0].name, "Sticker")
            self.assertEqual(again.next_reward_id(), reward_id)
            again.close()


if __name__ == "__main__":
    unittest.main()


class QuantityTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")

    def tearDown(self):
        self.store.close()

    def test_clean_quantity(self):
        self.assertIsNone(clean_quantity(None))
        self.assertEqual(clean_quantity("7"), 7)
        self.assertEqual(clean_quantity(0), 0)
        for bad in (-1, 1000, "abc"):
            with self.assertRaises(RewardError):
                clean_quantity(bad)

    def test_quantity_text(self):
        self.assertEqual(quantity_text(None), "Unlimited")
        self.assertEqual(quantity_text(0), "Out of stock")
        self.assertEqual(quantity_text(4), "4 left")

    def test_reward_keeps_its_quantity(self):
        reward_id = self.store.add_reward("Candy", 5, quantity=12)
        self.assertEqual(self.store.reward(reward_id).quantity, 12)
        self.store.update_reward(reward_id, "Candy", 6)   # sin tocar la cantidad
        self.assertEqual(self.store.reward(reward_id).quantity, 12)
        self.store.update_reward(reward_id, "Candy", 6, quantity=3)
        self.assertEqual(self.store.reward(reward_id).quantity, 3)
        self.store.update_reward(reward_id, "Candy", 6, quantity=None)
        self.assertIsNone(self.store.reward(reward_id).quantity)

    def test_default_is_unlimited(self):
        reward_id = self.store.add_reward("Sticker", 2)
        self.assertIsNone(self.store.reward(reward_id).quantity)

    def test_take_stock_counts_down_and_stops_at_zero(self):
        reward_id = self.store.add_reward("Candy", 5, quantity=2)
        self.assertEqual(self.store.take_stock(reward_id), 1)
        self.assertEqual(self.store.take_stock(reward_id), 0)
        with self.assertRaises(TrackerError):
            self.store.take_stock(reward_id)
        self.assertEqual(self.store.reward(reward_id).quantity, 0)

    def test_unlimited_reward_never_runs_out(self):
        reward_id = self.store.add_reward("Sticker", 2)
        self.assertIsNone(self.store.take_stock(reward_id))
        self.assertIsNone(self.store.reward(reward_id).quantity)

    def test_bad_quantity_is_rejected_and_nothing_is_saved(self):
        with self.assertRaises(TrackerError):
            self.store.add_reward("Candy", 5, quantity=-3)
        self.assertEqual(self.store.rewards(), [])

    def test_old_file_without_quantity_is_upgraded(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "tracker.db"
            store = TrackerStore(path)
            store.add_reward("Old candy", 5)
            store._db.execute("ALTER TABLE rewards DROP COLUMN quantity")
            store._db.execute("PRAGMA user_version = 3")
            store._db.commit()
            store.close()
            upgraded = TrackerStore(path)
            reward = upgraded.rewards()[0]
            self.assertEqual(reward.name, "Old candy")
            self.assertIsNone(reward.quantity)
            upgraded.close()
