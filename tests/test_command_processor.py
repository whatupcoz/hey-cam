import unittest

from core.command_processor import (
    ALIASES,
    CANONICAL,
    COMMANDS,
    Command,
    command_help,
    normalize,
    parse_command,
    vosk_grammar,
)


class ParseCommandTests(unittest.TestCase):
    def test_exact_phrase_returns_command(self):
        self.assertEqual(parse_command("start the timer"), Command("timer.start"))

    def test_command_with_value(self):
        self.assertEqual(parse_command("add one minute"), Command("timer.add", 60))
        self.assertEqual(parse_command("set five minutes"), Command("timer.set", 300))

    def test_ignores_case_and_extra_spaces(self):
        self.assertEqual(
            parse_command("  Start   THE timer "), Command("timer.start")
        )

    def test_empty_text_is_rejected(self):
        self.assertIsNone(parse_command(""))
        self.assertIsNone(parse_command("   "))

    def test_unknown_marker_is_rejected(self):
        self.assertIsNone(parse_command("[unk]"))

    def test_fragment_heard_in_real_test_is_rejected(self):
        # Vosk devolvió esto cuando el profesor dijo "what time is it"
        self.assertIsNone(parse_command("the timer the"))

    def test_partial_phrase_is_rejected(self):
        self.assertIsNone(parse_command("start the"))
        self.assertIsNone(parse_command("timer"))

    def test_extra_words_are_rejected(self):
        # Solo coincidencias exactas: así una conversación no activa nada
        self.assertIsNone(parse_command("please start the timer"))
        self.assertIsNone(parse_command("start the timer now"))

    def test_every_whitelist_phrase_is_valid(self):
        for phrase, command in COMMANDS.items():
            self.assertEqual(parse_command(phrase), command)

    def test_phrases_are_already_normalized(self):
        # Si una frase de la lista no estuviera normalizada, nunca coincidiría
        for phrase in COMMANDS:
            self.assertEqual(phrase, normalize(phrase))


class VoskGrammarTests(unittest.TestCase):
    def test_grammar_has_every_command_and_unknown_marker(self):
        grammar = vosk_grammar()
        for phrase in COMMANDS:
            self.assertIn(phrase, grammar)
        self.assertIn("[unk]", grammar)

    def test_grammar_has_no_duplicates(self):
        grammar = vosk_grammar()
        self.assertEqual(len(grammar), len(set(grammar)))


class CommandHelpTests(unittest.TestCase):
    def shown_entries(self):
        return [entry for _, entries in command_help() for entry in entries]

    def test_every_main_phrase_appears_exactly_once(self):
        shown = self.shown_entries()
        for phrase in CANONICAL:
            matches = [e for e in shown if e == phrase or e.startswith(phrase + " (")]
            self.assertEqual(len(matches), 1, phrase)
        self.assertEqual(len(shown), len(CANONICAL))

    def test_groups_have_a_title_and_phrases(self):
        for title, phrases in command_help():
            self.assertTrue(title)
            self.assertTrue(phrases)

    def test_short_forms_are_shown_next_to_their_phrase(self):
        shown = self.shown_entries()
        for alias, target in ALIASES.items():
            self.assertFalse(any(entry == alias for entry in shown))
            entry = next(e for e in shown if e.startswith(target))
            self.assertIn(alias, entry)


class WindowCommandTests(unittest.TestCase):
    def test_show_and_hide_commands(self):
        self.assertEqual(parse_command("show timer"), Command("window.show"))
        self.assertEqual(parse_command("hide timer"), Command("window.hide"))

    def test_compact_and_full_commands(self):
        self.assertEqual(parse_command("hide controls"), Command("window.compact"))
        self.assertEqual(parse_command("show controls"), Command("window.full"))


class AliasTests(unittest.TestCase):
    def test_short_forms_do_the_same_as_the_full_phrase(self):
        for alias, target in ALIASES.items():
            self.assertEqual(parse_command(alias), parse_command(target))

    def test_every_alias_points_to_an_existing_phrase(self):
        for alias, target in ALIASES.items():
            self.assertIn(target, CANONICAL)
            self.assertNotIn(alias, CANONICAL)


class CombinedAndExtraDurationTests(unittest.TestCase):
    def test_combined_start_phrases(self):
        self.assertEqual(
            parse_command("start a five minute timer"),
            Command("timer.start_with", 300),
        )
        self.assertEqual(
            parse_command("start a one minute timer"),
            Command("timer.start_with", 60),
        )

    def test_new_durations(self):
        self.assertEqual(parse_command("set fifteen minutes"), Command("timer.set", 900))
        self.assertEqual(parse_command("set twenty minutes"), Command("timer.set", 1200))
        self.assertEqual(parse_command("add two minutes"), Command("timer.add", 120))
        self.assertEqual(parse_command("add five minutes"), Command("timer.add", 300))


if __name__ == "__main__":
    unittest.main()