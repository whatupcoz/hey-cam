import unittest

from core import command_processor as cp
from core.command_processor import command_help, parse_command, vosk_grammar
from core.layout import BOTTOM_RESERVE, top_band
from core.quick_help import (
    CLOSE_PHRASE,
    DESIGN_WIDTH,
    GLOW,
    HELP_SECONDS,
    TOPICS,
    TOPIC_PHRASES,
    card_size,
    close_button_rect,
    fit_scale,
    hit_close,
    quoted,
    remaining,
    topic_height,
    window_design_size,
)

ROWS_CHOSEN = {
    "timer": 3, "class_flow": 3, "leaderboard": 3,
    "groups": 4, "vocabulary": 6, "hands_up": 4, "screen": 2,
}


class ContentTests(unittest.TestCase):
    def test_each_card_has_the_rows_the_teacher_chose(self):
        self.assertEqual({k: len(t.rows) for k, t in TOPICS.items()}, ROWS_CHOSEN)

    def test_it_closes_by_itself_after_ten_seconds(self):
        self.assertEqual(HELP_SECONDS, 10)

    def test_rows_have_text_that_fits(self):
        for key, topic in TOPICS.items():
            for row in topic.rows:
                self.assertTrue(row.phrases and row.checks, key)
                self.assertLessEqual(len(row.note), 40, row.note)
                self.assertTrue(quoted(row).startswith("“"), key)

    def test_the_vocabulary_card_is_the_tallest_and_still_fits_1080p(self):
        heights = {k: topic_height(k) for k in TOPICS}
        self.assertEqual(max(heights, key=heights.get), "vocabulary")
        free = 1080 - 40 - top_band(1.0) - BOTTOM_RESERVE
        self.assertLessEqual(heights["vocabulary"] + 2 * GLOW, free)

    def test_the_card_is_smaller_than_the_first_version(self):
        self.assertLessEqual(DESIGN_WIDTH, 1000)
        self.assertLessEqual(topic_height("timer"), 360)


class PhraseTests(unittest.TestCase):
    def setUp(self):
        cp.set_tracker_students(range(1, 21))
        cp.set_vocabulary_words(["harbor", "pick up"])
        cp.set_vocabulary_categories({"pick up": "phrasal verb"})
        cp.set_classflow_stages(["Warm-up", "Analysis"])
        cp.set_choice_count(4)

    def tearDown(self):
        cp.set_tracker_students([])
        cp.set_vocabulary_words([])
        cp.set_vocabulary_categories({})
        cp.set_classflow_stages(None)
        cp.set_choice_count(0)

    def test_every_phrase_on_a_card_is_a_real_command(self):
        for key, topic in TOPICS.items():
            for row in topic.rows:
                for phrase in row.checks:
                    self.assertIsNotNone(
                        parse_command(phrase), f"{key}: {phrase}"
                    )

    def test_trigger_phrases(self):
        self.assertEqual(
            set(TOPIC_PHRASES),
            {"timer help", "class flow help", "leaderboard help",
             "groups help", "vocabulary help", "hands up help",
             "screen help"},
        )
        for phrase, key in TOPIC_PHRASES.items():
            command = parse_command(phrase)
            self.assertEqual(command.action, "help.show", phrase)
            self.assertEqual(command.text, key)

    def test_close_help(self):
        self.assertEqual(parse_command(CLOSE_PHRASE).action, "help.close")

    def test_phrases_are_in_the_grammar_even_without_students_or_words(self):
        self.tearDown()
        grammar = vosk_grammar()
        for phrase in list(TOPIC_PHRASES) + [CLOSE_PHRASE]:
            self.assertIn(phrase, grammar)

    def test_help_page_lists_them_once(self):
        shown = [line for _, lines in command_help() for line in lines]
        for phrase in list(TOPIC_PHRASES) + [CLOSE_PHRASE]:
            matches = [e for e in shown if e == phrase or e.startswith(phrase + " (")]
            self.assertEqual(len(matches), 1, phrase)


class SizeTests(unittest.TestCase):
    def test_normal_screen_keeps_the_screen_scale(self):
        for key in TOPICS:
            self.assertEqual(fit_scale(1.0, key, 1920, 880), 1.0)

    def test_it_shrinks_on_a_low_screen(self):
        scale = fit_scale(1.0, "vocabulary", 1920, 400)
        self.assertLess(scale, 1.0)
        _, height = card_size("vocabulary", scale)
        self.assertLessEqual(height, 400)

    def test_it_shrinks_on_a_narrow_screen(self):
        scale = fit_scale(1.0, "timer", 800, 880)
        width, _ = card_size("timer", scale)
        self.assertLessEqual(width, 800)

    def test_never_bigger_than_the_screen_scale_and_never_zero(self):
        for screen_scale in (0.5, 0.65, 1.0, 1.5):
            for key in TOPICS:
                scale = fit_scale(screen_scale, key, 3000, 3000)
                self.assertLessEqual(scale, screen_scale)
                self.assertGreater(scale, 0)
        self.assertGreater(fit_scale(1.0, "timer", 1, 1), 0)

    def test_card_size_at_scale_one_includes_the_glow(self):
        self.assertEqual(card_size("timer", 1.0), window_design_size("timer"))
        self.assertEqual(card_size("timer", 1.0)[0], DESIGN_WIDTH + 2 * GLOW)

    def test_the_close_button_is_inside_the_card_top_right(self):
        x, y, w, h = close_button_rect()
        self.assertGreater(x, GLOW + DESIGN_WIDTH / 2)
        self.assertLessEqual(x + w, GLOW + DESIGN_WIDTH)
        self.assertGreaterEqual(y, GLOW)
        self.assertTrue(hit_close(x + w / 2, y + h / 2))
        self.assertFalse(hit_close(GLOW + 40, y + h / 2))
        self.assertFalse(hit_close(x + w / 2, y + h + 60))

    def test_countdown_fraction(self):
        self.assertEqual(remaining(0), 1.0)
        self.assertEqual(remaining(HELP_SECONDS / 2), 0.5)
        self.assertEqual(remaining(HELP_SECONDS * 3), 0.0)


if __name__ == "__main__":
    unittest.main()
