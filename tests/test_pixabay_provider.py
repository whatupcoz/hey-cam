import json
import tempfile
import unittest
import urllib.error
import urllib.parse
from pathlib import Path

from modules.vocabulary.pixabay_provider import (
    CACHE_SECONDS,
    RESULTS,
    TIMEOUT_SECONDS,
    ImageCandidate,
    ImageSearchError,
    PixabayProvider,
    build_url,
    clean_query,
    parse_hits,
)

KEY = "SECRETKEY123"
API = "https://pixabay.com/api/"

HIT = {
    "id": 195893,
    "pageURL": "https://pixabay.com/en/blossom-bloom-flower-195893/",
    "type": "photo",
    "tags": "blossom, bloom, flower",
    "previewURL": "https://cdn.pixabay.com/photo/2013/10/15/09/12/flower-195893_150.jpg",
    "webformatURL": "https://pixabay.com/get/35bbf209e13e39d2_640.jpg",
    "largeImageURL": "https://pixabay.com/get/ed6a99fd0a76647_1280.jpg",
    "imageWidth": 4000,
    "imageHeight": 2250,
    "user": "Josch13",
}
SAMPLE = {"total": 2, "totalHits": 2, "hits": [HIT, dict(HIT, id=73424, user="Other")]}


def body(data):
    return json.dumps(data).encode("utf-8")


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def read(self, size=-1):
        return self._data if size < 0 else self._data[:size]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeOpener:
    """Hace de internet: guarda cada petición y devuelve lo que se le diga."""

    def __init__(self, response=None, error=None):
        self.calls = []
        self.response = response
        self.error = error

    def __call__(self, request, timeout=None):
        self.calls.append((request, timeout))
        if self.error is not None:
            raise self.error
        return FakeResponse(self.response)


class FakeClock:
    def __init__(self):
        self.now = 1_000_000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


class QueryTests(unittest.TestCase):
    def test_clean_query_combines_word_and_meaning(self):
        self.assertEqual(clean_query("Crowded", "  In a Train "), "crowded in a train")
        self.assertEqual(clean_query("bank", "river"), "bank river")
        self.assertEqual(clean_query("  ", ""), "")

    def test_clean_query_is_limited_to_one_hundred_characters(self):
        self.assertEqual(len(clean_query("a" * 150)), 100)

    def test_build_url_asks_for_safe_horizontal_photos(self):
        parsed = urllib.parse.urlparse(build_url(KEY, "bank river"))
        query = urllib.parse.parse_qs(parsed.query)
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.netloc, "pixabay.com")
        self.assertEqual(query["key"], [KEY])
        self.assertEqual(query["q"], ["bank river"])
        self.assertEqual(query["image_type"], ["photo"])
        self.assertEqual(query["orientation"], ["horizontal"])
        self.assertEqual(query["safesearch"], ["true"])
        self.assertEqual(query["lang"], ["en"])
        self.assertEqual(query["per_page"], [str(RESULTS)])

    def test_build_url_never_asks_for_fewer_than_three_results(self):
        def per_page(results):
            parsed = urllib.parse.urlparse(build_url(KEY, "x", results=results))
            return urllib.parse.parse_qs(parsed.query)["per_page"]

        self.assertEqual(per_page(1), ["3"])
        self.assertEqual(per_page(10), ["10"])


class HitTests(unittest.TestCase):
    def test_parse_hits_reads_the_fields(self):
        candidates = parse_hits(SAMPLE)
        self.assertEqual(len(candidates), 2)
        self.assertEqual(
            candidates[0],
            ImageCandidate(
                provider="pixabay",
                image_id="195893",
                preview_url=HIT["previewURL"],
                image_url=HIT["largeImageURL"],
                page_url=HIT["pageURL"],
                author="Josch13",
                tags="blossom, bloom, flower",
                width=4000,
                height=2250,
            ),
        )
        self.assertEqual(candidates[1].image_id, "73424")
        self.assertEqual(candidates[1].author, "Other")

    def test_parse_hits_falls_back_to_the_medium_image(self):
        hit = {k: v for k, v in HIT.items() if k != "largeImageURL"}
        self.assertEqual(
            parse_hits({"hits": [hit]})[0].image_url, HIT["webformatURL"]
        )

    def test_parse_hits_skips_incomplete_results(self):
        no_preview = {k: v for k, v in HIT.items() if k != "previewURL"}
        no_id = {k: v for k, v in HIT.items() if k != "id"}
        candidates = parse_hits({"hits": [no_preview, no_id, "text", None, HIT]})
        self.assertEqual([c.image_id for c in candidates], ["195893"])

    def test_parse_hits_rejects_unexpected_shapes(self):
        for data in ({}, [], "x", None, {"hits": "x"}, {"hits": {}}):
            with self.assertRaises(ImageSearchError, msg=repr(data)):
                parse_hits(data)


class SearchTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.cache = self.root / "cache"
        self.clock = FakeClock()
        self.opener = FakeOpener(body(SAMPLE))
        self.key = KEY
        self.provider = PixabayProvider(
            lambda: self.key, self.cache, self.opener, self.clock
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_search_returns_candidates_and_asks_pixabay_once(self):
        candidates = self.provider.search("flower")
        self.assertEqual([c.image_id for c in candidates], ["195893", "73424"])
        self.assertEqual(len(self.opener.calls), 1)

    def test_the_request_carries_the_key_and_a_timeout(self):
        self.provider.search("flower")
        request, timeout = self.opener.calls[0]
        self.assertTrue(request.full_url.startswith(API))
        self.assertIn(KEY, request.full_url)
        self.assertIn("q=flower", request.full_url)
        self.assertEqual(timeout, TIMEOUT_SECONDS)
        self.assertEqual(request.get_header("User-agent"), "HeyCam/1.0")

    def test_no_results_is_not_an_error_and_is_cached_too(self):
        self.opener.response = body({"total": 0, "totalHits": 0, "hits": []})
        self.assertEqual(self.provider.search("zzzz"), [])
        self.assertEqual(self.provider.search("zzzz"), [])
        self.assertEqual(len(self.opener.calls), 1)

    def test_repeating_a_search_uses_the_cache(self):
        first = self.provider.search("flower")
        second = self.provider.search("Flower ")
        self.assertEqual(first, second)
        self.assertEqual(len(self.opener.calls), 1)

    def test_the_cache_expires_after_24_hours(self):
        self.provider.search("flower")
        self.clock.advance(CACHE_SECONDS - 1)
        self.provider.search("flower")
        self.assertEqual(len(self.opener.calls), 1)
        self.clock.advance(2)
        self.provider.search("flower")
        self.assertEqual(len(self.opener.calls), 2)

    def test_each_query_has_its_own_cache(self):
        self.provider.search("flower")
        self.provider.search("flower", "red")
        self.assertEqual(len(self.opener.calls), 2)
        self.provider.search("flower")
        self.provider.search("flower", "red")
        self.assertEqual(len(self.opener.calls), 2)

    def test_a_cached_search_does_not_need_a_key(self):
        self.provider.search("flower")
        self.key = ""
        self.assertEqual(len(self.provider.search("flower")), 2)
        self.assertEqual(len(self.opener.calls), 1)

    def test_a_missing_key_is_reported_without_asking_pixabay(self):
        self.key = ""
        with self.assertRaises(ImageSearchError) as caught:
            self.provider.search("flower")
        self.assertIn("clave", str(caught.exception))
        self.assertEqual(self.opener.calls, [])

    def test_the_key_is_read_on_every_search(self):
        self.key = None
        with self.assertRaises(ImageSearchError):
            self.provider.search("flower")
        self.key = KEY
        self.assertEqual(len(self.provider.search("flower")), 2)

    def test_an_empty_word_is_rejected(self):
        for word, meaning in (("  ", ""), ("", "")):
            with self.assertRaises(ImageSearchError):
                self.provider.search(word, meaning)
        self.assertEqual(self.opener.calls, [])

    def http_error(self, code):
        return urllib.error.HTTPError(API, code, "error", {}, None)

    def test_too_many_requests_message(self):
        self.opener.error = self.http_error(429)
        with self.assertRaises(ImageSearchError) as caught:
            self.provider.search("flower")
        self.assertIn("demasiadas", str(caught.exception))

    def test_rejected_key_message(self):
        for code in (400, 401, 403):
            self.opener.error = self.http_error(code)
            with self.assertRaises(ImageSearchError) as caught:
                self.provider.search("flower")
            self.assertIn("clave", str(caught.exception), code)

    def test_other_http_errors_mention_the_code(self):
        self.opener.error = self.http_error(500)
        with self.assertRaises(ImageSearchError) as caught:
            self.provider.search("flower")
        self.assertIn("500", str(caught.exception))

    def test_no_connection(self):
        self.opener.error = urllib.error.URLError("fallo de red")
        with self.assertRaises(ImageSearchError) as caught:
            self.provider.search("flower")
        self.assertIn("conexión", str(caught.exception))

    def test_timeout_and_os_errors_count_as_no_connection(self):
        for error in (TimeoutError(), OSError("boom")):
            self.opener.error = error
            with self.assertRaises(ImageSearchError) as caught:
                self.provider.search("flower")
            self.assertIn("conexión", str(caught.exception))

    def test_a_response_that_is_not_json_is_reported(self):
        for data in (b"esto no es json", b"\xff\xfe\xfa"):
            self.opener.response = data
            with self.assertRaises(ImageSearchError) as caught:
                self.provider.search("flower")
            self.assertIn("inesperado", str(caught.exception))

    def test_an_unexpected_structure_is_not_cached(self):
        self.opener.response = body({"hits": "x"})
        with self.assertRaises(ImageSearchError):
            self.provider.search("flower")
        self.assertEqual(list(self.cache.glob("*.json")), [])

    def test_failed_searches_are_not_cached(self):
        self.opener.error = urllib.error.URLError("fallo de red")
        with self.assertRaises(ImageSearchError):
            self.provider.search("flower")
        self.opener.error = None
        self.assertEqual(len(self.provider.search("flower")), 2)
        self.assertEqual(len(self.opener.calls), 2)

    def test_errors_never_contain_the_key(self):
        url_with_key = f"{API}?key={KEY}&q=flower"
        errors = (
            urllib.error.HTTPError(url_with_key, 429, "error", {}, None),
            urllib.error.HTTPError(url_with_key, 403, "error", {}, None),
            urllib.error.HTTPError(url_with_key, 500, "error", {}, None),
            urllib.error.URLError(f"no se pudo llegar a {url_with_key}"),
            OSError(f"fallo con {url_with_key}"),
        )
        for error in errors:
            self.opener.error = error
            with self.assertRaises(ImageSearchError) as caught:
                self.provider.search("flower")
            self.assertNotIn(KEY, str(caught.exception))
            self.assertTrue(caught.exception.__suppress_context__)

    def test_a_corrupted_cache_file_is_ignored(self):
        self.provider.search("flower")
        files = list(self.cache.glob("*.json"))
        self.assertEqual(len(files), 1)
        files[0].write_text("esto no es json", encoding="utf-8")
        self.assertEqual(len(self.provider.search("flower")), 2)
        self.assertEqual(len(self.opener.calls), 2)

    def test_a_broken_cache_folder_does_not_stop_searches(self):
        blocker = self.root / "blocker"
        blocker.write_text("soy un archivo, no una carpeta", encoding="utf-8")
        provider = PixabayProvider(
            lambda: KEY, blocker / "cache", self.opener, self.clock
        )
        self.assertEqual(len(provider.search("flower")), 2)
        self.assertEqual(len(provider.search("flower")), 2)
        self.assertEqual(len(self.opener.calls), 2)  # sin caché, pide cada vez

    def test_a_clock_that_goes_backwards_does_not_use_old_cache(self):
        self.provider.search("flower")
        self.clock.advance(-100)
        self.provider.search("flower")
        self.assertEqual(len(self.opener.calls), 2)




class RankingTests(unittest.TestCase):
    def hit(self, image_id, tags):
        from modules.vocabulary.pixabay_provider import ImageCandidate

        return ImageCandidate("pixabay", image_id, "p", "i", "u", "a", tags, 1, 1)

    def ids(self, candidates):
        return [c.image_id for c in candidates]

    def test_the_image_about_the_topic_goes_before_a_more_popular_one(self):
        from modules.vocabulary.pixabay_provider import rank_candidates

        popular = self.hit("1", "wheelchair, walking, park, nursing care")
        about_it = self.hit("2", "nurse, hospital, nursing, health")
        self.assertEqual(
            self.ids(rank_candidates([popular, about_it], "nurse hospital")),
            ["2", "1"],
        )

    def test_an_early_tag_beats_a_late_one(self):
        from modules.vocabulary.pixabay_provider import rank_candidates

        book = self.hit("1", "book, dictionary, pen, law")
        gavel = self.hit("2", "law, gavel, justice")
        self.assertEqual(self.ids(rank_candidates([book, gavel], "law")), ["2", "1"])

    def test_plurals_count_as_the_same_word(self):
        from modules.vocabulary.pixabay_provider import relevance

        self.assertGreater(relevance(self.hit("1", "nurses, hospital"), "nurse"), 0)

    def test_the_popularity_order_is_kept_when_nothing_tells_them_apart(self):
        from modules.vocabulary.pixabay_provider import rank_candidates

        first = self.hit("1", "sky")
        second = self.hit("2", "sea")
        self.assertEqual(self.ids(rank_candidates([first, second], "harbor")),
                         ["1", "2"])

    def test_images_without_tags_and_empty_searches_do_not_break(self):
        from modules.vocabulary.pixabay_provider import rank_candidates, relevance

        plain = self.hit("1", "")
        self.assertEqual(relevance(plain, "law"), 0.0)
        self.assertEqual(relevance(self.hit("2", "law"), ""), 0.0)
        self.assertEqual(self.ids(rank_candidates([], "law")), [])

    def test_filler_words_are_ignored(self):
        from modules.vocabulary.pixabay_provider import relevance

        self.assertEqual(relevance(self.hit("1", "the, of"), "the of"), 0.0)

    def test_the_provider_returns_only_the_best_ones_in_order(self):
        import tempfile

        from modules.vocabulary.pixabay_provider import PixabayProvider

        hits = [{"id": i, "previewURL": "p", "largeImageURL": "l",
                 "tags": "sky" if i != 7 else "law, gavel"} for i in range(1, 13)]

        class Response:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, limit=None):
                return self.body

        import json

        body = json.dumps({"hits": hits}).encode("utf-8")
        with tempfile.TemporaryDirectory() as folder:
            provider = PixabayProvider(
                lambda: "key", folder, opener=lambda request, timeout=0: Response(body)
            )
            found = provider.search("law")
        self.assertEqual(len(found), 8)
        self.assertEqual(found[0].image_id, "7")


if __name__ == "__main__":
    unittest.main()
