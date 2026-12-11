import random
import unittest
from types import SimpleNamespace

from core import reward_time as rt
from core.command_processor import (
    Command,
    parse_command,
    set_reward_students,
    vosk_grammar,
)
from core.rewards import Reward
from core.tracker_store import TrackerError, TrackerStore


def student(number, name, tickets):
    return SimpleNamespace(number=number, name=name, tickets=tickets)


STUDENTS = [
    student(1, "Ana", 12),
    student(2, "Beto", 3),
    student(3, "Carla", 10),
    student(4, "Dani", 25),
    student(5, "Eva", 0),
]
PRIZE = Reward(1, "Candy", 10, "")


def make(**kwargs):
    return rt.RewardTime(PRIZE, STUDENTS, rng=random.Random(5), **kwargs)


class EligibilityTests(unittest.TestCase):
    def test_only_students_who_can_pay_are_eligible(self):
        self.assertEqual([c.number for c in make().eligible], [1, 3, 4])

    def test_exactly_the_price_is_enough(self):
        self.assertIn(3, [c.number for c in make().eligible])

    def test_absent_students_are_not_eligible(self):
        state = make(absent=[4])
        self.assertEqual([c.number for c in state.eligible], [1, 3])

    def test_nobody_eligible_means_empty_from_the_start(self):
        state = rt.RewardTime(Reward(1, "Car", 500, ""), STUDENTS)
        self.assertEqual(state.phase, rt.EMPTY)
        self.assertTrue(state.finished)


class RemovalTests(unittest.TestCase):
    def test_removing_a_student_takes_them_out_of_the_draw(self):
        state = make()
        person = state.remove(3)
        self.assertEqual(person.name, "Carla")
        self.assertEqual([c.number for c in state.candidates], [1, 4])

    def test_cannot_remove_someone_not_in_the_draw(self):
        with self.assertRaises(rt.RewardTimeError):
            make().remove(2)

    def test_cannot_remove_twice(self):
        state = make()
        state.remove(1)
        with self.assertRaises(rt.RewardTimeError):
            state.remove(1)

    def test_removing_everyone_ends_it_empty(self):
        state = make()
        for number in (1, 3, 4):
            state.remove(number)
        self.assertEqual(state.phase, rt.EMPTY)
        self.assertIsNone(state.draw() if state.phase == rt.INTRO else None)

    def test_cannot_remove_after_the_draw(self):
        state = make()
        state.draw()
        with self.assertRaises(rt.RewardTimeError):
            state.remove(1)


class DrawTests(unittest.TestCase):
    def test_the_winner_comes_from_the_remaining_students(self):
        for seed in range(30):
            state = rt.RewardTime(PRIZE, STUDENTS, rng=random.Random(seed))
            state.remove(4)
            self.assertIn(state.draw().number, (1, 3))

    def test_everyone_can_win_over_many_draws(self):
        winners = set()
        for seed in range(80):
            state = rt.RewardTime(PRIZE, STUDENTS, rng=random.Random(seed))
            winners.add(state.draw().number)
        self.assertEqual(winners, {1, 3, 4})

    def test_cannot_draw_twice_without_passing(self):
        state = make()
        state.draw()
        with self.assertRaises(rt.RewardTimeError):
            state.draw()

    def test_pass_draws_again_among_the_rest(self):
        state = make()
        first = state.draw()
        second = state.pass_prize()
        self.assertNotEqual(first.number, second.number)
        self.assertEqual(state.phase, rt.DRAWN)
        self.assertNotIn(first.number, [c.number for c in state.candidates])

    def test_passing_until_nobody_is_left_ends_empty(self):
        state = make()
        state.draw()
        state.pass_prize()
        state.pass_prize()
        self.assertIsNone(state.pass_prize())
        self.assertEqual(state.phase, rt.EMPTY)

    def test_pass_needs_a_winner(self):
        with self.assertRaises(rt.RewardTimeError):
            make().pass_prize()


class DeliveryTests(unittest.TestCase):
    def test_confirm_returns_the_winner(self):
        state = make()
        winner = state.draw()
        self.assertEqual(state.confirm(), winner)
        self.assertEqual(state.phase, rt.DELIVERED)

    def test_cannot_confirm_without_a_winner(self):
        with self.assertRaises(rt.RewardTimeError):
            make().confirm()

    def test_close_without_delivering_keeps_nothing(self):
        state = make()
        state.draw()
        state.close()
        self.assertEqual(state.phase, rt.CLOSED)
        self.assertIsNone(state.winner)

    def test_close_after_delivery_keeps_it_delivered(self):
        state = make()
        state.draw()
        state.confirm()
        state.close()
        self.assertEqual(state.phase, rt.DELIVERED)


class SpinTests(unittest.TestCase):
    def test_the_spin_always_ends_on_the_winner(self):
        numbers = [1, 3, 4, 7, 9]
        for seed in range(60):
            for winner in numbers:
                steps = rt.spin_steps(numbers, winner, random.Random(seed))
                self.assertEqual(steps[-1][0], winner)

    def test_the_spin_slows_down(self):
        steps = rt.spin_steps([1, 2, 3, 4], 3, random.Random(1))
        delays = [d for _, d in steps]
        self.assertEqual(delays, sorted(delays))
        self.assertLess(delays[0], delays[-1])
        self.assertGreaterEqual(len(steps), 18)

    def test_one_candidate_is_a_single_step(self):
        self.assertEqual(len(rt.spin_steps([5], 5)), 1)

    def test_winner_must_be_a_candidate(self):
        with self.assertRaises(ValueError):
            rt.spin_steps([1, 2], 9)


class ScreenTextTests(unittest.TestCase):
    def test_status_texts_follow_the_phase(self):
        state = make()
        self.assertIn("3 students", rt.status_text(state, "", False))
        state.remove(1)
        state.remove(3)
        self.assertEqual(rt.status_text(state, "", False),
                         "1 student can get this prize.")
        state.draw()
        self.assertEqual(rt.status_text(state, "Dani", True), "Prize reveal…")
        self.assertEqual(rt.status_text(state, "Dani", False),
                         "Congratulations, Dani!")
        state.confirm()
        self.assertEqual(rt.status_text(state, "Dani", False),
                         "Enjoy your prize, Dani!")

    def test_empty_text_says_it_stays_for_next_time(self):
        state = rt.RewardTime(Reward(1, "Car", 500, ""), STUDENTS)
        self.assertIn("stays for next time", rt.status_text(state, "", False))

    def test_grid_gets_more_columns_with_more_students(self):
        self.assertEqual(rt.grid_shape(6)[0], 1)
        self.assertEqual(rt.grid_shape(12)[0], 2)
        self.assertEqual(rt.grid_shape(20)[0], 3)
        for count in (1, 8, 16, 24):
            cols, w, h = rt.grid_shape(count)
            rows = -(-count // cols)
            self.assertLessEqual(rows * h + (rows - 1) * rt.GAP, 690 + 0.01)


class SpendTicketsTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo 1")
        self.store.add_students(self.class_id, ["Ana", "Beto"])
        for _ in range(3):
            self.store.give(self.class_id, 1, "tickets", 10)

    def tearDown(self):
        self.store.close()

    def tickets(self, number):
        return next(s.tickets for s in self.store.students(self.class_id)
                    if s.number == number)

    def test_spending_a_price_over_ten_works(self):
        result = self.store.spend_tickets(self.class_id, 1, 25)
        self.assertEqual(result.total, 5)
        self.assertEqual(self.tickets(1), 5)

    def test_not_enough_tickets_charges_nothing(self):
        with self.assertRaises(TrackerError):
            self.store.spend_tickets(self.class_id, 2, 5)
        self.assertEqual(self.tickets(2), 0)

    def test_undo_returns_the_tickets(self):
        self.store.spend_tickets(self.class_id, 1, 25)
        self.store.undo(self.class_id)
        self.assertEqual(self.tickets(1), 30)

    def test_other_students_keep_their_tickets(self):
        self.store.give(self.class_id, 2, "tickets", 4)
        self.store.spend_tickets(self.class_id, 1, 25)
        self.assertEqual(self.tickets(2), 4)

    def test_price_must_be_positive(self):
        with self.assertRaises(TrackerError):
            self.store.spend_tickets(self.class_id, 1, 0)


class RewardLessonTests(unittest.TestCase):
    def setUp(self):
        self.store = TrackerStore(":memory:")
        self.class_id = self.store.add_class("Grupo 1")

    def tearDown(self):
        self.store.close()

    def test_without_a_class_today_the_selector_decides(self):
        self.store.set_lesson(self.class_id, 6)
        self.assertEqual(self.store.reward_lesson(self.class_id), 6)

    def test_after_teaching_today_the_lesson_taught_counts(self):
        self.store.set_lesson(self.class_id, 4)
        self.store.set_taught(self.class_id, 4)
        self.store.set_lesson(self.class_id, 5)   # al terminar, sube sola
        self.assertEqual(self.store.reward_lesson(self.class_id), 4)

    def test_a_lesson_taught_on_another_day_is_ignored(self):
        self.store._set_meta(f"taught_{self.class_id}", "3|2020-01-01")
        self.store.set_lesson(self.class_id, 8)
        self.assertEqual(self.store.reward_lesson(self.class_id), 8)


class VoiceCommandTests(unittest.TestCase):
    def tearDown(self):
        set_reward_students(None)

    def test_reward_time_is_always_available(self):
        self.assertEqual(parse_command("reward time"), Command("reward.start"))
        self.assertIn("reward time", vosk_grammar())

    def test_controls_only_exist_during_reward_time(self):
        self.assertIsNone(parse_command("confirm prize"))
        self.assertIsNone(parse_command("remove student three"))
        set_reward_students([1, 3])
        self.assertEqual(parse_command("confirm prize"), Command("reward.confirm"))
        self.assertEqual(parse_command("pass prize"), Command("reward.pass"))
        self.assertEqual(parse_command("reveal the winner"), Command("reward.draw"))
        self.assertEqual(parse_command("close reward time"), Command("reward.close"))
        self.assertEqual(parse_command("remove student three"),
                         Command("reward.remove", target=3))

    def test_only_eligible_numbers_can_be_removed(self):
        set_reward_students([1, 3])
        self.assertIsNone(parse_command("remove student two"))

    def test_the_commands_go_away_when_it_ends(self):
        set_reward_students([1])
        set_reward_students(None)
        self.assertIsNone(parse_command("pass prize"))
        self.assertEqual(len(vosk_grammar()), len(set(vosk_grammar())))



class AutoStartPlanTests(unittest.TestCase):
    def test_a_normal_day_does_nothing(self):
        self.assertEqual(rt.auto_start_plan(False, True, 5), rt.AUTO_SKIP)
        self.assertEqual(rt.auto_start_plan(False, False, 0), rt.AUTO_SKIP)

    def test_a_reward_day_without_a_prize_warns_the_teacher(self):
        self.assertEqual(rt.auto_start_plan(True, False, 0), rt.AUTO_NO_PRIZE)

    def test_a_reward_day_with_nobody_able_does_not_open_the_screen(self):
        self.assertEqual(rt.auto_start_plan(True, True, 0), rt.AUTO_NOBODY)

    def test_a_reward_day_with_a_prize_and_contenders_starts(self):
        self.assertEqual(rt.auto_start_plan(True, True, 3), rt.AUTO_START)


class StudentGridTests(unittest.TestCase):
    def test_one_student_uses_one_column(self):
        self.assertEqual(rt.student_grid(1)[0], 1)

    def test_a_few_students_use_two_columns(self):
        for count in (2, 5, 12):
            self.assertEqual(rt.student_grid(count)[0], 2)

    def test_long_lists_use_more_columns_and_always_fit(self):
        self.assertEqual(rt.student_grid(13)[0], 3)
        for count in range(1, 33):
            cols, width, height = rt.student_grid(count)
            rows = -(-count // cols)
            self.assertLessEqual(cols * width + (cols - 1) * rt.GAP, 780.01)
            self.assertLessEqual(rows * height + (rows - 1) * rt.GAP, 385.01 + 30)

    def test_empty_list(self):
        self.assertEqual(rt.student_grid(0)[2], 0.0)

    def test_split_count_text(self):
        self.assertEqual(
            rt.split_count_text("5 students can get this prize. Who wants it?", 5),
            ("5 students", " can get this prize. Who wants it?"),
        )
        self.assertEqual(
            rt.split_count_text("1 student can get this prize.", 1),
            ("1 student", " can get this prize."),
        )
        self.assertEqual(
            rt.split_count_text("Congratulations, Ana!", 3),
            ("", "Congratulations, Ana!"),
        )


if __name__ == "__main__":
    unittest.main()
