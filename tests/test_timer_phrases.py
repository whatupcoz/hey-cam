import unittest

from core.command_processor import (
    COMMANDS,
    Command,
    DURATION_COMMANDS,
    command_help,
    normalize,
    parse_command,
    vosk_grammar,
)
from core.timer_phrases import duration_phrases, number_words


class NumberWordTests(unittest.TestCase):
    def test_words(self):
        self.assertEqual(number_words(5), "five")
        self.assertEqual(number_words(15), "fifteen")
        self.assertEqual(number_words(20), "twenty")
        self.assertEqual(number_words(45), "forty five")
        self.assertEqual(number_words(90), "ninety")


class DurationTests(unittest.TestCase):
    def test_short_times_by_voice(self):
        self.assertEqual(parse_command("set twenty seconds"), Command("timer.set", 20))
        self.assertEqual(parse_command("set fifteen seconds"), Command("timer.set", 15))
        self.assertEqual(parse_command("set forty five seconds"), Command("timer.set", 45))
        self.assertEqual(parse_command("set ninety seconds"), Command("timer.set", 90))

    def test_minutes(self):
        self.assertEqual(parse_command("set two minutes"), Command("timer.set", 120))
        self.assertEqual(parse_command("set seven minutes"), Command("timer.set", 420))
        self.assertEqual(parse_command("set ninety minutes"), Command("timer.set", 5400))
        self.assertEqual(parse_command("set forty five minutes"), Command("timer.set", 2700))

    def test_combinations_and_halves(self):
        self.assertEqual(
            parse_command("set one minute thirty seconds"), Command("timer.set", 90)
        )
        self.assertEqual(
            parse_command("set four minutes fifteen seconds"), Command("timer.set", 255)
        )
        self.assertEqual(
            parse_command("set two and a half minutes"), Command("timer.set", 150)
        )

    def test_start_with(self):
        self.assertEqual(
            parse_command("start a ten second timer"), Command("timer.start_with", 10)
        )
        self.assertEqual(
            parse_command("start a seven minute timer"), Command("timer.start_with", 420)
        )
        self.assertEqual(
            parse_command("start a one minute thirty second timer"),
            Command("timer.start_with", 90),
        )

    def test_add_and_subtract(self):
        self.assertEqual(parse_command("add fifteen seconds"), Command("timer.add", 15))
        self.assertEqual(parse_command("add three minutes"), Command("timer.add", 180))
        self.assertEqual(
            parse_command("subtract forty five seconds"), Command("timer.subtract", 45)
        )

    def test_old_phrases_are_unchanged(self):
        self.assertEqual(parse_command("set five minutes"), Command("timer.set", 300))
        self.assertEqual(parse_command("add thirty seconds"), Command("timer.add", 30))
        self.assertEqual(
            parse_command("start a one minute timer"), Command("timer.start_with", 60)
        )

    def test_extra_phrases_do_not_repeat_the_old_ones(self):
        self.assertEqual(set(COMMANDS) & set(DURATION_COMMANDS), set())

    def test_grammar_has_them_once(self):
        grammar = vosk_grammar()
        self.assertEqual(len(grammar), len(set(grammar)))
        self.assertIn("set twenty seconds", grammar)

    def test_phrases_are_normalized_and_positive(self):
        for phrase, (action, seconds) in duration_phrases().items():
            self.assertEqual(phrase, normalize(phrase))
            self.assertGreater(seconds, 0)
            self.assertLessEqual(seconds, 5400)

    def test_same_phrase_same_value(self):
        # cada frase de la lista vieja que también se genera vale lo mismo
        for phrase, (action, seconds) in duration_phrases().items():
            old = COMMANDS.get(phrase)
            if old is not None:
                self.assertEqual((old.action, old.value), (action, seconds))

    def test_help_mentions_any_duration(self):
        titles = [title for title, _ in command_help()]
        self.assertTrue(any("cualquier duración" in title for title in titles))


if __name__ == "__main__":
    unittest.main()
