"""Sign in / Sign up screen."""
import customtkinter as ctk

import config
from assistant.auth import AuthError

T = config.THEME


class LoginFrame(ctk.CTkFrame):
    def __init__(self, master, auth, on_success):
        super().__init__(master, fg_color=T["bg_dark"])
        self.auth, self.on_success, self.mode = auth, on_success, "Sign in"

        card = ctk.CTkFrame(self, fg_color=T["bg_panel"], corner_radius=20, border_width=1,
                            border_color=T["border"], width=400)
        card.place(relx=0.5, rely=0.5, anchor="center")
        ctk.CTkLabel(card, text="J.A.R.V.I.S", font=("Segoe UI", 34, "bold"),
                     text_color=T["accent"]).pack(padx=50, pady=(30, 0))
        ctk.CTkLabel(card, text=config.APP_TAGLINE, font=("Segoe UI", 11),
                     text_color=T["text_muted"]).pack(pady=(0, 16))

        self.switch = ctk.CTkSegmentedButton(card, values=["Sign in", "Sign up"], command=self._set_mode,
                                             selected_color=T["accent_blue"], fg_color=T["bg_card"])
        self.switch.set("Sign in")
        self.switch.pack(pady=(0, 14))

        self.name = self._entry(card, "Your name (what JARVIS calls you)")
        self.username = self._entry(card, "Username")
        self.password = self._entry(card, "Password", show="*")
        self.confirm = self._entry(card, "Confirm password", show="*")
        self.error = ctk.CTkLabel(card, text="", text_color=T["error"], wraplength=320, font=("Segoe UI", 12))
        self.submit = ctk.CTkButton(card, text="Sign in", height=40, corner_radius=20,
                                    fg_color=T["accent_blue"], hover_color=T["accent_hover"],
                                    font=("Segoe UI", 14, "bold"), command=self._submit)
        self.error.pack(pady=(4, 0))
        self.submit.pack(fill="x", padx=40, pady=(8, 28))
        for w in (self.username, self.password, self.confirm, self.name):
            w.bind("<Return>", lambda e: self._submit())
        self._set_mode("Sign in")
        self.username.focus()

    def _entry(self, parent, placeholder, show=None):
        e = ctk.CTkEntry(parent, placeholder_text=placeholder, width=320, height=38, corner_radius=12,
                         fg_color=T["bg_card"], border_color=T["border"], show=show)
        return e

    def _set_mode(self, mode):
        self.mode = mode
        self.error.configure(text="")
        self.submit.configure(text=mode)
        for w in (self.name, self.username, self.password, self.confirm):
            w.pack_forget()
        if mode == "Sign up":
            self.name.pack(pady=5)
        self.username.pack(pady=5)
        self.password.pack(pady=5)
        if mode == "Sign up":
            self.confirm.pack(pady=5)
        self.error.pack_forget()
        self.submit.pack_forget()
        self.error.pack(pady=(4, 0))
        self.submit.pack(fill="x", padx=40, pady=(8, 28))

    def _submit(self):
        try:
            if self.mode == "Sign up":
                user = self.auth.sign_up(self.username.get(), self.name.get(), self.password.get(),
                                         self.confirm.get())
            else:
                user = self.auth.sign_in(self.username.get(), self.password.get())
        except AuthError as exc:
            self.error.configure(text=str(exc))
            return
        self.on_success(user)
