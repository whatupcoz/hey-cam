import unittest

from core.command_processor import command_help, parse_command, vosk_grammar


class HandsUpCommandTests(unittest.TestCase):
    def test_phrases_map_to_their_actions(self):
        self.assertEqual(parse_command("next student").action, "hands.next")
        self.assertEqual(parse_command("clear hands up").action, "hands.clear")
        self.assertEqual(parse_command("show hands up").action, "hands.show")
        self.assertEqual(parse_command("hide hands up").action, "hands.hide")

    def test_case_and_spaces_do_not_matter(self):
        self.assertEqual(parse_command("  Next   Student ").action, "hands.next")

    def test_voice_grammar_knows_the_phrases(self):
        grammar = vosk_grammar()
        for phrase in ("next student", "clear hands up", "show hands up", "hide hands up"):
            self.assertIn(phrase, grammar)

    def test_phrases_appear_in_the_help(self):
        groups = dict(command_help())
        title = next(t for t in groups if t.startswith("Hands Up"))
        self.assertEqual(
            sorted(groups[title]),
            [
                "clear hands up (o: clear the queue)", "hide hands up",
                "next student", "show hands up",
                "turn the camera off", "turn the camera on",
            ],
        )

    def test_clear_the_queue_and_camera_commands(self):
        self.assertEqual(parse_command("clear the queue").action, "hands.clear")
        self.assertEqual(parse_command("turn the camera on").action, "hands.camera_on")
        self.assertEqual(parse_command("turn the camera off").action, "hands.camera_off")


if __name__ == "__main__":
    unittest.main()
