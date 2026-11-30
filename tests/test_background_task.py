import threading
import time
import unittest

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer

from interface.background_task import _active, run_in_background


def wait_for(condition, timeout=5.0):
    """Deja correr los eventos de Qt hasta que se cumpla la condición (o pase el
    tiempo). Es lo que hace la ventana de verdad para recibir los resultados."""
    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(10)
    deadline = time.monotonic() + timeout

    def check():
        if condition() or time.monotonic() > deadline:
            loop.quit()

    timer.timeout.connect(check)
    timer.start()
    loop.exec()
    timer.stop()
    return condition()


class BackgroundTaskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def test_the_result_reaches_the_callback(self):
        results = []
        run_in_background(lambda: 21 * 2, lambda r, e: results.append((r, e)))
        self.assertTrue(wait_for(lambda: results))
        self.assertEqual(results, [(42, None)])

    def test_an_error_is_delivered_as_an_error(self):
        results = []

        def fail():
            raise ValueError("boom")

        run_in_background(fail, lambda r, e: results.append((r, e)))
        self.assertTrue(wait_for(lambda: results))
        result, error = results[0]
        self.assertIsNone(result)
        self.assertIsInstance(error, ValueError)
        self.assertEqual(str(error), "boom")

    def test_the_task_runs_elsewhere_and_the_callback_on_the_main_thread(self):
        threads = {}

        def work():
            threads["task"] = threading.current_thread()
            return 1

        def done(result, error):
            threads["callback"] = threading.current_thread()

        run_in_background(work, done)
        self.assertTrue(wait_for(lambda: "callback" in threads))
        self.assertIsNot(threads["task"], threading.main_thread())
        self.assertIs(threads["callback"], threading.main_thread())

    def test_asking_for_a_slow_task_does_not_block_the_caller(self):
        release = threading.Event()
        results = []

        def slow():
            release.wait(5)
            return "done"

        started = time.monotonic()
        run_in_background(slow, lambda r, e: results.append((r, e)))
        self.assertLess(time.monotonic() - started, 1.0)
        self.assertEqual(results, [])  # todavía no terminó
        release.set()
        self.assertTrue(wait_for(lambda: results))
        self.assertEqual(results, [("done", None)])

    def test_several_tasks_are_all_delivered(self):
        results = []
        for number in range(5):
            run_in_background(
                lambda n=number: n * n, lambda r, e: results.append(r)
            )
        self.assertTrue(wait_for(lambda: len(results) == 5))
        self.assertEqual(sorted(results), [0, 1, 4, 9, 16])

    def test_finished_jobs_are_released(self):
        results = []
        run_in_background(lambda: 1, lambda r, e: results.append(r))
        self.assertTrue(wait_for(lambda: results))
        wait_for(lambda: not _active)
        self.assertEqual(len(_active), 0)


if __name__ == "__main__":
    unittest.main()