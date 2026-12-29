import time
import threading
import os
import sys
import winsound
from PIL import Image, ImageDraw
from pystray import Icon, MenuItem, Menu
from plyer import notification
import multiprocessing

from config_manager import ConfigManager
from dashboard_gui import DashboardGUI
from work_timer import WorkTimer


def run_dashboard_process(timer):
    gui = DashboardGUI(ConfigManager(), timer)
    gui.show()


class EyeSaverApp:
    def __init__(self):
        self.config_manager = ConfigManager()
        self.dashboard_process = None
        
        self.running = True
        self.timer = WorkTimer()
        
        self.icon = None
        self.timer_thread = None

    def create_image(self):
        # Create a simple icon image
        width = 64
        height = 64
        color1 = "blue"
        color2 = "white"
        image = Image.new('RGB', (width, height), color1)
        dc = ImageDraw.Draw(image)
        dc.rectangle(
            (width // 2, 0, width, height // 2),
            fill=color2)
        dc.rectangle(
            (0, height // 2, width // 2, height),
            fill=color2)
        return image

    def play_sound(self):
        if self.config_manager.get("sound_enabled"):
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except:
                pass

    def notify_rest(self):
        self.play_sound()
        self.config_manager.increment_rest_count()
        notification.notify(
            title='护眼提醒',
            message=f'已经工作 {self.config_manager.get("work_duration")} 分钟了，请休息一下眼睛！',
            app_name='Eye Saver',
            timeout=10
        )

    def timer_loop(self):
        while self.running:
            duration = self.config_manager.get("work_duration") * 60
            if self.timer.restart_if_due(duration):
                self.notify_rest()
            time.sleep(1)

    def on_quit(self, icon, item):
        self.running = False
        icon.stop()
        if self.dashboard_process and self.dashboard_process.is_alive():
            self.dashboard_process.terminate()
        sys.exit(0)

    def on_open_dashboard(self, icon, item):
        if self.dashboard_process is None or not self.dashboard_process.is_alive():
            self.dashboard_process = multiprocessing.Process(
                target=run_dashboard_process,
                args=(self.timer,)
            )
            self.dashboard_process.start()
        else:
            pass

    def on_toggle_pause(self, icon, item):
        state = "暂停" if self.timer.toggle_pause() else "运行"
        self.icon.notify(f"计时器已{state}")

    def run(self):
        # Start timer in a separate thread
        self.timer_thread = threading.Thread(target=self.timer_loop)
        self.timer_thread.daemon = True
        self.timer_thread.start()

        # Setup system tray icon
        image = self.create_image()
        menu = Menu(
            MenuItem('打开主面板', self.on_open_dashboard),
            MenuItem('暂停/继续', self.on_toggle_pause),
            MenuItem('退出', self.on_quit)
        )
        self.icon = Icon("Eye Saver", image, "护眼提醒", menu)
        
        # Auto open dashboard on start
        self.on_open_dashboard(None, None)
        
        self.icon.run()

if __name__ == "__main__":
    # Multiprocessing support for Windows
    multiprocessing.freeze_support()
    
    app = EyeSaverApp()
    app.run()
