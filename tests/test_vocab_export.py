import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from core import vocab_export as ve
from core.settings import Settings

DAY = date(2026, 12, 11)


def entry(word, definition="", example="", category=""):
    return SimpleNamespace(word=word, definition=definition,
                           example=example, category=category)


WORDS = [
    entry("crowded", "Full of people.", "The bus was crowded.", "adjective"),
    entry("software engineering", "Making computer programs.",
          "She studies software engineering.", "profession"),
    entry("harbor"),
]


class TextTests(unittest.TestCase):
    def test_text_has_heading_and_every_word(self):
        text = ve.build_text(WORDS, DAY)
        self.assertTrue(text.startswith("Vocabulary - 11/12/2026"))
        self.assertIn("crowded (adjective)", text)
        self.assertIn("  Definition: Full of people.", text)
        self.assertIn("  Example: The bus was crowded.", text)
        self.assertIn("harbor", text)

    def test_professions_show_their_title(self):
        text = ve.build_text(WORDS, DAY)
        self.assertIn("  Title: software engineer", text)

    def test_a_word_without_definition_shows_no_empty_lines(self):
        text = ve.build_text([entry("harbor")], DAY)
        self.assertNotIn("Definition", text)
        self.assertNotIn("Example", text)

    def test_body_is_cut_with_a_note_when_too_long(self):
        many = [entry(f"word{i}", "d" * 80, "e" * 80) for i in range(40)]
        body = ve.build_body(many, DAY, limit=500)
        self.assertLessEqual(len(body), 700)
        self.assertIn("the rest is in the PDF", body)

    def test_short_body_has_everything(self):
        body = ve.build_body(WORDS, DAY)
        self.assertNotIn("the rest is in the PDF", body)
        self.assertIn("harbor", body)


class HtmlTests(unittest.TestCase):
    def test_html_escapes_the_text(self):
        html = ve.build_html([entry("a<b", "x & y", "<i>")], DAY)
        self.assertIn("a&lt;b", html)
        self.assertIn("x &amp; y", html)
        self.assertNotIn("<i>", html)

    def test_html_lists_every_word(self):
        html = ve.build_html(WORDS, DAY)
        for word in ("crowded", "software engineering", "harbor"):
            self.assertIn(word, html)
        self.assertIn("3 words", html)


class ImageHtmlTests(unittest.TestCase):
    def test_words_with_an_image_get_a_table_with_the_picture(self):
        html = ve.build_html(WORDS, DAY, {0: "word_image_0", 2: "word_image_2"})
        self.assertEqual(html.count("<img"), 2)
        self.assertIn('src="word_image_0"', html)
        self.assertIn("<table", html)

    def test_words_without_an_image_stay_as_plain_text(self):
        html = ve.build_html(WORDS, DAY, {0: "word_image_0"})
        self.assertEqual(html.count("<img"), 1)
        self.assertIn("software engineering", html)

    def test_without_images_there_are_no_pictures(self):
        self.assertNotIn("<img", ve.build_html(WORDS, DAY))
        self.assertNotIn("<table", ve.build_html(WORDS, DAY, {}))

    def test_the_text_is_the_same_with_or_without_pictures(self):
        plain = ve.build_html(WORDS, DAY)
        with_pictures = ve.build_html(WORDS, DAY, {1: "x"})
        for text in ("Definition:", "Making computer programs.", "Title:"):
            self.assertIn(text, plain)
            self.assertIn(text, with_pictures)


class EmailTests(unittest.TestCase):
    def test_valid_and_invalid_addresses(self):
        self.assertEqual(ve.clean_email(" ana@colombo.edu.co "), "ana@colombo.edu.co")
        for bad in ("", "ana", "ana@", "a b@c.co", None):
            self.assertEqual(ve.clean_email(bad), "")

    def test_gmail_link(self):
        url = ve.compose_url("gmail", "ana@x.co", "Hey Cam vocabulary", "hello world")
        parts = urlparse(url)
        self.assertEqual(parts.netloc, "mail.google.com")
        query = parse_qs(parts.query)
        self.assertEqual(query["to"], ["ana@x.co"])
        self.assertEqual(query["su"], ["Hey Cam vocabulary"])
        self.assertEqual(query["body"], ["hello world"])

    def test_outlook_link(self):
        url = ve.compose_url("outlook", "ana@x.co", "S", "b")
        parts = urlparse(url)
        self.assertEqual(parts.netloc, "outlook.office.com")
        self.assertEqual(parse_qs(parts.query)["subject"], ["S"])

    def test_unknown_provider_falls_back_to_gmail(self):
        self.assertEqual(ve.valid_provider("yahoo"), "gmail")

    def test_special_characters_survive_in_the_link(self):
        url = ve.compose_url("gmail", "a@b.co", "A&B", "x=1&y=2\nline")
        self.assertEqual(parse_qs(urlparse(url).query)["body"], ["x=1&y=2\nline"])


class NamesTests(unittest.TestCase):
    def test_file_name_has_date_and_time(self):
        moment = datetime(2026, 12, 11, 11, 23)
        self.assertEqual(ve.file_stem(moment), "Vocabulary 2026-12-11 1123")

    def test_two_summaries_in_one_day_get_different_names(self):
        first = ve.file_stem(datetime(2026, 12, 11, 9, 0))
        second = ve.file_stem(datetime(2026, 12, 11, 17, 45))
        self.assertNotEqual(first, second)

    def test_file_name_has_only_safe_characters(self):
        stem = ve.file_stem(datetime(2026, 12, 11, 11, 23))
        self.assertRegex(stem, r"^[A-Za-z0-9 .\-_]+$")

    def test_default_folder_is_under_documents(self):
        self.assertEqual(ve.default_folder().parts[-3:], ("Documents", "HeyCam", "Vocabulary"))


class SettingsTests(unittest.TestCase):
    def test_summary_settings_are_saved_and_cleaned(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({
                "summary_email": " ana@x.co ",
                "summary_webmail": "outlook",
                "summary_folder": "D:\\Mi carpeta",
                "summary_auto": False,
                "summary_images": True,
            }), encoding="utf-8")
            settings = Settings(path)
            settings.load()
            self.assertEqual(settings.get("summary_email"), "ana@x.co")
            self.assertEqual(settings.get("summary_webmail"), "outlook")
            self.assertEqual(settings.get("summary_folder"), "D:\\Mi carpeta")
            self.assertFalse(settings.get("summary_auto"))
            self.assertTrue(settings.get("summary_images"))

    def test_bad_values_fall_back_to_defaults(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            path = Path(folder) / "settings.json"
            path.write_text(json.dumps({
                "summary_email": 5, "summary_webmail": "yahoo",
                "summary_auto": "yes",
            }), encoding="utf-8")
            settings = Settings(path)
            settings.load()
            self.assertEqual(settings.get("summary_email"), "")
            self.assertEqual(settings.get("summary_webmail"), "gmail")
            self.assertTrue(settings.get("summary_auto"))
            self.assertFalse(settings.get("summary_images"))


class GroupLabelTests(unittest.TestCase):
    def test_file_stem_without_group_is_unchanged(self):
        self.assertEqual(
            ve.file_stem(datetime(2026, 12, 11, 11, 23)), "Vocabulary 2026-12-11 1123"
        )

    def test_file_stem_with_group_is_a_valid_file_name(self):
        stem = ve.file_stem(datetime(2026, 12, 11, 11, 23), "TA2.1 9:00 AM")
        self.assertEqual(stem, "Vocabulary TA2.1 9-00 AM 2026-12-11 1123")
        self.assertFalse(set(':\\/*?"<>|') & set(stem))

    def test_heading_carries_the_group(self):
        self.assertEqual(ve.heading_text(DAY), "Vocabulary - 11/12/2026")
        self.assertEqual(
            ve.heading_text(DAY, "Grupo 1"), "Vocabulary - Grupo 1 - 11/12/2026"
        )

    def test_group_reaches_text_body_and_html(self):
        self.assertIn("Grupo 1", ve.build_text(WORDS, DAY, "Grupo 1"))
        self.assertIn("Grupo 1", ve.build_body(WORDS, DAY, group="Grupo 1"))
        self.assertIn("Grupo 1", ve.build_html(WORDS, DAY, None, "Grupo 1"))

    def test_html_escapes_the_group(self):
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", ve.build_html(WORDS, DAY, None, "<b>x</b>"))


if __name__ == "__main__":
    unittest.main()
