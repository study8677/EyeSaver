import datetime
import importlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import config_manager  # noqa: E402


def _make_date_class(year, month, day):
    class FakeDate(datetime.date):
        @classmethod
        def today(cls):
            return cls(year, month, day)

    return FakeDate


def _load_dashboard_gui():
    had_ctk = "customtkinter" in sys.modules
    had_gui = "dashboard_gui" in sys.modules
    if had_gui:
        return sys.modules["dashboard_gui"]
    fake_ctk = types.ModuleType("customtkinter")
    with mock.patch.dict(sys.modules, {"customtkinter": fake_ctk}):
        module = importlib.import_module("dashboard_gui")
    if not had_ctk:
        sys.modules.pop("customtkinter", None)
    return module


class _FakeWidget:
    def __init__(self):
        self.text = None
        self.value = None

    def configure(self, **kwargs):
        if "text" in kwargs:
            self.text = kwargs["text"]

    def set(self, value):
        self.value = value


class _FakeCard:
    def __init__(self):
        self.value_label = _FakeWidget()


class _FakeWindow:
    def __init__(self):
        self.after_calls = []

    def winfo_exists(self):
        return True

    def after(self, delay_ms, callback):
        self.after_calls.append((delay_ms, callback))


class _FakeApp:
    def __init__(self):
        self.last_rest_time = 0.0
        self.paused = False


class DashboardDailyResetTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        self.config_path = Path(self.tmpdir.name) / "config.json"
        patcher = mock.patch.object(config_manager, "CONFIG_FILE", str(self.config_path))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _write_config(self, total_rests=32, today_rests=4, last_reset_date="2026-12-30"):
        payload = {
            "work_duration": 50,
            "rest_duration": 5,
            "sound_enabled": False,
            "stats": {
                "total_rests": total_rests,
                "today_rests": today_rests,
                "last_reset_date": last_reset_date,
            },
        }
        self.config_path.write_text(json.dumps(payload, indent=4), encoding="utf-8")

    def _make_gui(self, cm):
        dashboard_gui = _load_dashboard_gui()
        gui = dashboard_gui.DashboardGUI(cm, _FakeApp())
        gui.window = _FakeWindow()
        gui.today_card = _FakeCard()
        gui.total_card = _FakeCard()
        gui.progress_bar = _FakeWidget()
        gui.time_label = _FakeWidget()
        gui.status_label = _FakeWidget()
        gui.pause_btn = _FakeWidget()
        return gui

    def test_dashboard_refresh_resets_today_count_at_local_midnight_and_persists(self):
        self._write_config(total_rests=32, today_rests=4, last_reset_date="2026-12-30")

        with mock.patch.object(datetime, "date", _make_date_class(2026, 12, 30)):
            cm = config_manager.ConfigManager()
            gui = self._make_gui(cm)
            with mock.patch.object(cm, "save_config", wraps=cm.save_config) as save_spy:
                gui.update_ui_loop()
                self.assertEqual(gui.today_card.value_label.text, "4 次")
                self.assertEqual(gui.total_card.value_label.text, "32 次")
                self.assertEqual(save_spy.call_count, 0)

        with mock.patch.object(datetime, "date", _make_date_class(2026, 12, 31)):
            with mock.patch.object(cm, "save_config", wraps=cm.save_config) as save_spy:
                gui.update_ui_loop()
                self.assertEqual(gui.today_card.value_label.text, "0 次")
                self.assertEqual(gui.total_card.value_label.text, "32 次")
                self.assertEqual(save_spy.call_count, 1)

                # Same-day refresh must not reset or write again.
                gui.update_ui_loop()
                self.assertEqual(gui.today_card.value_label.text, "0 次")
                self.assertEqual(gui.total_card.value_label.text, "32 次")
                self.assertEqual(save_spy.call_count, 1)

            persisted = json.loads(self.config_path.read_text(encoding="utf-8"))
            self.assertEqual(
                persisted["stats"],
                {
                    "total_rests": 32,
                    "today_rests": 0,
                    "last_reset_date": "2026-12-31",
                },
            )

            cm.increment_rest_count()
            gui.update_ui_loop()
            self.assertEqual(gui.today_card.value_label.text, "1 次")
            self.assertEqual(gui.total_card.value_label.text, "33 次")

            reloaded = config_manager.ConfigManager()
            self.assertEqual(
                reloaded.get("stats"),
                {
                    "total_rests": 33,
                    "today_rests": 1,
                    "last_reset_date": "2026-12-31",
                },
            )

    def test_missing_config_does_not_share_default_stats_dict(self):
        with mock.patch.object(datetime, "date", _make_date_class(2026, 12, 30)):
            first = config_manager.ConfigManager()
            first.increment_rest_count()
            self.assertEqual(first.get("stats")["total_rests"], 1)
            self.assertEqual(first.get("stats")["today_rests"], 1)

            self.config_path.unlink()
            second = config_manager.ConfigManager()
            self.assertEqual(second.get("stats")["total_rests"], 0)
            self.assertEqual(second.get("stats")["today_rests"], 0)


    def test_null_stats_resets_cleanly_without_mutating_defaults(self):
        self.config_path.write_text(
            json.dumps({"work_duration": 50, "rest_duration": 5, "sound_enabled": False, "stats": None}),
            encoding="utf-8",
        )
        with mock.patch.object(datetime, "date", _make_date_class(2026, 12, 30)):
            cm = config_manager.ConfigManager()
            gui = self._make_gui(cm)
            gui.update_ui_loop()
            self.assertEqual(gui.today_card.value_label.text, "0 次")
            self.assertEqual(gui.total_card.value_label.text, "0 次")
            cm.increment_rest_count()
            self.assertEqual(cm.get("stats"), {"total_rests": 1, "today_rests": 1, "last_reset_date": "2026-12-30"})
            self.assertEqual(
                config_manager.DEFAULT_CONFIG["stats"],
                {"total_rests": 0, "today_rests": 0, "last_reset_date": ""},
            )


if __name__ == "__main__":
    unittest.main()
