import datetime
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config_manager
with patch.dict(sys.modules, {"customtkinter": MagicMock(), "tkinter": MagicMock()}):
    import dashboard_gui


class SettingsSaveTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(directory) / "config.json"
        self.enterContext(patch.object(config_manager, "CONFIG_FILE", str(self.path)))
        self.original = {
            "work_duration": 50,
            "sound_enabled": True,
            "rest_duration": 7,
            "other": "keep",
            "stats": {
                "total_rests": 21,
                "today_rests": 3,
                "last_reset_date": datetime.date.today().isoformat(),
            },
        }
        self.path.write_text(json.dumps(self.original))
        self.config = config_manager.ConfigManager()
        ui = self.enterContext(patch.object(dashboard_gui, "ctk"))
        self.errors = self.enterContext(
            patch.object(dashboard_gui, "messagebox", create=True)
        )
        dashboard_gui.DashboardGUI(self.config, None).open_settings()
        self.dialog = ui.CTkToplevel.return_value
        self.save = ui.CTkButton.call_args.kwargs["command"]
        self.entry = ui.CTkEntry.return_value
        self.entry.get.return_value = "25"
        self.sound = ui.BooleanVar.return_value
        self.sound.get.return_value = False

    def assert_saved(self):
        expected = dict(self.original, work_duration=25, sound_enabled=False)
        self.assertEqual(self.config.config, expected)
        self.assertEqual(json.loads(self.path.read_text()), expected)
        self.dialog.destroy.assert_called_once_with()

    def test_save_writes_both_settings_once(self):
        with patch.object(self.config, "save_config", wraps=self.config.save_config) as write:
            self.save()
        write.assert_called_once()
        self.assert_saved()
        self.errors.showerror.assert_not_called()

    def check_failure_and_retry(self, failure):
        original_bytes = self.path.read_bytes()
        with failure:
            self.save()
        self.assertEqual(self.path.read_bytes(), original_bytes)
        self.assertEqual(self.config.config, self.original)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
        self.dialog.destroy.assert_not_called()
        self.entry.delete.assert_not_called()
        self.sound.set.assert_not_called()
        self.errors.showerror.assert_called_once()
        self.assertIn("保存", self.errors.showerror.call_args.args[1])
        self.assertIs(self.errors.showerror.call_args.kwargs["parent"], self.dialog)

        self.save()
        self.assert_saved()

    def test_partial_write(self):
        def fail(config, stream, **kwargs):
            stream.write('{"work_duration":')
            raise OSError("disk full")

        self.check_failure_and_retry(patch.object(json, "dump", side_effect=fail))

    def test_replace_denied(self):
        self.check_failure_and_retry(patch("os.replace", side_effect=PermissionError()))
