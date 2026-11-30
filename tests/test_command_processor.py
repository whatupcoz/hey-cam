import unittest

from core.command_processor import (
    ALIASES,
    CANONICAL,
    COMMANDS,
    TRACKER_HELP_PATTERNS,
    VOCABULARY_HELP_PATTERNS,
    MAX_VOCABULARY_WORDS,
    clean_vocabulary_word,
    set_vocabulary_words,
    vocabulary_commands,
    Command,
    command_help,
    normalize,
    parse_command,
    set_tracker_students,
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
        self.assertEqual(
            len(shown),
            len(CANONICAL) + len(TRACKER_HELP_PATTERNS) + len(VOCABULARY_HELP_PATTERNS),
        )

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


class TrackerCommandTests(unittest.TestCase):
    def tearDown(self):
        set_tracker_students([])  # que un test no afecte a los demás

    def test_tracker_and_leaderboard_commands_are_always_available(self):
        self.assertEqual(parse_command("show tracker"), Command("tracker.show"))
        self.assertEqual(parse_command("hide tracker"), Command("tracker.hide"))
        self.assertEqual(
            parse_command("display leaderboard"), Command("tracker.board_show")
        )
        self.assertEqual(
            parse_command("leaderboard on"), Command("tracker.board_show")
        )
        self.assertEqual(
            parse_command("hide leaderboard"), Command("tracker.board_hide")
        )
        self.assertEqual(
            parse_command("leaderboard off"), Command("tracker.board_hide")
        )

    def test_show_leaderboard_is_not_a_command(self):
        # Vosk la confundía con "show me the board", que se dice en clase
        self.assertIsNone(parse_command("show leaderboard"))
        self.assertIsNone(parse_command("show me the board"))

    def test_ticket_phrases_exist_only_while_the_tracker_is_open(self):
        phrase = "give three tickets to number seven"
        self.assertIsNone(parse_command(phrase))
        set_tracker_students([7])
        self.assertEqual(parse_command(phrase), Command("tracker.tickets", 3, 7))
        set_tracker_students([])
        self.assertIsNone(parse_command(phrase))

    def test_only_active_student_numbers_have_phrases(self):
        set_tracker_students([1, 3])
        self.assertIsNotNone(parse_command("freeze number three"))
        self.assertIsNone(parse_command("freeze number two"))

    def test_every_amount_from_one_to_ten(self):
        set_tracker_students([1])
        words = ["one", "two", "three", "four", "five",
                 "six", "seven", "eight", "nine", "ten"]
        for amount, word in enumerate(words, start=1):
            noun = "ticket" if amount == 1 else "tickets"
            self.assertEqual(
                parse_command(f"give {word} {noun} to number one"),
                Command("tracker.tickets", amount, 1),
            )

    def test_singular_and_plural_of_ticket(self):
        set_tracker_students([1])
        self.assertIsNotNone(parse_command("give one ticket to number one"))
        self.assertIsNone(parse_command("give one tickets to number one"))
        self.assertIsNone(parse_command("give three ticket to number one"))

    def test_freeze_unfreeze_and_undo(self):
        set_tracker_students([2])
        self.assertEqual(
            parse_command("freeze number two"), Command("tracker.freeze", 1, 2)
        )
        self.assertEqual(
            parse_command("unfreeze number two"), Command("tracker.unfreeze", 1, 2)
        )
        self.assertEqual(parse_command("undo"), Command("tracker.undo"))

    def test_grammar_with_a_full_class_has_no_duplicates(self):
        base = len(vosk_grammar())
        set_tracker_students(list(range(1, 19)))
        grammar = vosk_grammar()
        self.assertEqual(len(grammar), len(set(grammar)))
        self.assertIn("give ten tickets to number eighteen", grammar)
        # 18 estudiantes: 10 cantidades + freeze + unfreeze cada uno, más
        # "undo", las 11 frases de grupos y las 18 de ver un equipo
        self.assertEqual(len(grammar), base + 18 * 12 + 1 + 11 + 18)

    def test_team_view_commands_exist_for_every_color(self):
        set_tracker_students([1])
        colors = [
            "blue", "green", "orange", "purple", "red",
            "yellow", "turquoise", "pink", "gray",
        ]
        for position, color in enumerate(colors):
            self.assertEqual(
                parse_command(f"show me {color} team"),
                Command("groups.team", position),
            )
            self.assertEqual(
                parse_command(f"display {color} team"),
                Command("groups.team", position),
            )

    def test_team_commands_need_the_tracker_open(self):
        self.assertIsNone(parse_command("show me yellow team"))
        set_tracker_students([1])
        self.assertIsNotNone(parse_command("show me yellow team"))
        set_tracker_students([])
        self.assertIsNone(parse_command("display yellow team"))

    def test_team_colors_match_the_groups_window(self):
        from core.command_processor import TEAM_COLOR_NAMES
        from interface.groups_display import TEAM_COLORS

        self.assertEqual(
            TEAM_COLOR_NAMES, [name.lower() for name, _, _ in TEAM_COLORS]
        )
        
    def test_group_commands_exist_only_while_the_tracker_is_open(self):
        self.assertIsNone(parse_command("create groups of three"))
        set_tracker_students([1, 2])
        self.assertEqual(
            parse_command("create groups of three"), Command("groups.create", 3)
        )
        self.assertEqual(parse_command("make pairs"), Command("groups.create", 2))
        self.assertEqual(
            parse_command("reshuffle the groups"), Command("groups.reshuffle")
        )
        self.assertEqual(
            parse_command("confirm the groups"), Command("groups.confirm")
        )
        self.assertEqual(parse_command("display groups"), Command("groups.show"))
        self.assertEqual(
            parse_command("show me the groups again"), Command("groups.show")
        )
        self.assertEqual(parse_command("hide groups"), Command("groups.hide"))
        set_tracker_students([])
        self.assertIsNone(parse_command("hide groups"))

    def test_every_group_size_from_two_to_six(self):
        set_tracker_students([1])
        for word, size in (
            ("two", 2), ("three", 3), ("four", 4), ("five", 5), ("six", 6)
        ):
            self.assertEqual(
                parse_command(f"create groups of {word}"),
                Command("groups.create", size),
            )

    def test_singular_group_is_not_a_command(self):
        set_tracker_students([1])
        self.assertIsNone(parse_command("create a group of three"))
        self.assertIsNone(parse_command("create groups of seven"))

class VocabularyCommandTests(unittest.TestCase):
    def tearDown(self):
        set_vocabulary_words([])  # que un test no afecte a los demás
        set_tracker_students([])

    def test_a_command_has_no_word_by_default(self):
        self.assertEqual(Command("timer.start").text, "")

    def test_without_words_there_are_no_vocabulary_phrases(self):
        before = vosk_grammar()
        self.assertIsNone(parse_command("next word"))
        self.assertIsNone(parse_command("what's the meaning of harbor"))
        set_vocabulary_words([])
        self.assertEqual(vosk_grammar(), before)

    def test_every_way_of_asking_for_a_word(self):
        set_vocabulary_words(["harbor"])
        expected = Command("vocabulary.show", text="harbor")
        for phrase in (
            "what's the meaning of harbor",
            "what is the meaning of harbor",
            "what does harbor mean",
            "define harbor",
        ):
            self.assertEqual(parse_command(phrase), expected, phrase)

    def test_only_listed_words_can_be_asked_for(self):
        set_vocabulary_words(["harbor"])
        self.assertIsNone(parse_command("define lantern"))
        self.assertIsNone(parse_command("what does lantern mean"))

    def test_the_control_commands(self):
        set_vocabulary_words(["harbor"])
        expected = {
            "next word": "vocabulary.next",
            "previous word": "vocabulary.previous",
            "pause vocabulary": "vocabulary.pause",
            "resume vocabulary": "vocabulary.resume",
            "hide definitions": "vocabulary.compact",
            "show definitions": "vocabulary.full",
            "repeat the example": "vocabulary.repeat",
            "change image": "vocabulary.change_image",
            "remove word": "vocabulary.remove",
        }
        for phrase, action in expected.items():
            self.assertEqual(parse_command(phrase), Command(action), phrase)

    def test_clean_vocabulary_word(self):
        self.assertEqual(clean_vocabulary_word("  Harbor "), "harbor")
        self.assertEqual(clean_vocabulary_word("Ice   Cream"), "ice cream")
        self.assertEqual(clean_vocabulary_word("don't"), "don't")
        self.assertEqual(clean_vocabulary_word("well-known"), "well-known")
        self.assertEqual(clean_vocabulary_word("a" * 40), "a" * 40)
        for bad in (
            "", "   ", "123", "harbor!", "1harbor", "-harbor", "ñandú",
            "a" * 41, "a;b",
        ):
            self.assertEqual(clean_vocabulary_word(bad), "", repr(bad))

    def test_duplicates_are_ignored(self):
        commands = vocabulary_commands(["harbor", "Harbor", " harbor "])
        self.assertEqual(len([p for p in commands if p.startswith("define ")]), 1)

    def test_invalid_words_are_ignored_and_empty_input_gives_no_phrases(self):
        self.assertEqual(vocabulary_commands([]), {})
        self.assertEqual(vocabulary_commands(["", "123", "!!!"]), {})
        self.assertIn("define harbor", vocabulary_commands(["123", "harbor"]))

    def test_the_number_of_phrases(self):
        commands = vocabulary_commands(["harbor", "lantern", "anchor"])
        self.assertEqual(len(commands), 9 + 3 * 4)

    def test_the_word_list_is_capped(self):
        words = [f"{chr(97 + i // 26)}{chr(97 + i % 26)}x" for i in range(400)]
        commands = vocabulary_commands(words)
        self.assertEqual(len(commands), 9 + MAX_VOCABULARY_WORDS * 4)

    def test_the_grammar_includes_the_vocabulary_phrases(self):
        base = len(vosk_grammar())
        set_vocabulary_words(["harbor", "lantern"])
        grammar = vosk_grammar()
        self.assertEqual(len(grammar), base + 9 + 2 * 4)
        self.assertEqual(len(grammar), len(set(grammar)))
        self.assertIn("what does lantern mean", grammar)
        self.assertEqual(grammar[-1], "[unk]")

    def test_vocabulary_and_tracker_phrases_work_together(self):
        set_tracker_students([1, 2])
        set_vocabulary_words(["harbor"])
        self.assertEqual(parse_command("undo"), Command("tracker.undo"))
        self.assertEqual(
            parse_command("define harbor"), Command("vocabulary.show", text="harbor")
        )
        self.assertEqual(parse_command("hide timer"), Command("window.hide"))

    def test_existing_commands_are_not_affected(self):
        set_vocabulary_words(["harbor"])
        self.assertEqual(parse_command("show controls"), Command("window.full"))
        self.assertEqual(parse_command("hide controls"), Command("window.compact"))
        self.assertIsNone(parse_command("show vocabulary list"))

    def test_phrases_are_case_insensitive(self):
        set_vocabulary_words(["harbor"])
        self.assertEqual(
            parse_command("What's The Meaning Of Harbor"),
            Command("vocabulary.show", text="harbor"),
        )

    def test_near_misses_are_not_commands(self):
        set_vocabulary_words(["harbor"])
        for phrase in (
            "what's the meaning of this word",
            "define the word",
            "hide your definitions",
            "next words",
            "what does harbor mean in Spanish",
        ):
            self.assertIsNone(parse_command(phrase), phrase)

    def test_the_help_has_a_vocabulary_group(self):
        groups = dict(command_help())
        titles = [title for title in groups if title.startswith("Vocabulario")]
        self.assertEqual(len(titles), 1)
        self.assertEqual(groups[titles[0]], list(VOCABULARY_HELP_PATTERNS))

if __name__ == "__main__":
    unittest.main()