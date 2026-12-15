import json
import unittest
import urllib.error
import urllib.request

from core.companion_server import CompanionServer

STATE = {
    "group": "Grupo 1",
    "lesson": 4,
    "stage": "Free Practice",
    "students": [{"number": 1, "name": "Ana"}, {"number": 2, "name": "Luis"}],
    "objectives": [{"code": "PAST", "label": "Past verbs"}],
}

# Sin proxy: las peticiones van directo a este mismo PC
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class CompanionServerTests(unittest.TestCase):
    def setUp(self):
        self.server = CompanionServer("<h1>Hey Cam</h1>", host="127.0.0.1", port=0)
        self.server.start()
        self.server.set_state(STATE)
        self.base = f"http://127.0.0.1:{self.server.port}"
        self.token = f"?t={self.server.token}"

    def tearDown(self):
        self.server.stop()

    def call(self, path, body=None, raw=None, token=True):
        url = self.base + path + (self.token if token else "")
        data = raw if raw is not None else (
            None if body is None else json.dumps(body).encode("utf-8")
        )
        request = urllib.request.Request(
            url, data=data, method="GET" if data is None else "POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with OPENER.open(request, timeout=3) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def test_wrong_token_is_refused(self):
        status, _ = self.call("/api/state", token=False)
        self.assertEqual(status, 403)
        self.assertEqual(self.server.pending(), [])

    def test_page_is_served(self):
        status, body = self.call("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Hey Cam", body)

    def test_phone_is_not_connected_until_it_talks(self):
        self.assertFalse(self.server.phone_connected())
        self.call("/api/state")
        self.assertTrue(self.server.phone_connected())

    def test_wrong_token_does_not_count_as_connected(self):
        self.call("/api/state", token=False)
        self.assertFalse(self.server.phone_connected())

    def test_phone_stops_being_connected_after_a_while(self):
        self.call("/api/state")
        later = __import__("time").monotonic() + 60
        self.assertFalse(self.server.phone_connected(now=later))

    def test_state_is_served(self):
        status, body = self.call("/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), STATE)

    def test_valid_note_is_queued_once(self):
        status, _ = self.call("/api/note", {"number": 2, "code": "sp",
                                            "modifier": "minus"})
        self.assertEqual(status, 202)
        self.assertEqual(self.server.pending(), [{
            "kind": "note", "number": 2, "code": "SP", "modifier": "minus",
            "aspect": "", "detail": "",
        }])
        self.assertEqual(self.server.pending(), [])   # la cola queda vacia

    def test_objective_note_with_aspect_and_detail(self):
        status, _ = self.call("/api/note", {
            "number": 1, "code": "PAST", "modifier": "minus",
            "aspect": "PR", "detail": "  worked  ",
        })
        self.assertEqual(status, 202)
        item = self.server.pending()[0]
        self.assertEqual((item["code"], item["aspect"], item["detail"]),
                         ("PAST", "PR", "worked"))

    def test_unknown_student_is_rejected(self):
        status, body = self.call("/api/note", {"number": 9, "code": "P",
                                               "modifier": "plus"})
        self.assertEqual(status, 400)
        self.assertIn("9", json.loads(body)["error"])
        self.assertEqual(self.server.pending(), [])

    def test_unknown_code_is_rejected(self):
        status, _ = self.call("/api/note", {"number": 1, "code": "BE",
                                            "modifier": "plus"})
        self.assertEqual(status, 400)
        self.assertEqual(self.server.pending(), [])

    def test_undo_is_queued(self):
        status, _ = self.call("/api/undo", {})
        self.assertEqual(status, 202)
        self.assertEqual(self.server.pending(), [{"kind": "undo"}])

    def test_slide_action_is_queued(self):
        status, _ = self.call("/api/slide", {"action": "next"})
        self.assertEqual(status, 202)
        self.assertEqual(self.server.pending(), [{"kind": "slide", "action": "next"}])

    def test_unknown_slide_action_is_rejected(self):
        status, _ = self.call("/api/slide", {"action": "delete"})
        self.assertEqual(status, 400)
        self.assertEqual(self.server.pending(), [])

    def test_bad_json_is_rejected(self):
        status, _ = self.call("/api/note", raw=b"not json")
        self.assertEqual(status, 400)
        self.assertEqual(self.server.pending(), [])

    def test_address_and_stop(self):
        address = self.server.address("192.168.1.50")
        self.assertEqual(
            address,
            f"http://192.168.1.50:{self.server.port}/?t={self.server.token}",
        )
        self.server.stop()
        self.assertFalse(self.server.running)
        self.assertIsNone(self.server.port)


if __name__ == "__main__":
    unittest.main()