import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from main import EyeSaverApp


class FakeValue:
    def __init__(self, value):
        self.value = value


class FakeConfig:
    def __init__(self):
        self.count = 0

    def get(self, key):
        return {'work_duration': 1, 'sound_enabled': False}[key]

    def increment_rest_count(self):
        self.count += 1


class FakeClock:
    def __init__(self, app):
        self.app = app
        self.now = 60.0
        self.sleeps = 0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps += 1
        self.now += seconds


def make_app():
    app = EyeSaverApp.__new__(EyeSaverApp)
    app.running = True
    app.shared_paused = FakeValue(0)
    app.shared_last_rest_time = FakeValue(0.0)
    app.config_manager = FakeConfig()
    return app


class TimerTests(unittest.TestCase):
    def test_failed_notification_does_not_repeat_until_next_interval(self):
        app = make_app()
        clock = FakeClock(app)
        calls = []

        def notify(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise RuntimeError('backend unavailable')
            app.running = False

        with patch('main.time.time', side_effect=clock.time), patch('main.time.sleep', side_effect=clock.sleep), patch('main.notification.notify', side_effect=notify):
            app.timer_loop()

        self.assertEqual(len(calls), 2)
        self.assertEqual(app.config_manager.count, 2)
        self.assertEqual(app.last_rest_time, 120.0)
        self.assertEqual(clock.sleeps, 61)

    def test_persistence_failure_is_not_hidden(self):
        app = make_app()
        app.config_manager.increment_rest_count = Mock(side_effect=RuntimeError('cannot save'))

        with self.assertRaises(RuntimeError), patch('main.notification.notify') as notify:
            app.notify_rest()

        notify.assert_not_called()


if __name__ == '__main__':
    unittest.main()
