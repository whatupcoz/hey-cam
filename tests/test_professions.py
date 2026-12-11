import unittest

from core.command_processor import clean_vocabulary_word
from core.professions import PROFESSIONS, profession_title
from core.vocab_card_layout import CARD_H, card_layout, last_row_bottom
from core.word_categories import CATEGORIES, context_hint, spoken_forms, spoken_prefixes
from modules.vocabulary.auto_lookup import AutoCard, to_session_entry
from modules.vocabulary.vocabulary_manager import VocabEntry


class TitleTests(unittest.TestCase):
    def test_the_example_of_the_teacher(self):
        self.assertEqual(profession_title("system engineering"), "system engineer")

    def test_every_listed_career_has_its_title(self):
        expected = {
            "psychology": "psychologist",
            "physiotherapy": "physiotherapist",
            "business administration": "business administrator",
            "law": "lawyer",
            "public accounting": "public accountant",
            "industrial engineering": "industrial engineer",
            "computer science": "computer scientist",
            "software engineering": "software engineer",
            "fashion design": "fashion designer",
            "graphic design": "graphic designer",
            "game development": "game developer",
            "animation": "animator",
            "nursing": "nurse",
            "data science": "data scientist",
            "ai development": "ai developer",
            "agronomy": "agronomist",
            "renewable energies engineering": "renewable energy engineer",
            "digital marketing": "digital marketer",
            "criminalistic": "criminalist",
        }
        for career, title in expected.items():
            with self.subTest(career=career):
                self.assertEqual(profession_title(career), title)

    def test_case_and_spaces_do_not_matter(self):
        self.assertEqual(profession_title("  Software   Engineering "), "software engineer")

    def test_other_words_have_no_title_unless_asked_as_a_profession(self):
        self.assertEqual(profession_title("harbor"), "")
        self.assertEqual(profession_title("chemical engineering"), "")
        self.assertEqual(profession_title("chemical engineering", "noun"), "")

    def test_a_new_career_asked_as_a_profession_gets_a_derived_title(self):
        cases = {
            "chemical engineering": "chemical engineer",
            "web design": "web designer",
            "biology": "biologist",
            "architecture": "",           # sin regla: no se inventa
            "mobile development": "mobile developer",
            "environmental science": "environmental scientist",
            "occupational therapy": "occupational therapist",
        }
        for career, title in cases.items():
            with self.subTest(career=career):
                self.assertEqual(profession_title(career, "profession"), title)

    def test_nothing_in_nothing_out(self):
        self.assertEqual(profession_title(""), "")
        self.assertEqual(profession_title(None, "profession"), "")

    def test_every_listed_career_can_be_said_to_the_voice_list(self):
        for career, title in PROFESSIONS:
            with self.subTest(career=career):
                self.assertEqual(clean_vocabulary_word(career), career)
                self.assertTrue(title)

    def test_no_career_is_listed_twice(self):
        names = [career for career, _ in PROFESSIONS]
        self.assertEqual(len(names), len(set(names)))


class ProfessionCategoryTests(unittest.TestCase):
    def test_it_is_a_known_type_with_two_spoken_forms(self):
        self.assertIn("profession", CATEGORIES)
        self.assertEqual(spoken_forms("profession"), ("profession", "career"))
        prefixes = spoken_prefixes()
        self.assertEqual(prefixes["profession"], "profession")
        self.assertEqual(prefixes["career"], "profession")

    def test_gemini_is_told_to_define_the_field(self):
        self.assertIn("field of study", context_hint("profession"))


class CardLayoutTests(unittest.TestCase):
    def test_everything_fits_inside_the_card_for_zero_to_three_rows(self):
        for rows in range(0, 4):
            with self.subTest(rows=rows):
                layout = card_layout(rows)
                self.assertLessEqual(last_row_bottom(layout, rows),
                                     CARD_H - 20)
                # la palabra va justo debajo de la imagen
                self.assertGreaterEqual(layout.word_top, 24 + layout.image_height)
                self.assertGreaterEqual(layout.rows_top,
                                        layout.word_top + layout.word_height)

    def test_three_rows_make_the_image_smaller_but_not_tiny(self):
        self.assertLess(card_layout(3).image_height, card_layout(2).image_height)
        self.assertGreaterEqual(card_layout(3).image_height, 300)

    def test_rows_never_overlap(self):
        for rows in (2, 3):
            layout = card_layout(rows)
            self.assertGreater(layout.row_step, layout.row_height)

    def test_out_of_range_counts_are_clamped(self):
        self.assertEqual(card_layout(-4), card_layout(0))
        self.assertEqual(card_layout(9), card_layout(3))


class CategoryReachesTheCardTests(unittest.TestCase):
    """La tarjeta lee entry.category: la entrada de la pantalla del aula tiene
    que traerlo (si no, la tarjeta se caia al dibujarse)."""

    def test_a_session_entry_has_a_category_even_if_nobody_set_it(self):
        self.assertEqual(VocabEntry("harbor").category, "")

    def test_the_card_from_the_lookup_keeps_the_category(self):
        card = AutoCard(word="web design", category="profession")
        self.assertEqual(to_session_entry(card, "").category, "profession")

    def test_the_card_without_a_category_stays_without_one(self):
        self.assertEqual(to_session_entry(AutoCard(word="harbor"), "").category, "")

    def test_the_category_does_not_change_the_entry_key(self):
        self.assertEqual(VocabEntry("law", category="profession").key,
                         VocabEntry("law").key)

    def test_the_title_is_found_from_a_session_entry(self):
        entry = VocabEntry("web design", category="profession")
        self.assertEqual(profession_title(entry.word, entry.category), "web designer")


class PhotoSearchTests(unittest.TestCase):
    def test_gemini_is_asked_for_a_photo_of_the_professional_at_work(self):
        from modules.vocabulary.gemini_provider import build_request

        _, body = build_request("nursing", "", category="profession")
        prompt = body["contents"][0]["parts"][0]["text"]
        self.assertIn("job title plus the place where they work", prompt)
        self.assertIn("Job title of the people in this field: nurse", prompt)

    def test_a_word_without_a_title_gets_no_title_line(self):
        from modules.vocabulary.gemini_provider import build_request

        _, body = build_request("harbor", "", category="noun")
        self.assertNotIn("Job title", body["contents"][0]["parts"][0]["text"])


if __name__ == "__main__":
    unittest.main()
