"""Animated circular voice visualizer."""
import math
import tkinter as tk

import config
from gui.utils import blend

T = config.THEME
STATES = {  # colour, animation speed, ring wobble
    "idle": (T["accent_blue"], 0.05, 3),
    "listening": (T["accent"], 0.22, 12),
    "thinking": (T["warning"], 0.12, 5),
    "speaking": (T["success"], 0.25, 10),
}


class VoiceVisualizer(tk.Canvas):
    def __init__(self, master, size=220):
        super().__init__(master, width=size, height=size, bg=T["bg_dark"], highlightthickness=0)
        self.size, self.state, self.phase = size, "idle", 0.0
        self._animate()

    def set_state(self, state: str):
        self.state = state if state in STATES else "idle"

    def _animate(self):
        try:
            if not self.winfo_exists():
                return
            colour, speed, wobble = STATES[self.state]
            self.phase += speed
            self.delete("all")
            c = self.size / 2
            for i in range(5):
                r = 52 + i * 14 + wobble * math.sin(self.phase + i * 0.9)
                shade = blend(colour, T["bg_dark"], 0.25 + i * 0.17)
                self.create_oval(c - r, c - r, c + r, c + r, outline=shade, width=2 if i < 2 else 1)
            self.create_oval(c - 46, c - 46, c + 46, c + 46, fill=T["bg_panel"], outline=colour, width=3)
            if self.state == "thinking":
                r = 62
                self.create_arc(c - r, c - r, c + r, c + r, start=(self.phase * 70) % 360, extent=100,
                                style="arc", outline=colour, width=4)
            self.after(33, self._animate)
        except tk.TclError:
            pass
