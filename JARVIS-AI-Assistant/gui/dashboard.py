"""Main dashboard: sidebar navigation + chat page (voice visualizer, chat, status panel)."""
import logging
import queue
import threading
from datetime import datetime

import customtkinter as ctk

import config
from assistant.ai_brain import AIError
from assistant.commands import CommandHandler
from assistant.reminders import ReminderManager
from assistant.speech_to_text import SpeechError, SpeechRecognizer
from gui.pages import HistoryPage, PdfPage, RemindersPage, SettingsPage
from gui.utils import every, greeting
from gui.visualizer import VoiceVisualizer

T = config.THEME
log = logging.getLogger(__name__)
STATE_TEXT = {"idle": "Ready", "listening": "Listening...", "thinking": "Thinking...", "speaking": "Speaking..."}


class Dashboard(ctk.CTkFrame):
    NAV = [("Dashboard", "chat"), ("New Chat", "new"), ("Conversation History", "history"),
           ("PDF Assistant", "pdf"), ("Reminders", "reminders"), ("Settings", "settings")]

    def __init__(self, master, services, user, on_logout):
        super().__init__(master, fg_color=T["bg_dark"])
        self.services, self.user, self.on_logout = services, user, on_logout
        self.ui_queue: queue.Queue = queue.Queue()
        self.reminders = ReminderManager(services.db, user["id"])
        self.commands = None
        self.reload_prefs(refresh_ui=False)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_sidebar()
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.rowconfigure(0, weight=1)
        self.content.columnconfigure(0, weight=1)

        self.pages = {
            "chat": ChatPage(self.content, self),
            "history": HistoryPage(self.content, self),
            "pdf": PdfPage(self.content, self),
            "reminders": RemindersPage(self.content, self),
            "settings": SettingsPage(self.content, self),
        }
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew")
        self.show("chat")
        every(self, 50, self._drain_queue)
        every(self, 10000, self._check_reminders)

    # ---------- thread-safe UI updates ----------
    def post(self, fn, *args):
        """Call from ANY thread: runs fn(*args) safely on the GUI thread."""
        self.ui_queue.put((fn, args))

    def _drain_queue(self):
        for _ in range(100):
            try:
                fn, args = self.ui_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except Exception:
                log.exception("UI callback failed")

    # ---------- user preferences ----------
    def reload_prefs(self, refresh_ui=True):
        row = self.services.db.get_user(self.user["id"])
        from assistant.auth import AuthService
        self.user = AuthService._public(row)
        self.prefs = self.user["preferences"]
        self.services.brain.set_model(self.prefs["model"])
        self.commands = CommandHandler(self.reminders, self.prefs.get("shortcuts"))
        if refresh_ui and "chat" in getattr(self, "pages", {}):
            self.pages["chat"].refresh_welcome()

    def system_prompt(self) -> str:
        return self.services.brain.build_system_prompt(self.user["display_name"], self.prefs)

    # ---------- navigation ----------
    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, width=230, fg_color=T["bg_panel"], corner_radius=0)
        bar.grid(row=0, column=0, sticky="ns")
        bar.grid_propagate(False)
        ctk.CTkLabel(bar, text="J.A.R.V.I.S", font=("Segoe UI", 26, "bold"),
                     text_color=T["accent"]).pack(padx=20, pady=(28, 0), anchor="w")
        ctk.CTkLabel(bar, text=f"v{config.APP_VERSION}", font=("Segoe UI", 11),
                     text_color=T["text_muted"]).pack(padx=22, anchor="w", pady=(0, 24))
        self.nav_buttons = {}
        for label, key in self.NAV:
            b = ctk.CTkButton(bar, text=label, anchor="w", height=42, corner_radius=12,
                              fg_color="transparent", hover_color=T["bg_card"], text_color=T["text"],
                              font=("Segoe UI", 14), command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=14, pady=3)
            self.nav_buttons[key] = b
        ctk.CTkButton(bar, text="Sign out", height=38, corner_radius=12, fg_color=T["bg_card"],
                      hover_color=T["error"], command=self.on_logout).pack(side="bottom", fill="x",
                                                                           padx=14, pady=(0, 20))
        self.user_label = ctk.CTkLabel(bar, text=f"Signed in as\n{self.user['display_name']}",
                                       text_color=T["text_muted"], font=("Segoe UI", 12), justify="left")
        self.user_label.pack(side="bottom", anchor="w", padx=20, pady=10)

    def show(self, key):
        if key == "new":
            self.pages["chat"].new_chat()
            key = "chat"
        page = self.pages[key]
        if hasattr(page, "refresh"):
            page.refresh()
        page.tkraise()
        for k, b in self.nav_buttons.items():
            b.configure(fg_color=T["bg_card"] if k == key else "transparent")

    def open_conversation(self, conv_id):
        self.show("chat")
        self.pages["chat"].load_conversation(conv_id)

    def update_user_label(self):
        self.user_label.configure(text=f"Signed in as\n{self.user['display_name']}")

    # ---------- reminders popup ----------
    def _check_reminders(self):
        for r in self.reminders.pop_due():
            msg = f"Reminder: {r['text']}"
            self.pages["chat"].add_bubble("assistant", msg)
            self.services.tts.speak(f"{self.user['display_name']}, reminder: {r['text']}",
                                    rate=self.prefs["voice_rate"])


class ChatPage(ctk.CTkFrame):
    def __init__(self, master, dash: Dashboard):
        super().__init__(master, fg_color="transparent")
        self.dash, self.s = dash, dash.services
        self.busy = self.listening = False
        self.conversation_id = None
        self.stream_label = None
        self.stream_text = ""
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self._build_main()
        self._build_side()
        self.refresh_welcome()
        every(self, 1000, self._tick_clock)
        every(self, 8000, self._refresh_status)
        self._refresh_status()

    # ---------- layout ----------
    def _build_main(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=0, sticky="nsew", padx=(24, 10), pady=20)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(2, weight=1)
        self.welcome = ctk.CTkLabel(main, text="", font=("Segoe UI Semibold", 22), text_color=T["text"])
        self.welcome.grid(row=0, column=0, pady=(0, 6))

        vf = ctk.CTkFrame(main, fg_color="transparent")
        vf.grid(row=1, column=0)
        holder = ctk.CTkFrame(vf, fg_color="transparent")
        holder.pack()
        self.visualizer = VoiceVisualizer(holder, size=210)
        self.visualizer.pack()
        self.mic_btn = ctk.CTkButton(holder, text="MIC", width=70, height=70, corner_radius=35,
                                     fg_color=T["accent_blue"], hover_color=T["accent"],
                                     font=("Segoe UI", 14, "bold"), command=self.toggle_mic)
        self.mic_btn.place(relx=0.5, rely=0.5, anchor="center")
        self.status_label = ctk.CTkLabel(vf, text="Ready", text_color=T["accent"], font=("Segoe UI", 14))
        self.status_label.pack(pady=(0, 6))

        self.chat = ctk.CTkScrollableFrame(main, fg_color=T["bg_panel"], corner_radius=16,
                                           border_width=1, border_color=T["border"])
        self.chat.grid(row=2, column=0, sticky="nsew")

        row = ctk.CTkFrame(main, fg_color="transparent")
        row.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        row.columnconfigure(0, weight=1)
        self.entry = ctk.CTkEntry(row, placeholder_text="Type a message or press the mic...", height=44,
                                  corner_radius=22, fg_color=T["bg_panel"], border_color=T["border"],
                                  font=("Segoe UI", 14))
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.entry.bind("<Return>", lambda e: self.send_text())
        ctk.CTkButton(row, text="Send", width=90, height=44, corner_radius=22, fg_color=T["accent_blue"],
                      hover_color=T["accent_hover"], command=self.send_text).grid(row=0, column=1)

    def _build_side(self):
        side = ctk.CTkFrame(self, width=270, fg_color=T["bg_panel"], corner_radius=18, border_width=1,
                            border_color=T["border"])
        side.grid(row=0, column=1, sticky="ns", padx=(10, 24), pady=20)
        side.grid_propagate(False)
        ctk.CTkLabel(side, text="SYSTEM STATUS", font=("Segoe UI", 12, "bold"),
                     text_color=T["text_muted"]).pack(anchor="w", padx=18, pady=(18, 8))
        self.status_rows = {}
        for key, label in [("ai", "AI system"), ("model", "Model"), ("mic", "Microphone"),
                           ("speech", "Speech model")]:
            r = ctk.CTkFrame(side, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=2)
            dot = ctk.CTkLabel(r, text="●", text_color=T["text_muted"], width=16)
            dot.pack(side="left")
            ctk.CTkLabel(r, text=label, text_color=T["text"], font=("Segoe UI", 13)).pack(side="left", padx=4)
            val = ctk.CTkLabel(r, text="...", text_color=T["text_muted"], font=("Segoe UI", 12))
            val.pack(side="right")
            self.status_rows[key] = (dot, val)

        self.clock = ctk.CTkLabel(side, text="", font=("Segoe UI", 30, "bold"), text_color=T["accent"])
        self.clock.pack(pady=(26, 0))
        self.date = ctk.CTkLabel(side, text="", font=("Segoe UI", 13), text_color=T["text_muted"])
        self.date.pack(pady=(0, 18))
        self._tick_clock()

        ctk.CTkLabel(side, text="QUICK ACTIONS", font=("Segoe UI", 12, "bold"),
                     text_color=T["text_muted"]).pack(anchor="w", padx=18, pady=(0, 8))
        for label, cmd in [("YouTube", "open youtube"), ("Google", "open google"), ("Notepad", "open notepad"),
                           ("Calculator", "open calculator"), ("What time is it?", "what time is it"),
                           ("My reminders", "show my reminders")]:
            ctk.CTkButton(side, text=label, height=34, corner_radius=12, fg_color=T["bg_card"],
                          hover_color=T["accent_blue"], anchor="w",
                          command=lambda c=cmd: self.process_input(c)).pack(fill="x", padx=18, pady=3)

    # ---------- small helpers ----------
    def refresh_welcome(self):
        name = self.dash.user["display_name"]
        self.welcome.configure(text=f"{greeting()}, {name}. How can I assist you?")

    def _tick_clock(self):
        now = datetime.now()
        self.clock.configure(text=now.strftime("%I:%M %p").lstrip("0"))
        self.date.configure(text=now.strftime("%A, %d %B %Y"))

    def _refresh_status(self):
        def work():
            online, model_ok = self.s.brain.status()
            mic = SpeechRecognizer.microphone_ready()
            speech = self.s.stt.model_exists()
            self.dash.post(self._apply_status, online, model_ok, mic, speech)
        threading.Thread(target=work, daemon=True).start()

    def _apply_status(self, online, model_ok, mic, speech):
        def setrow(key, ok, good, bad):
            dot, val = self.status_rows[key]
            colour = T["success"] if ok else T["error"]
            dot.configure(text_color=colour)
            val.configure(text=good if ok else bad, text_color=colour)
        setrow("ai", online, "Online", "Offline")
        setrow("model", model_ok, self.s.brain.model, "Not installed")
        setrow("mic", mic, "Ready", "Not found")
        setrow("speech", speech, "Loaded", "Missing")

    def set_state(self, state):
        self.visualizer.set_state(state)
        self.status_label.configure(text=STATE_TEXT[state])

    def status(self, text):
        self.status_label.configure(text=text)

    def add_bubble(self, role, text):
        is_user = role == "user"
        outer = ctk.CTkFrame(self.chat, fg_color="transparent")
        outer.pack(fill="x", pady=4, padx=6)
        bubble = ctk.CTkFrame(outer, corner_radius=14, fg_color=T["accent_blue"] if is_user else T["bg_card"],
                              border_width=0 if is_user else 1, border_color=T["border"])
        bubble.pack(side="right" if is_user else "left", padx=4)
        label = ctk.CTkLabel(bubble, text=text, wraplength=520, justify="left", text_color=T["text"],
                             font=("Segoe UI", 14))
        label.pack(padx=14, pady=9)
        self.after(60, lambda: self.chat._parent_canvas.yview_moveto(1.0))
        return label

    def _clear_chat(self):
        for w in self.chat.winfo_children():
            w.destroy()

    # ---------- chat sessions ----------
    def new_chat(self):
        self.conversation_id = None
        self._clear_chat()
        self.add_bubble("assistant", f"New conversation started. What can I do for you, "
                                     f"{self.dash.user['display_name']}?")

    def load_conversation(self, conv_id):
        if not self.s.db.conversation_belongs_to(self.dash.user["id"], conv_id):
            return
        self.conversation_id = conv_id
        self._clear_chat()
        for m in self.s.db.get_messages(conv_id):
            self.add_bubble(m["role"], m["content"])

    # ---------- sending ----------
    def send_text(self):
        text = self.entry.get()
        self.entry.delete(0, "end")
        self.process_input(text)

    def process_input(self, text, spoken=False):
        text = text.strip()
        if not text or self.busy:
            return
        if len(text) > config.MAX_INPUT_CHARS:
            self.status(f"Message too long (max {config.MAX_INPUT_CHARS} characters).")
            return
        self.busy = True
        self.s.tts.stop()
    
        if (
            self.conversation_id is None
            or not self.s.db.conversation_belongs_to(
                self.dash.user["id"], self.conversation_id
            )
        ):
            self.conversation_id = self.s.db.create_conversation(
                self.dash.user["id"], text
            )

        conv_id = self.conversation_id

    

        conv_id = self.conversation_id
        self.s.db.add_message(conv_id, "user", text)
        self.add_bubble("user", text)
        self.stream_label = self.add_bubble("assistant", "...")
        self.stream_text = ""
        self.set_state("thinking")
        threading.Thread(target=self._reply_worker, args=(conv_id, text, spoken), daemon=True).start()

    def _reply_worker(self, conv_id, text, spoken):
        """Runs in a background thread - never touch widgets here, use dash.post()."""
        try:
            result = self.dash.commands.handle(text)
            if result:
                reply = result.response
            else:
                history = self.s.db.get_messages(conv_id)[-config.MAX_HISTORY_MESSAGES:]
                msgs = [{"role": m["role"], "content": m["content"]} for m in history]
                reply = self.s.brain.chat(msgs, self.dash.system_prompt(),
                                          on_token=lambda tok: self.dash.post(self._on_token, tok))
        except AIError as exc:
            reply = str(exc)
        except Exception:
            log.exception("Reply failed")
            reply = "Sorry, something went wrong while processing that."
        self.s.db.add_message(conv_id, "assistant", reply)
        self.dash.post(self._reply_done, reply, spoken)

    def _on_token(self, token):
        self.stream_text += token
        try:
            self.stream_label.configure(text=self.stream_text)
            self.chat._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass

    def _reply_done(self, reply, spoken):
        self.busy = False
        try:
            self.stream_label.configure(text=reply)
        except Exception:
            pass
        if (self.dash.prefs["speak_replies"] or spoken) and self.s.tts.available:
            self.set_state("speaking")
            self.s.tts.speak(reply, rate=self.dash.prefs["voice_rate"],
                             on_done=lambda: self.dash.post(self.set_state, "idle"))
        else:
            self.set_state("idle")

    # ---------- voice ----------
    def toggle_mic(self):
        if self.s.tts.is_speaking():
            self.s.tts.stop()
            self.set_state("idle")
            return
        if self.listening:
            self.s.stt.stop()
            return
        if self.busy:
            return
        self.listening = True
        self.set_state("listening")
        threading.Thread(target=self._listen_worker, daemon=True).start()

    def _listen_worker(self):
        try:
            text = self.s.stt.listen(on_partial=lambda p: self.dash.post(self.status, f"Hearing: {p}"))
            self.dash.post(self._listen_done, text, None)
        except SpeechError as exc:
            self.dash.post(self._listen_done, "", str(exc))
        except Exception as exc:
            log.exception("Listening failed")
            self.dash.post(self._listen_done, "", f"Voice error: {exc}")

    def _listen_done(self, text, error):
        self.listening = False
        self.set_state("idle")
        if error:
            self.add_bubble("assistant", error)
        elif text:
            self.process_input(text, spoken=True)
        else:
            self.status("I didn't catch that. Press the mic and try again.")
