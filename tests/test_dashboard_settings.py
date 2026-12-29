import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config_manager
with patch.dict(sys.modules, {"customtkinter": MagicMock()}):
    import dashboard_gui


class DashboardSettingsTest(unittest.TestCase):
    def test_invalid_duration_keeps_dialog_and_saved_settings(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            config_manager, "CONFIG_FILE", str(Path(tmp) / "settings.json")
        ), patch.object(dashboard_gui, "ctk") as ui:
            config = config_manager.ConfigManager()
            config.set("work_duration", 30)
            config.set("sound_enabled", True)
            dashboard_gui.DashboardGUI(config, None).open_settings()
            save = ui.CTkButton.call_args.kwargs["command"]
            ui.BooleanVar.return_value.get.return_value = False
            entry = ui.CTkEntry.return_value
            dialog = ui.CTkToplevel.return_value
            for text in ("", "   ", "0", "-2", "2.5", "abc"):
                with self.subTest(text=text):
                    entry.get.return_value = text
                    save()
                    dialog.destroy.assert_not_called()
                    error = ui.CTkLabel.return_value.configure.call_args.kwargs["text"]
                    self.assertIn("正整数", error)
                    saved = config_manager.ConfigManager()
                    self.assertEqual(saved.get("work_duration"), 30)
                    self.assertTrue(saved.get("sound_enabled"))
            entry.get.return_value = "45"
            save()
            dialog.destroy.assert_called_once()
            saved = config_manager.ConfigManager()
            self.assertEqual(saved.get("work_duration"), 45)
            self.assertFalse(saved.get("sound_enabled"))
