import unittest

from core.command_processor import (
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
    def test_every_command_appears_exactly_once(self):
        shown = [phrase for _, phrases in command_help() for phrase in phrases]
        self.assertCountEqual(shown, list(COMMANDS))

    def test_groups_have_a_title_and_phrases(self):
        for title, phrases in command_help():
            self.assertTrue(title)
            self.assertTrue(phrases)

class WindowCommandTests(unittest.TestCase):
    def test_show_and_hide_commands(self):
        self.assertEqual(parse_command("show timer"), Command("window.show"))
        self.assertEqual(parse_command("hide timer"), Command("window.hide"))

    def test_compact_and_full_commands(self):
        self.assertEqual(parse_command("hide controls"), Command("window.compact"))
        self.assertEqual(parse_command("show controls"), Command("window.full"))
        
if __name__ == "__main__":
    unittest.main()