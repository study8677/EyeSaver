import multiprocessing
import unittest
from unittest.mock import patch

from src.work_timer import WorkTimer


def toggle_at(timer, seconds):
    # A dashboard started with spawn has its own copy of the clock function.
    with patch("src.work_timer.monotonic", return_value=seconds):
        timer.toggle_pause()


class WorkTimerTests(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch("src.work_timer.monotonic", return_value=0))
        self.timer = WorkTimer()

    def test_short_and_long_pauses_preserve_remaining_work(self):
        for pause_minutes in (10, 60):
            with self.subTest(pause_minutes=pause_minutes):
                self.clock.return_value = 0
                timer = WorkTimer()
                self.clock.return_value = 20 * 60
                self.assertTrue(timer.toggle_pause())
                self.clock.return_value += pause_minutes * 60
                self.assertEqual(timer.snapshot(), (20 * 60, True))
                self.assertFalse(timer.restart_if_due(50 * 60))
                self.assertFalse(timer.toggle_pause())
                self.assertEqual(timer.snapshot(), (20 * 60, False))
                self.clock.return_value += 30 * 60 - 1
                self.assertFalse(timer.restart_if_due(50 * 60))
                self.clock.return_value += 1
                self.assertTrue(timer.restart_if_due(50 * 60))
                self.assertEqual(timer.snapshot(), (0, False))

    def test_repeated_pauses_add_only_active_intervals(self):
        for seconds in (0, 10, 25, 100):
            self.clock.return_value = seconds
            self.timer.toggle_pause()
        self.clock.return_value = 105
        self.assertEqual(self.timer.snapshot(), (20, False))

    def test_uninterrupted_cycle_restarts_once(self):
        self.clock.return_value = 2999
        self.assertFalse(self.timer.restart_if_due(3000))
        self.clock.return_value = 3000
        self.assertTrue(self.timer.restart_if_due(3000))
        self.assertFalse(self.timer.restart_if_due(3000))
        self.clock.return_value = 3010
        self.assertEqual(self.timer.snapshot(), (10, False))

    def test_pause_at_deadline_defers_reminder_until_resume(self):
        self.clock.return_value = 3000
        self.timer.toggle_pause()
        self.clock.return_value = 3600
        self.assertFalse(self.timer.restart_if_due(3000))
        self.timer.toggle_pause()
        self.assertTrue(self.timer.restart_if_due(3000))

    def test_parent_and_dashboard_can_resume_each_others_pauses(self):
        def dashboard_toggle(seconds):
            process = multiprocessing.Process(target=toggle_at, args=(self.timer, seconds))
            process.start()
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()
                process.join()
                self.fail("Dashboard did not finish toggling the timer")
            self.assertEqual(process.exitcode, 0)

        dashboard_toggle(20)
        self.clock.return_value = 50
        self.assertEqual(self.timer.snapshot(), (20, True))
        self.timer.toggle_pause()
        self.clock.return_value = 60
        self.timer.toggle_pause()
        dashboard_toggle(80)
        self.clock.return_value = 85
        self.assertEqual(self.timer.snapshot(), (35, False))
