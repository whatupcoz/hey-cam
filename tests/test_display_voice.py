import unittest

from core import command_processor as cp
from core.command_processor import ALIASES, CANONICAL, command_help, parse_command, vosk_grammar
from core.display_voice import TARGETS, plan_display
from core.settings import DEFAULTS


class PhraseTests(unittest.TestCase):
    def test_class_flow_and_vocabulary_phrases_exist(self):
        for phrase, action, target in [
            ("hide class flow", "display.hide", "class_flow"),
            ("show class flow", "display.show", "class_flow"),
            ("hide vocabulary", "display.hide", "vocabulary"),
            ("show vocabulary", "display.show", "vocabulary"),
        ]:
            command = parse_command(phrase)
            self.assertIsNotNone(command, phrase)
            self.assertEqual(command.action, action)
            self.assertEqual(command.text, target)

    def test_phrases_are_in_the_vosk_grammar(self):
        grammar = vosk_grammar()
        for phrase in ("hide class flow", "show class flow",
                       "hide vocabulary", "show vocabulary",
                       "hide tickets", "show tickets"):
            self.assertIn(phrase, grammar)

    def test_ticket_strip_has_friendly_aliases(self):
        self.assertEqual(parse_command("hide tickets").action, "tracker.hide")
        self.assertEqual(parse_command("show tickets").action, "tracker.show")
        self.assertEqual(ALIASES["hide tickets"], "hide tracker")

    def test_every_target_in_a_command_is_known(self):
        for phrase, command in CANONICAL.items():
            if command.action.startswith("display."):
                self.assertIn(command.text, TARGETS, phrase)

    def test_each_target_key_is_a_real_setting(self):
        for key, _ in TARGETS.values():
            self.assertIn(key, DEFAULTS)

    def test_help_lists_the_new_phrases(self):
        text = " ".join(line for _, lines in command_help() for line in lines)
        for phrase in ("hide class flow", "show class flow",
                       "hide vocabulary", "show vocabulary"):
            self.assertIn(phrase, text)

    def test_existing_hide_show_phrases_still_work(self):
        for phrase, action in [
            ("hide timer", "window.hide"), ("show timer", "window.show"),
            ("hide leaderboard", "tracker.board_hide"),
            ("hide groups", "groups.hide"),
            ("clear the screen", "window.clear"),
            ("restore the screen", "window.restore"),
        ]:
            self.assertEqual(parse_command(phrase).action, action)


class PlanTests(unittest.TestCase):
    def test_hide_a_visible_piece(self):
        key, change, message = plan_display("vocabulary", False, True)
        self.assertEqual(key, "show_vocabulary_to_students")
        self.assertTrue(change)
        self.assertIn("oculto", message)

    def test_show_a_hidden_piece(self):
        key, change, message = plan_display("class_flow", True, False)
        self.assertEqual(key, "show_class_flow_to_students")
        self.assertTrue(change)
        self.assertIn("visible", message)

    def test_nothing_to_do_when_it_is_already_like_that(self):
        for show in (True, False):
            _, change, message = plan_display("class_flow", show, show)
            self.assertFalse(change)
            self.assertIn("ya estaba", message)

    def test_cleared_screen_is_mentioned_when_showing(self):
        _, _, message = plan_display("vocabulary", True, False, cleared=True)
        self.assertIn("restaurar", message)
        _, _, message = plan_display("vocabulary", False, True, cleared=True)
        self.assertNotIn("restaurar", message)

    def test_unknown_piece(self):
        self.assertIsNone(plan_display("nothing", True, False))


if __name__ == "__main__":
    unittest.main()
