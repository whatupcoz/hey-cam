import tempfile
import threading
import unittest
from pathlib import Path

from core import crash_diagnostics as diag


class CrashDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        diag._grammar_hash = None

    def tearDown(self):
        if diag._crash_file is not None:
            diag._crash_file.close()
            diag._crash_file = None

    def test_enable_writes_a_header_in_crash_log(self):
        self.assertTrue(diag.enable(self.folder, install_handler=False))
        text = (self.folder / diag.CRASH_LOG).read_text(encoding="utf-8")
        self.assertIn("Hey Cam iniciado", text)

    def test_a_big_crash_log_is_rotated(self):
        (self.folder / diag.CRASH_LOG).write_text("x" * (diag.MAX_LOG_BYTES + 1))
        diag.enable(self.folder, install_handler=False)
        self.assertTrue((self.folder / diag.OLD_CRASH_LOG).exists())
        self.assertLess((self.folder / diag.CRASH_LOG).stat().st_size, 200)

    def test_enable_never_raises_when_the_folder_is_not_writable(self):
        blocker = self.folder / "file"
        blocker.write_text("x")
        self.assertFalse(diag.enable(blocker / "inside", install_handler=False))

    def test_audio_is_replaced_not_accumulated(self):
        diag.save_audio(b"1234", self.folder)
        diag.save_audio(b"ab", self.folder)
        self.assertEqual((self.folder / diag.AUDIO_FILE).read_bytes(), b"ab")

    def test_grammar_is_written_only_when_it_changes(self):
        self.assertTrue(diag.save_grammar(["a", "b"], self.folder))
        self.assertFalse(diag.save_grammar(["a", "b"], self.folder))
        self.assertTrue(diag.save_grammar(["a", "b", "c"], self.folder))
        self.assertIn('"c"', (self.folder / diag.GRAMMAR_FILE).read_text())

    def test_step_logs_start_and_end(self):
        with self.assertLogs("heycam", level="INFO") as logs:
            with diag.step("prueba"):
                pass
        joined = " ".join(logs.output)
        self.assertIn("prueba: inicio", joined)
        self.assertIn("prueba: fin", joined)

    def test_step_logs_the_error_and_lets_it_pass(self):
        with self.assertLogs("heycam", level="INFO") as logs:
            with self.assertRaises(ValueError):
                with diag.step("falla"):
                    raise ValueError("boom")
        self.assertIn("ERROR ValueError", " ".join(logs.output))

    def test_lock_can_be_taken_twice_by_the_same_thread(self):
        with diag.VOSK_LOCK:
            with diag.VOSK_LOCK:
                pass

    def test_lock_makes_two_threads_take_turns(self):
        inside = []
        overlap = []

        def work():
            with diag.VOSK_LOCK:
                inside.append(1)
                if len(inside) > 1:
                    overlap.append(True)
                threading.Event().wait(0.02)
                inside.pop()

        threads = [threading.Thread(target=work) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(overlap, [])


if __name__ == "__main__":
    unittest.main()
