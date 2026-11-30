import tempfile
import unittest

from modules.vocabulary.image_download import MAX_PREVIEW_BYTES, DownloadError
from modules.vocabulary.image_search import (
    LICENSE_TEXT,
    Preview,
    fetch_image,
    library_fields,
    search_with_previews,
)
from modules.vocabulary.pixabay_provider import ImageCandidate, ImageSearchError
from modules.vocabulary.vocabulary_library import VocabularyLibrary


def candidate(number):
    return ImageCandidate(
        provider="pixabay",
        image_id=str(number),
        preview_url=f"https://cdn.pixabay.com/photo/{number}_150.jpg",
        image_url=f"https://pixabay.com/get/{number}_1280.jpg",
        page_url=f"https://pixabay.com/photos/id-{number}/",
        author=f"author{number}",
        tags="tag",
        width=4000,
        height=2250,
    )


class FakeProvider:
    """Hace de Pixabay: devuelve lo que se le diga y anota las búsquedas."""

    def __init__(self, candidates=None, error=None):
        self.candidates = candidates or []
        self.error = error
        self.calls = []

    def search(self, word, meaning=""):
        self.calls.append((word, meaning))
        if self.error is not None:
            raise self.error
        return list(self.candidates)


class FakeDownloader:
    """Hace de internet: devuelve datos falsos y anota cada descarga."""

    def __init__(self, failing=()):
        self.failing = set(failing)
        self.calls = []

    def __call__(self, url, max_bytes=None):
        self.calls.append((url, max_bytes))
        if url in self.failing:
            raise DownloadError("fallo")
        return b"data:" + url.encode("utf-8"), ".jpg"


class SearchWithPreviewsTests(unittest.TestCase):
    def test_previews_keep_the_order_and_carry_the_thumbnail(self):
        candidates = [candidate(1), candidate(2), candidate(3)]
        provider = FakeProvider(candidates)
        downloader = FakeDownloader()
        result = search_with_previews(provider, "crowded", "train", downloader)

        self.assertEqual([p.candidate.image_id for p in result], ["1", "2", "3"])
        self.assertTrue(all(isinstance(p, Preview) for p in result))
        self.assertEqual(
            result[0].data, b"data:" + candidates[0].preview_url.encode("utf-8")
        )
        self.assertEqual(provider.calls, [("crowded", "train")])
        self.assertEqual(
            downloader.calls,
            [(c.preview_url, MAX_PREVIEW_BYTES) for c in candidates],
        )

    def test_a_thumbnail_that_fails_is_skipped(self):
        candidates = [candidate(1), candidate(2), candidate(3)]
        downloader = FakeDownloader(failing=[candidates[1].preview_url])
        result = search_with_previews(FakeProvider(candidates), "x", "", downloader)
        self.assertEqual([p.candidate.image_id for p in result], ["1", "3"])

    def test_if_every_thumbnail_fails_the_connection_is_blamed(self):
        candidates = [candidate(1), candidate(2)]
        downloader = FakeDownloader(failing=[c.preview_url for c in candidates])
        with self.assertRaises(ImageSearchError) as caught:
            search_with_previews(FakeProvider(candidates), "x", "", downloader)
        self.assertIn("conexión", str(caught.exception))

    def test_no_results_gives_an_empty_list_and_downloads_nothing(self):
        downloader = FakeDownloader()
        self.assertEqual(
            search_with_previews(FakeProvider([]), "zzzz", "", downloader), []
        )
        self.assertEqual(downloader.calls, [])

    def test_search_errors_are_passed_on(self):
        downloader = FakeDownloader()
        provider = FakeProvider(error=ImageSearchError("sin clave"))
        with self.assertRaises(ImageSearchError) as caught:
            search_with_previews(provider, "x", "", downloader)
        self.assertEqual(str(caught.exception), "sin clave")
        self.assertEqual(downloader.calls, [])


class FetchImageTests(unittest.TestCase):
    def test_the_full_size_image_is_downloaded_with_the_normal_limit(self):
        item = candidate(7)
        downloader = FakeDownloader()
        data, extension = fetch_image(item, downloader)
        self.assertEqual(data, b"data:" + item.image_url.encode("utf-8"))
        self.assertEqual(extension, ".jpg")
        # Sin límite propio: se usa el máximo normal de la descarga
        self.assertEqual(downloader.calls, [(item.image_url, None)])

    def test_a_failed_download_is_reported_as_an_error(self):
        item = candidate(7)
        downloader = FakeDownloader(failing=[item.image_url])
        with self.assertRaises(DownloadError):
            fetch_image(item, downloader)


class LibraryFieldsTests(unittest.TestCase):
    def test_the_fields_describe_the_source(self):
        self.assertEqual(
            library_fields(candidate(7)),
            {
                "provider": "pixabay",
                "image_ref": "7",
                "author": "author7",
                "license_info": LICENSE_TEXT,
                "source_url": "https://pixabay.com/photos/id-7/",
            },
        )

    def test_the_fields_fit_what_the_library_saves(self):
        with tempfile.TemporaryDirectory() as folder:
            library = VocabularyLibrary(folder)
            try:
                entry = library.save(
                    "crowded", definition="A place full of people.",
                    **library_fields(candidate(195893)),
                )
                self.assertEqual(entry.provider, "pixabay")
                self.assertEqual(entry.image_ref, "195893")
                self.assertEqual(entry.author, "author195893")
                self.assertEqual(entry.license_info, LICENSE_TEXT)
                self.assertEqual(
                    entry.source_url, "https://pixabay.com/photos/id-195893/"
                )
                self.assertEqual(library.get("crowded"), entry)
            finally:
                library.close()  # en Windows no se puede borrar un archivo abierto


if __name__ == "__main__":
    unittest.main()