import unittest

from core.example_highlight import find_word, word_forms


def marked(text, word):
    found = find_word(text, word)
    return None if found is None else text[found[0]:found[1]]


class FindWordTests(unittest.TestCase):
    def test_finds_the_exact_word(self):
        text = "She goes to work every morning."
        self.assertEqual(find_word(text, "work"), (12, 16))

    def test_ignores_case(self):
        self.assertEqual(marked("Work is fun.", "work"), "Work")
        self.assertEqual(marked("I like to work.", "WORK"), "work")

    def test_whole_words_only(self):
        self.assertIsNone(find_word("The workshop is open.", "work"))
        self.assertIsNone(find_word("My network is slow.", "work"))

    def test_common_endings(self):
        self.assertEqual(marked("He works late.", "work"), "works")
        self.assertEqual(marked("They worked hard.", "work"), "worked")
        self.assertEqual(marked("I am working now.", "work"), "working")
        self.assertEqual(marked("A quick learner.", "learn"), "learner")

    def test_words_that_change_their_ending(self):
        self.assertEqual(marked("She is making dinner.", "make"), "making")
        self.assertEqual(marked("He studies at night.", "study"), "studies")
        self.assertEqual(marked("The bus stopped here.", "stop"), "stopped")
        self.assertEqual(marked("We are running late.", "run"), "running")

    def test_the_first_appearance_wins(self):
        self.assertEqual(find_word("Work, work, work.", "work"), (0, 4))

    def test_a_phrase_is_inflected_on_its_first_word(self):
        self.assertEqual(marked("Please look up the word.", "look up"), "look up")
        self.assertEqual(marked("She looked up the word.", "look up"), "looked up")
        self.assertIsNone(find_word("She looked at the word.", "look up"))

    def test_punctuation_around_the_word(self):
        self.assertEqual(marked('"Work," she said.', "work"), "Work")
        self.assertEqual(marked("Is it work?", "work"), "work")

    def test_nothing_to_find(self):
        self.assertIsNone(find_word("", "work"))
        self.assertIsNone(find_word("Some text.", ""))
        self.assertIsNone(find_word("Some text.", "   "))
        self.assertIsNone(find_word(None, "work"))
        self.assertIsNone(find_word("Some text.", "work"))

    def test_special_characters_in_the_word_are_safe(self):
        self.assertIsNone(find_word("Some text.", "a.b(c"))
        self.assertIsNone(find_word("Some text.", "[x"))


class WordFormsTests(unittest.TestCase):
    def test_the_word_itself_is_always_included(self):
        for word in ("work", "make", "study", "stop", "go"):
            self.assertIn(word, word_forms(word))

    def test_longer_forms_come_first(self):
        forms = word_forms("work")
        self.assertEqual(forms, sorted(forms, key=len, reverse=True))


if __name__ == "__main__":
    unittest.main()
