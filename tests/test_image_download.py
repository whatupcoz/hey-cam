import unittest
import urllib.error

from modules.vocabulary.image_download import (
    TIMEOUT_SECONDS,
    DownloadError,
    detect_extension,
    download_image,
    is_allowed_url,
)

PNG_HEADER = b"\x89PNG\r\n\x1a\n"
PNG = PNG_HEADER + b"0" * 50
JPG = b"\xff\xd8\xff\xe0" + b"0" * 50
GIF = b"GIF89a" + b"0" * 50
WEBP = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"0" * 50
GOOD_URL = "https://pixabay.com/get/ed6a99fd0a76647_1280.jpg"


class FakeResponse:
    def __init__(self, data, final_url):
        self._data = data
        self._final_url = final_url
        self.last_size = None

    def read(self, size=-1):
        self.last_size = size
        return self._data if size < 0 else self._data[:size]

    def geturl(self):
        return self._final_url

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class NoUrlResponse:
    """Una respuesta que no sabe decir su dirección final."""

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

    def __init__(self, data=PNG, final_url=None, error=None, with_url=True):
        self.calls = []
        self.data = data
        self.final_url = final_url
        self.error = error
        self.with_url = with_url
        self.last_response = None

    def __call__(self, request, timeout=None):
        self.calls.append((request, timeout))
        if self.error is not None:
            raise self.error
        if not self.with_url:
            return NoUrlResponse(self.data)
        self.last_response = FakeResponse(
            self.data, self.final_url or request.full_url
        )
        return self.last_response


class UrlTests(unittest.TestCase):
    def test_pixabay_urls_are_allowed(self):
        for url in (
            "https://pixabay.com/get/x.jpg",
            "https://cdn.pixabay.com/photo/a.jpg",
            "HTTPS://CDN.PIXABAY.COM/a.jpg",
        ):
            self.assertTrue(is_allowed_url(url), url)

    def test_other_urls_are_rejected(self):
        for url in (
            "http://pixabay.com/x.jpg",
            "https://evil.com/pixabay.com",
            "https://pixabay.com.evil.com/x.jpg",
            "https://notpixabay.com/x.jpg",
            "https://pixabay.com@evil.com/x.jpg",
            "ftp://pixabay.com/x.jpg",
            "file:///C:/secret.txt",
            "",
            None,
        ):
            self.assertFalse(is_allowed_url(url), repr(url))


class ExtensionTests(unittest.TestCase):
    def test_known_image_types_are_detected(self):
        self.assertEqual(detect_extension(PNG), ".png")
        self.assertEqual(detect_extension(JPG), ".jpg")
        self.assertEqual(detect_extension(GIF), ".gif")
        self.assertEqual(detect_extension(b"GIF87a" + b"0" * 10), ".gif")
        self.assertEqual(detect_extension(WEBP), ".webp")

    def test_unknown_data_is_not_an_image(self):
        for data in (
            b"",
            b"<html><body>no soy una imagen</body></html>",
            b"RIFF\x00\x00\x00\x00WAVEfmt ",
            b"MZ\x90\x00",
            b"%PDF-1.4",
        ):
            self.assertIsNone(detect_extension(data), data)


class DownloadTests(unittest.TestCase):
    def test_a_valid_image_is_returned_with_its_extension(self):
        for data, extension in (
            (PNG, ".png"), (JPG, ".jpg"), (GIF, ".gif"), (WEBP, ".webp")
        ):
            self.assertEqual(
                download_image(GOOD_URL, FakeOpener(data)), (data, extension)
            )

    def test_the_extension_comes_from_the_content_not_the_name(self):
        opener = FakeOpener(JPG)
        _data, extension = download_image("https://pixabay.com/get/x.png", opener)
        self.assertEqual(extension, ".jpg")

    def test_the_request_has_a_user_agent_and_a_timeout(self):
        opener = FakeOpener(PNG)
        download_image(GOOD_URL, opener)
        request, timeout = opener.calls[0]
        self.assertEqual(request.full_url, GOOD_URL)
        self.assertEqual(request.get_header("User-agent"), "HeyCam/1.0")
        self.assertEqual(timeout, TIMEOUT_SECONDS)

    def test_urls_outside_pixabay_are_never_requested(self):
        opener = FakeOpener(PNG)
        for url in ("https://evil.com/a.png", "http://pixabay.com/a.png", ""):
            with self.assertRaises(DownloadError):
                download_image(url, opener)
        self.assertEqual(opener.calls, [])

    def test_a_redirect_to_another_site_is_rejected(self):
        opener = FakeOpener(PNG, final_url="https://evil.com/a.png")
        with self.assertRaises(DownloadError) as caught:
            download_image(GOOD_URL, opener)
        self.assertIn("otro sitio", str(caught.exception))

    def test_a_redirect_inside_pixabay_is_fine(self):
        opener = FakeOpener(PNG, final_url="https://cdn.pixabay.com/photo/x.jpg")
        self.assertEqual(download_image(GOOD_URL, opener), (PNG, ".png"))

    def test_a_response_without_a_final_address_still_works(self):
        opener = FakeOpener(PNG, with_url=False)
        self.assertEqual(download_image(GOOD_URL, opener), (PNG, ".png"))

    def test_the_download_is_capped_in_memory(self):
        opener = FakeOpener(PNG_HEADER + b"0" * 200)
        with self.assertRaises(DownloadError):
            download_image(GOOD_URL, opener, max_bytes=100)
        self.assertEqual(opener.last_response.last_size, 101)

    def test_an_image_exactly_at_the_limit_is_accepted(self):
        data = PNG_HEADER + b"0" * 92  # 100 bytes
        self.assertEqual(
            download_image(GOOD_URL, FakeOpener(data), max_bytes=100), (data, ".png")
        )

    def test_an_image_over_the_limit_is_rejected(self):
        data = PNG_HEADER + b"0" * 93  # 101 bytes
        with self.assertRaises(DownloadError) as caught:
            download_image(GOOD_URL, FakeOpener(data), max_bytes=100)
        self.assertIn("grande", str(caught.exception))

    def test_a_web_page_is_not_an_image(self):
        opener = FakeOpener(b"<html><body>Error</body></html>")
        with self.assertRaises(DownloadError) as caught:
            download_image(GOOD_URL, opener)
        self.assertIn("no es una imagen", str(caught.exception))

    def test_http_errors_mention_the_code(self):
        error = urllib.error.HTTPError(GOOD_URL, 404, "Not Found", {}, None)
        with self.assertRaises(DownloadError) as caught:
            download_image(GOOD_URL, FakeOpener(error=error))
        self.assertIn("404", str(caught.exception))

    def test_no_connection_errors(self):
        for error in (
            urllib.error.URLError("fallo de red"),
            TimeoutError(),
            OSError("boom"),
        ):
            with self.assertRaises(DownloadError) as caught:
                download_image(GOOD_URL, FakeOpener(error=error))
            self.assertIn("conexión", str(caught.exception))


if __name__ == "__main__":
    unittest.main()