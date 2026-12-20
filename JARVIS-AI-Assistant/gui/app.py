"""Root window: switches between the login screen and the dashboard."""
import customtkinter as ctk

import config
from assistant.services import Services
from gui.dashboard import Dashboard
from gui.login import LoginFrame


class JarvisApp(ctk.CTk):
    def __init__(self, services: Services):
        super().__init__(fg_color=config.THEME["bg_dark"])
        self.services = services
        self.title(f"{config.APP_NAME} - AI Voice Assistant")
        self.geometry("1320x780")
        self.minsize(1120, 700)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.current = None
        self.show_login()

    def _swap(self, frame):
        if self.current is not None:
            self.current.destroy()
        self.current = frame
        frame.pack(fill="both", expand=True)

    def show_login(self):
        self._swap(LoginFrame(self, self.services.auth, self.show_dashboard))

    def show_dashboard(self, user):
        self._swap(Dashboard(self, self.services, user, on_logout=self.logout))

    def logout(self):
        self.services.tts.stop()
        self.services.stt.stop()
        self.show_login()

    def _on_close(self):
        self.services.stt.stop()
        self.services.tts.shutdown()
        self.destroy()
