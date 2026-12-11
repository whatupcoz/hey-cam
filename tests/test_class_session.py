import json
import unittest

from core.class_plan import default_plan
from core.class_scheduler import ADJUSTED, AHEAD, ON_TRACK
from core.class_session import ClassSession, MasterClock, SessionError

M = 60
OBJ, WARM, EXPO, ANAL, CTRL, FREE, FINAL = range(7)


class FakeTime:
    """Reloj falso: avanza solo cuando se le dice."""

    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t

    def advance(self, seconds):
        self.t += seconds


def make():
    fake = FakeTime()
    session = ClassSession(default_plan(), MasterClock(fake))
    return fake, session


def started():
    fake, session = make()
    session.start()
    return fake, session


class MasterClockTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeTime()
        self.clock = MasterClock(self.fake)

    def test_not_started_is_zero(self):
        self.assertFalse(self.clock.started)
        self.assertEqual(self.clock.elapsed(), 0.0)

    def test_counts_after_start(self):
        self.clock.start()
        self.fake.advance(90)
        self.assertEqual(self.clock.elapsed(), 90)
        self.assertTrue(self.clock.running)

    def test_start_twice_is_ignored(self):
        self.assertTrue(self.clock.start())
        self.fake.advance(10)
        self.assertFalse(self.clock.start())
        self.assertEqual(self.clock.elapsed(), 10)

    def test_pause_freezes_and_resume_continues(self):
        self.clock.start()
        self.fake.advance(60)
        self.assertTrue(self.clock.pause())
        self.fake.advance(600)
        self.assertEqual(self.clock.elapsed(), 60)
        self.assertTrue(self.clock.paused)
        self.assertTrue(self.clock.resume())
        self.fake.advance(30)
        self.assertEqual(self.clock.elapsed(), 90)

    def test_several_pauses(self):
        self.clock.start()
        for _ in range(3):
            self.fake.advance(10)
            self.clock.pause()
            self.fake.advance(100)
            self.clock.resume()
        self.assertEqual(self.clock.elapsed(), 30)

    def test_pause_and_resume_when_not_applicable(self):
        self.assertFalse(self.clock.pause())
        self.clock.start()
        self.assertFalse(self.clock.resume())
        self.clock.pause()
        self.assertFalse(self.clock.pause())

    def test_stop_freezes_for_good(self):
        self.clock.start()
        self.fake.advance(50)
        self.assertTrue(self.clock.stop())
        self.fake.advance(500)
        self.assertEqual(self.clock.elapsed(), 50)
        self.assertTrue(self.clock.stopped)
        self.assertFalse(self.clock.paused)
        self.assertFalse(self.clock.resume())
        self.assertFalse(self.clock.stop())

    def test_stop_while_paused_keeps_the_paused_time(self):
        self.clock.start()
        self.fake.advance(40)
        self.clock.pause()
        self.fake.advance(100)
        self.clock.stop()
        self.assertEqual(self.clock.elapsed(), 40)


class BeforeStartTests(unittest.TestCase):
    def test_idle_state(self):
        _, session = make()
        self.assertFalse(session.started)
        self.assertEqual(session.elapsed_seconds, 0)
        self.assertEqual(session.current_index, 0)
        self.assertEqual(session.schedule().state, ON_TRACK)

    def test_operations_need_a_started_class(self):
        _, session = make()
        for call in (session.pause, lambda: session.move_to(1),
                     lambda: session.report_in(1), session.finish,
                     lambda: session.skip(2)):
            with self.subTest(call=call):
                with self.assertRaises(SessionError):
                    call()

    def test_start_twice_raises(self):
        _, session = started()
        with self.assertRaises(SessionError):
            session.start()


class EstimateTests(unittest.TestCase):
    def test_estimated_stage_follows_the_clock(self):
        fake, session = started()
        fake.advance(5 * M - 1)
        self.assertEqual(session.estimated_index, OBJ)
        fake.advance(1)
        self.assertEqual(session.estimated_index, WARM)

    def test_without_reports_the_class_is_always_on_track(self):
        fake, session = started()
        for minutes in (3, 12, 47, 95):
            fake.advance(minutes * M)
            self.assertEqual(session.schedule().state, ON_TRACK)

    def test_skipping_changes_the_estimate(self):
        fake, session = started()
        session.skip(EXPO)
        fake.advance(15 * M)  # donde empezaria Exposure
        self.assertEqual(session.estimated_index, ANAL)


class Scenario10PauseTests(unittest.TestCase):
    def test_pause_freezes_the_estimate_and_the_end(self):
        fake, session = started()
        fake.advance(30 * M)
        before = session.schedule()
        session.pause()
        fake.advance(10 * M)
        during = session.schedule()
        self.assertEqual(during, before)
        self.assertTrue(session.paused)
        session.resume()
        fake.advance(5 * M)
        after = session.schedule()
        self.assertEqual(session.elapsed_seconds, 35 * M)
        self.assertEqual(after.remaining_total, 65 * M)

    def test_pause_and_resume_are_logged(self):
        fake, session = started()
        fake.advance(60)
        session.pause()
        session.resume()
        self.assertEqual([e.kind for e in session.events],
                         ["start", "pause", "resume"])

    def test_cannot_change_stage_while_paused(self):
        fake, session = started()
        session.pause()
        with self.assertRaises(SessionError):
            session.move_to(1)
        with self.assertRaises(SessionError):
            session.pause()

    def test_resume_when_running_does_nothing(self):
        _, session = started()
        session.resume()
        self.assertEqual([e.kind for e in session.events], ["start"])


class ReportInTests(unittest.TestCase):
    def test_confirming_the_estimate(self):
        fake, session = started()
        fake.advance(31 * M)
        session.report_in(ANAL)
        self.assertEqual(session.reported_index, ANAL)
        self.assertEqual(session.stage_started, 30 * M)
        self.assertEqual(session.elapsed_seconds, 31 * M)
        self.assertEqual(session.schedule().state, ON_TRACK)

    def test_correcting_never_resets_the_class_clock_and_readjusts_the_rest(self):
        fake, session = started()
        fake.advance(52 * M)
        self.assertEqual(session.estimated_index, CTRL)
        session.report_in(ANAL)
        sched = session.schedule()
        self.assertEqual(session.elapsed_seconds, 52 * M)
        self.assertEqual(sched.remaining_total, 48 * M)
        self.assertEqual(session.stage_started, 52 * M)   # cuenta desde ahora
        self.assertEqual(sched.overrun, 0)
        self.assertEqual(sched.state, ADJUSTED)
        # lo que queda de clase (48 min) se reparte entre Analysis y lo que sigue
        allotted = [info.allotted // M for info in sched.stages[ANAL:]]
        self.assertEqual(allotted, [15, 10, 15, 7])
        self.assertLessEqual(sum(allotted), 48)
        self.assertEqual(session.skipped, frozenset())

    def test_after_a_report_the_class_keeps_moving_by_itself(self):
        fake, session = started()
        fake.advance(52 * M)
        session.report_in(ANAL)
        fake.advance(15 * M)                  # 67 min: a Analysis le tocan 15:12
        self.assertEqual(session.current_index, ANAL)
        fake.advance(1 * M)                   # 68 min: ya se acabo, sigue sola
        self.assertEqual(session.current_index, CTRL)
        self.assertEqual(session.stage_started, 52 * M + 912)
        self.assertIsNone(session.reported_index)       # ya no es lo que dijo
        fake.advance(5 * M)
        self.assertEqual(session.current_index, CTRL)
        fake.advance(5 * M)                   # 78 min: Controlled Practice (10 min) termino
        self.assertEqual(session.current_index, FREE)

    def test_reporting_the_same_stage_twice_changes_nothing(self):
        fake, session = started()
        fake.advance(31 * M)
        session.report_in(ANAL)
        events = len(session.events)
        fake.advance(5 * M)
        session.report_in(ANAL)
        self.assertEqual(len(session.events), events)
        self.assertEqual(session.stage_started, 30 * M)

    def test_reporting_ahead_marks_the_skipped_stages(self):
        fake, session = started()
        fake.advance(40 * M)
        session.report_in(FINAL)
        self.assertEqual(session.skipped, frozenset([CTRL, FREE]))
        self.assertEqual(session.current_index, FINAL)
        self.assertEqual(session.stage_started, 40 * M)

    def test_index_is_clamped(self):
        fake, session = started()
        session.report_in(99)
        self.assertTrue(session.finished)


class MoveToTests(unittest.TestCase):
    def test_move_to_next_stage_starts_it_now(self):
        fake, session = started()
        fake.advance(4 * M)
        session.move_to(WARM)
        self.assertEqual(session.current_index, WARM)
        self.assertEqual(session.stage_started, 4 * M)
        self.assertEqual(session.skipped, frozenset())
        self.assertEqual(session.schedule().state, AHEAD)

    def test_move_to_the_current_stage_is_a_no_op(self):
        fake, session = started()
        events = len(session.events)
        session.move_to(OBJ)
        self.assertEqual(len(session.events), events)

    def test_skipping_over_a_stage_marks_it_skipped(self):
        fake, session = started()
        fake.advance(4 * M)
        session.move_to(EXPO)
        self.assertEqual(session.skipped, frozenset([WARM]))

    def test_going_back_unskips_the_target(self):
        fake, session = started()
        fake.advance(4 * M)
        session.move_to(EXPO)
        session.move_to(WARM)
        self.assertEqual(session.current_index, WARM)
        self.assertEqual(session.skipped, frozenset())

    def test_a_moved_stage_ends_by_itself_and_the_class_goes_on(self):
        fake, session = started()
        fake.advance(4 * M)
        session.move_to(WARM)
        fake.advance(9 * M)
        self.assertEqual(session.current_index, WARM)
        fake.advance(1 * M)                      # se acabaron sus 10 minutos
        self.assertEqual(session.current_index, EXPO)
        self.assertEqual(session.stage_started, 14 * M)
        fake.advance(20 * M)                     # 34 min: ya toca Analysis
        self.assertEqual(session.current_index, ANAL)
        self.assertEqual(session.schedule().overrun, 0)

    def test_next_stage_and_finish_at_the_end(self):
        fake, session = started()
        for _ in range(7):
            fake.advance(60)
            session.next_stage()
        self.assertTrue(session.finished)
        self.assertEqual(session.current_index, 7)
        self.assertTrue(session.schedule().finished)

    def test_move_beyond_the_end_finishes(self):
        _, session = started()
        session.move_to(50)
        self.assertTrue(session.finished)


class Scenario11VoiceAndManualTests(unittest.TestCase):
    def test_report_and_move_agree_when_the_change_happens_now(self):
        fake1, manual = started()
        fake2, voice = started()
        fake1.advance(4 * M)
        fake2.advance(4 * M)
        manual.move_to(WARM)
        voice.report_in(WARM)
        self.assertEqual(manual.schedule(), voice.schedule())
        self.assertEqual(manual.skipped, voice.skipped)

class AnnounceTests(unittest.TestCase):
    def test_a_later_stage_starts_now(self):
        fake, session = started()
        fake.advance(56 * M)
        self.assertEqual(session.announce(CTRL + 1), "moved")
        self.assertEqual(session.current_index, CTRL + 1)
        self.assertEqual(session.stage_started, 56 * M)

    def test_an_earlier_stage_is_a_correction_that_never_resets_the_class_clock(self):
        fake, session = started()
        fake.advance(52 * M)
        self.assertEqual(session.estimated_index, CTRL)
        self.assertEqual(session.announce(ANAL), "corrected")
        self.assertEqual(session.current_index, ANAL)
        self.assertEqual(session.stage_started, 52 * M)
        sched = session.schedule()
        self.assertEqual(sched.overrun, 0)
        self.assertEqual(sched.remaining_total, 48 * M)

    def test_the_stage_the_clock_expects_gets_confirmed(self):
        fake, session = started()
        fake.advance(31 * M)
        self.assertEqual(session.announce(ANAL), "confirmed")
        self.assertEqual(session.reported_index, ANAL)
        self.assertEqual(session.stage_started, 30 * M)
        fake.advance(18 * M)  # 49 min: a Analysis le queda 1 minuto
        self.assertEqual(session.current_index, ANAL)
        fake.advance(2 * M)   # 51 min: se acabo, sigue sola
        self.assertEqual(session.current_index, CTRL)

    def test_repeating_the_same_stage_changes_nothing(self):
        fake, session = started()
        fake.advance(31 * M)
        session.announce(ANAL)
        events = len(session.events)
        self.assertEqual(session.announce(ANAL), "same")
        self.assertEqual(len(session.events), events)

    def test_a_later_stage_skips_the_ones_in_between(self):
        fake, session = started()
        fake.advance(40 * M)
        session.announce(FINAL)
        self.assertEqual(session.skipped, frozenset([CTRL, FREE]))

    def test_it_needs_a_running_class(self):
        fake, session = started()
        session.pause()
        with self.assertRaises(SessionError):
            session.announce(ANAL)

class SkipTests(unittest.TestCase):
    def test_skip_a_future_stage(self):
        _, session = started()
        self.assertTrue(session.skip(CTRL))
        self.assertEqual(session.skipped, frozenset([CTRL]))
        self.assertEqual(session.schedule().stages[CTRL].status, "skipped")

    def test_current_stage_cannot_be_skipped(self):
        _, session = started()
        self.assertFalse(session.skip(OBJ))

    def test_invalid_or_repeated_skip(self):
        _, session = started()
        self.assertFalse(session.skip(-1))
        self.assertFalse(session.skip(99))
        session.skip(CTRL)
        self.assertFalse(session.skip(CTRL))

    def test_unskip(self):
        _, session = started()
        session.skip(CTRL)
        self.assertTrue(session.unskip(CTRL))
        self.assertFalse(session.unskip(CTRL))
        self.assertEqual(session.skipped, frozenset())


class FinishTests(unittest.TestCase):
    def test_finish_freezes_everything(self):
        fake, session = started()
        fake.advance(60 * M)
        session.finish()
        fake.advance(500)
        self.assertTrue(session.finished)
        self.assertEqual(session.elapsed_seconds, 60 * M)
        self.assertEqual(session.events[-1].kind, "finish")
        with self.assertRaises(SessionError):
            session.move_to(1)
        with self.assertRaises(SessionError):
            session.pause()

    def test_finish_twice_is_ignored(self):
        _, session = started()
        session.finish()
        count = len(session.events)
        session.finish()
        self.assertEqual(len(session.events), count)


class RecordTests(unittest.TestCase):
    def test_record_is_plain_json_data(self):
        fake, session = started()
        fake.advance(4 * M)
        session.move_to(EXPO)
        fake.advance(10 * M)
        session.finish()
        record = session.record()
        json.dumps(record)
        self.assertEqual(record["skipped"], [WARM])
        self.assertEqual(record["elapsed_seconds"], 14 * M)
        self.assertTrue(record["finished"])
        self.assertEqual(record["events"][0],
                         {"elapsed": 0, "kind": "start", "stage": -1})
        self.assertEqual(record["plan"], default_plan().to_dict())

    def test_session_never_modifies_the_plan(self):
        fake, session = started()
        snapshot = session.plan.to_dict()
        fake.advance(52 * M)
        session.report_in(ANAL)
        session.skip(FREE)
        session.schedule()
        self.assertEqual(session.plan.to_dict(), snapshot)




class AutoAdvanceTests(unittest.TestCase):
    def test_every_stage_change_is_logged_with_the_time_it_really_happened(self):
        fake, session = started()
        fake.advance(16 * M)   # sin mirar la clase durante 16 minutos
        self.assertEqual(session.current_index, EXPO)
        advances = [(e.elapsed, e.stage) for e in session.events
                    if e.kind == "advance"]
        self.assertEqual(advances, [(5 * M, WARM), (15 * M, EXPO)])

    def test_a_pause_stops_the_advance(self):
        fake, session = started()
        fake.advance(4 * M)
        session.pause()
        fake.advance(30 * M)
        self.assertEqual(session.current_index, OBJ)
        session.resume()
        fake.advance(2 * M)
        self.assertEqual(session.current_index, WARM)

    def test_skipping_a_later_stage_never_sends_the_class_back(self):
        fake, session = started()
        fake.advance(52 * M)
        session.report_in(ANAL)
        fake.advance(20 * M)
        before = session.current_index
        session.skip(FINAL)
        self.assertEqual(session.current_index, before)

    def test_a_skipped_stage_is_passed_over(self):
        fake, session = started()
        session.skip(WARM)
        fake.advance(5 * M)
        self.assertEqual(session.current_index, EXPO)

    def test_the_clock_alone_walks_through_the_whole_plan(self):
        fake, session = started()
        seen = []
        for _ in range(100):
            fake.advance(1 * M)
            index = session.current_index
            if not seen or seen[-1] != index:
                seen.append(index)
        self.assertEqual(seen, [0, 1, 2, 3, 4, 5, 6, 7])

    def test_tick_finishes_the_class_when_the_last_stage_ends(self):
        fake, session = started()
        fake.advance(99 * M)
        session.tick()
        self.assertFalse(session.finished)
        fake.advance(1 * M)
        session.tick()
        self.assertTrue(session.finished)
        self.assertEqual(session.events[-1].kind, "finish")

    def test_tick_does_nothing_before_the_class_or_while_paused(self):
        _, idle = make()
        idle.tick()
        fake, session = started()
        fake.advance(200 * M)
        session.pause()
        session.tick()
        self.assertFalse(session.finished)

    def test_reported_very_late_the_rest_goes_to_its_minimums_and_it_says_how_short(self):
        fake, session = started()
        fake.advance(70 * M)
        session.report_in(CTRL)             # se atraso mucho: sigue en Controlled Practice
        sched = session.schedule()
        self.assertEqual(sched.remaining_total, 30 * M)
        self.assertEqual([info.allotted for info in sched.stages[CTRL:]],
                         [10 * M, 14 * M, 7 * M])   # sus minimos
        self.assertEqual(sched.projected_overrun, 1 * M)


if __name__ == "__main__":
    unittest.main()
