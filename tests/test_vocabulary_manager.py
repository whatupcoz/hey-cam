import unittest

from modules.vocabulary.vocabulary_manager import (
    AMBIENT,
    IDLE,
    SPOTLIGHT,
    VocabEntry,
    VocabularySession,
)


class FakeClock:
    """Reloj falso: el tiempo solo avanza cuando el test lo pide."""

    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def entry(word, meaning=""):
    return VocabEntry(
        word, f"Definition of {word}", f"Example with {word}.", "", meaning
    )


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.session = VocabularySession(self.clock)

    def add_and_settle(self, *words):
        """Agrega palabras y deja pasar la tarjeta grande de cada una."""
        for word in words:
            self.session.add(entry(word))
            self.clock.advance(10.0)
            self.session.tick()

    def test_starts_idle(self):
        s = self.session
        self.assertEqual(s.phase, IDLE)
        self.assertIsNone(s.current())
        self.assertEqual(s.position(), (0, 0))
        self.assertEqual(s.words(), [])
        self.assertEqual(s.spotlight_remaining(), 0.0)
        self.assertFalse(s.tick())

    def test_the_first_word_opens_in_spotlight(self):
        s = self.session
        self.assertEqual(s.add(entry("crowded")), 0)
        self.assertEqual(s.phase, SPOTLIGHT)
        self.assertEqual(s.current().word, "crowded")
        self.assertEqual(s.position(), (1, 1))
        self.assertAlmostEqual(s.spotlight_remaining(), 10.0)
        self.assertEqual(s.change_kind, "spotlight")

    def test_spotlight_turns_into_ambient_after_ten_seconds(self):
        s = self.session
        s.add(entry("crowded"))
        self.clock.advance(9.9)
        self.assertFalse(s.tick())
        self.assertEqual(s.phase, SPOTLIGHT)
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.change_kind, "ambient")

    def test_words_rotate_every_six_seconds_and_wrap_around(self):
        s = self.session
        self.add_and_settle("a", "b", "c")
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.index, 2)
        self.clock.advance(5.9)
        self.assertFalse(s.tick())
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.index, 0)
        self.assertEqual(s.change_kind, "rotate")
        self.assertEqual(s.previous_index, 2)
        self.clock.advance(6.1)
        self.assertTrue(s.tick())
        self.assertEqual(s.index, 1)

    def test_a_single_word_never_changes(self):
        s = self.session
        self.add_and_settle("a")
        for _ in range(3):
            self.clock.advance(7.0)
            self.assertFalse(s.tick())
        self.assertEqual(s.index, 0)
        self.assertEqual(s.phase, AMBIENT)

    def test_a_new_word_pauses_rotation_and_the_sequence_continues(self):
        s = self.session
        self.add_and_settle("a", "b")
        self.clock.advance(3.0)
        self.assertEqual(s.add(entry("c")), 2)
        self.assertEqual(s.phase, SPOTLIGHT)
        self.assertEqual(s.previous_index, 1)
        self.clock.advance(8.0)
        self.assertFalse(s.tick())  # sigue la tarjeta grande: no rota
        self.assertEqual(s.index, 2)
        self.clock.advance(2.5)
        self.assertTrue(s.tick())
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.index, 2)
        self.clock.advance(5.9)
        self.assertFalse(s.tick())
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.index, 0)  # la secuencia continúa desde el principio

    def test_the_same_word_and_meaning_is_not_added_twice(self):
        s = self.session
        self.add_and_settle("crowded")
        self.assertEqual(s.add(entry("Crowded")), 0)
        self.assertEqual(s.words(), ["crowded"])
        self.assertEqual(s.phase, SPOTLIGHT)

    def test_different_meanings_are_separate_entries(self):
        s = self.session
        s.add(entry("bank", "money"))
        s.add(entry("bank", "river"))
        s.add(entry("BANK", " River "))
        self.assertEqual(s.words(), ["bank", "bank"])
        self.assertEqual(s.position(), (2, 2))

    def test_an_empty_word_is_rejected(self):
        with self.assertRaises(ValueError):
            self.session.add(VocabEntry("   "))
        self.assertEqual(self.session.words(), [])

    def test_next_and_previous_wrap_around(self):
        s = self.session
        self.add_and_settle("a", "b", "c")
        s.next()
        self.assertEqual(s.index, 0)
        self.assertEqual(s.change_kind, "navigate")
        self.assertEqual(s.previous_index, 2)
        s.previous()
        self.assertEqual(s.index, 2)
        s.previous()
        self.assertEqual(s.index, 1)

    def test_navigating_restarts_the_rotation_clock(self):
        s = self.session
        self.add_and_settle("a", "b", "c")
        self.clock.advance(5.0)
        s.next()
        self.clock.advance(5.9)
        self.assertFalse(s.tick())
        self.clock.advance(0.2)
        self.assertTrue(s.tick())

    def test_next_skips_the_big_card(self):
        s = self.session
        self.add_and_settle("a")
        s.add(entry("b"))
        self.assertEqual(s.phase, SPOTLIGHT)
        s.next()
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.index, 0)

    def test_pause_stops_rotation_and_resume_restarts_the_clock(self):
        s = self.session
        self.add_and_settle("a", "b")
        s.pause()
        self.clock.advance(60.0)
        self.assertFalse(s.tick())
        self.assertEqual(s.index, 1)
        s.resume()
        self.clock.advance(5.9)
        self.assertFalse(s.tick())
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.index, 0)

    def test_pausing_during_the_big_card_keeps_the_rotation_stopped(self):
        s = self.session
        self.add_and_settle("a", "b")
        s.add(entry("c"))
        s.pause()
        self.clock.advance(10.5)
        self.assertTrue(s.tick())  # termina la tarjeta grande
        self.assertEqual(s.phase, AMBIENT)
        self.clock.advance(60.0)
        self.assertFalse(s.tick())  # pero no rota: está en pausa
        self.assertEqual(s.index, 2)

    def test_compact_is_independent_and_survives_a_new_session(self):
        s = self.session
        s.set_compact(True)
        self.add_and_settle("a")
        self.assertTrue(s.compact)
        s.new_session()
        self.assertTrue(s.compact)
        s.set_compact(False)
        self.assertFalse(s.compact)

    def test_repeat_example_shows_the_current_word_in_spotlight_again(self):
        s = self.session
        self.add_and_settle("a", "b")
        s.repeat_example()
        self.assertEqual(s.phase, SPOTLIGHT)
        self.assertEqual(s.index, 1)
        self.clock.advance(9.9)
        self.assertFalse(s.tick())
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.index, 1)

    def test_repeat_example_does_nothing_without_words(self):
        self.session.repeat_example()
        self.assertEqual(self.session.phase, IDLE)

    def test_remove_the_current_word_shows_the_next_one(self):
        s = self.session
        self.add_and_settle("a", "b", "c")
        s.next()  # ahora se ve "a"
        removed = s.remove()
        self.assertEqual(removed.word, "a")
        self.assertEqual(s.words(), ["b", "c"])
        self.assertEqual(s.current().word, "b")
        self.assertEqual(s.phase, AMBIENT)

    def test_removing_an_earlier_word_keeps_the_current_one(self):
        s = self.session
        self.add_and_settle("a", "b", "c")  # se ve "c"
        s.remove(0)
        self.assertEqual(s.words(), ["b", "c"])
        self.assertEqual(s.current().word, "c")

    def test_removing_the_last_current_word_wraps_to_the_first(self):
        s = self.session
        self.add_and_settle("a", "b", "c")  # se ve "c"
        s.remove()
        self.assertEqual(s.words(), ["a", "b"])
        self.assertEqual(s.current().word, "a")

    def test_removing_the_only_word_leaves_the_session_idle(self):
        s = self.session
        self.add_and_settle("a")
        s.remove()
        self.assertEqual(s.phase, IDLE)
        self.assertEqual(s.position(), (0, 0))
        self.assertIsNone(s.current())
        self.assertIsNone(s.remove())

    def test_removing_a_word_that_does_not_exist_is_an_error(self):
        self.add_and_settle("a")
        with self.assertRaises(IndexError):
            self.session.remove(5)

    def test_update_replaces_the_data_of_an_existing_word(self):
        s = self.session
        self.add_and_settle("a", "b")
        updated = VocabEntry("A", "new definition", "new example", "new.png")
        self.assertEqual(s.update(updated), 0)
        self.assertEqual(s.words(), ["A", "b"])
        self.assertEqual(s.entries[0], updated)
        self.assertEqual(s.phase, SPOTLIGHT)
        self.assertEqual(s.index, 0)
        self.assertEqual(s.previous_index, 1)
        self.assertEqual(s.change_kind, "spotlight")

    def test_update_adds_a_word_that_is_not_there(self):
        s = self.session
        self.assertEqual(s.update(entry("z")), 0)
        self.assertEqual(s.words(), ["z"])
        self.assertEqual(s.phase, SPOTLIGHT)

    def test_update_matches_by_word_and_meaning(self):
        s = self.session
        s.add(entry("bank", "money"))
        s.add(entry("bank", "river"))
        updated = VocabEntry("bank", "new definition", "", "", "river")
        self.assertEqual(s.update(updated), 1)
        self.assertEqual(len(s.entries), 2)
        self.assertEqual(s.entries[1].definition, "new definition")
        self.assertEqual(s.entries[0].definition, "Definition of bank")

    def test_update_pauses_rotation_like_add(self):
        s = self.session
        self.add_and_settle("a", "b")
        s.update(VocabEntry("a", "new definition"))
        self.clock.advance(9.9)
        self.assertFalse(s.tick())  # sigue la tarjeta grande: no rota
        self.assertEqual(s.index, 0)
        self.clock.advance(0.2)
        self.assertTrue(s.tick())
        self.assertEqual(s.phase, AMBIENT)
        self.assertEqual(s.index, 0)

    def test_update_rejects_an_empty_word(self):
        s = self.session
        self.add_and_settle("a")
        with self.assertRaises(ValueError):
            s.update(VocabEntry("   "))
        self.assertEqual(s.words(), ["a"])
        self.assertEqual(s.phase, AMBIENT)

    def test_a_new_session_clears_everything(self):
        s = self.session
        self.add_and_settle("a", "b")
        s.pause()
        s.new_session()
        self.assertEqual(s.phase, IDLE)
        self.assertEqual(s.words(), [])
        self.assertFalse(s.paused)
        self.assertEqual(s.position(), (0, 0))

    def test_a_long_gap_advances_only_one_word(self):
        s = self.session
        self.add_and_settle("a", "b", "c")
        self.clock.advance(100.0)
        self.assertTrue(s.tick())
        self.assertEqual(s.index, 0)
        self.assertFalse(s.tick())


if __name__ == "__main__":
    unittest.main()