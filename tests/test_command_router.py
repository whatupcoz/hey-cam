import unittest

from core.command_processor import Command
from core.command_router import CommandRouter


class CommandRouterTests(unittest.TestCase):
    def test_command_goes_to_the_handler_of_its_prefix(self):
        router = CommandRouter()
        seen = []
        router.register("timer", lambda c: seen.append(("timer", c)) or "ok timer")
        router.register("window", lambda c: seen.append(("window", c)) or "ok window")

        self.assertEqual(router.dispatch(Command("timer.start")), "ok timer")
        self.assertEqual(router.dispatch(Command("window.hide")), "ok window")
        self.assertEqual(
            seen,
            [("timer", Command("timer.start")), ("window", Command("window.hide"))],
        )

    def test_unknown_prefix_returns_none(self):
        router = CommandRouter()
        self.assertIsNone(router.dispatch(Command("tracker.show")))

    def test_handler_can_decline_by_returning_none(self):
        router = CommandRouter()
        router.register("timer", lambda c: None)
        self.assertIsNone(router.dispatch(Command("timer.start")))

    def test_the_command_is_passed_to_the_handler(self):
        router = CommandRouter()
        received = []
        router.register("timer", lambda c: received.append(c) or "ok")
        router.dispatch(Command("timer.add", 60))
        self.assertEqual(received, [Command("timer.add", 60)])

    def test_duplicate_prefix_is_rejected(self):
        router = CommandRouter()
        router.register("timer", lambda c: "a")
        with self.assertRaises(ValueError):
            router.register("timer", lambda c: "b")


if __name__ == "__main__":
    unittest.main()