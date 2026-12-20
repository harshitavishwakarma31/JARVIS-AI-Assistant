"""Secondary pages: History, PDF Assistant, Reminders, Settings."""
import logging
import threading
from tkinter import filedialog, messagebox

import customtkinter as ctk

import config
from assistant import pdf_reader
from assistant.ai_brain import AIError
from assistant.auth import AuthError
from assistant.reminders import parse_reminder

T = config.THEME
log = logging.getLogger(__name__)


class BasePage(ctk.CTkFrame):
    def __init__(self, master, dash, title):
        super().__init__(master, fg_color="transparent")
        self.dash, self.s = dash, dash.services
        self.uid = dash.user["id"]
        ctk.CTkLabel(self, text=title, font=("Segoe UI", 26, "bold"), text_color=T["accent"]
                     ).pack(anchor="w", padx=30, pady=(26, 10))

    def panel(self, **kw):
        return ctk.CTkFrame(self, fg_color=T["bg_panel"], corner_radius=16, border_width=1,
                            border_color=T["border"], **kw)

    @staticmethod
    def button(parent, text, command, color=None, **kw):
        return ctk.CTkButton(parent, text=text, command=command, corner_radius=12, height=36,
                             fg_color=color or T["accent_blue"], hover_color=T["accent_hover"], **kw)


# ======================================================================
class HistoryPage(BasePage):
    def __init__(self, master, dash):
        super().__init__(master, dash, "Conversation History")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=30)
        self.button(top, "Clear all history", self.clear_all, T["error"]).pack(side="right")
        self.listbox = ctk.CTkScrollableFrame(self, fg_color=T["bg_panel"], corner_radius=16,
                                              border_width=1, border_color=T["border"])
        self.listbox.pack(fill="both", expand=True, padx=30, pady=14)

    def refresh(self):
        for w in self.listbox.winfo_children():
            w.destroy()
        items = self.s.db.list_conversations(self.dash.user["id"])
        if not items:
            ctk.CTkLabel(self.listbox, text="No conversations yet.", text_color=T["text_muted"]).pack(pady=20)
        for c in items:
            row = ctk.CTkFrame(self.listbox, fg_color=T["bg_card"], corner_radius=12)
            row.pack(fill="x", pady=4, padx=4)
            ctk.CTkLabel(row, text=c["title"], anchor="w", font=("Segoe UI", 14), text_color=T["text"]
                         ).pack(side="left", padx=14, pady=10)
            ctk.CTkLabel(row, text=c["created_at"][:16], text_color=T["text_muted"]).pack(side="left")
            self.button(row, "Delete", lambda i=c["id"]: self.delete(i), T["error"], width=70
                        ).pack(side="right", padx=8)
            self.button(row, "Open", lambda i=c["id"]: self.dash.open_conversation(i), width=70
                        ).pack(side="right")

    def delete(self, cid):
        self.s.db.delete_conversation(self.dash.user["id"], cid)
        self.refresh()

    def clear_all(self):
        if messagebox.askyesno("Clear history", "Delete ALL your saved conversations?"):
            self.s.db.clear_conversations(self.dash.user["id"])
            self.dash.pages["chat"].new_chat()
            self.refresh()


# ======================================================================
class PdfPage(BasePage):
    def __init__(self, master, dash):
        super().__init__(master, dash, "PDF Assistant")
        self.docs = {}
        bar = self.panel()
        bar.pack(fill="x", padx=30)
        self.button(bar, "Upload PDF", self.upload).pack(side="left", padx=14, pady=14)
        self.picker = ctk.CTkOptionMenu(bar, values=["(no PDFs yet)"], width=340, fg_color=T["bg_card"],
                                        button_color=T["accent_blue"])
        self.picker.pack(side="left", padx=6)
        self.button(bar, "Delete", self.delete, T["error"], width=80).pack(side="left", padx=6)
        self.info = ctk.CTkLabel(bar, text="", text_color=T["text_muted"])
        self.info.pack(side="left", padx=10)

        ask = ctk.CTkFrame(self, fg_color="transparent")
        ask.pack(fill="x", padx=30, pady=12)
        ask.columnconfigure(0, weight=1)
        self.question = ctk.CTkEntry(ask, placeholder_text="Ask a question about the selected PDF...",
                                     height=42, corner_radius=21, fg_color=T["bg_panel"],
                                     border_color=T["border"])
        self.question.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.question.bind("<Return>", lambda e: self.run("ask"))
        self.button(ask, "Ask", lambda: self.run("ask"), width=70).grid(row=0, column=1, padx=3)
        self.button(ask, "Summarize", lambda: self.run("summary"), width=100).grid(row=0, column=2, padx=3)
        self.button(ask, "Explain simply", lambda: self.run("simple"), width=120).grid(row=0, column=3, padx=3)

        self.output = ctk.CTkTextbox(self, fg_color=T["bg_panel"], corner_radius=16, border_width=1,
                                     border_color=T["border"], font=("Segoe UI", 14), wrap="word",
                                     text_color=T["text"])
        self.output.pack(fill="both", expand=True, padx=30, pady=(0, 24))
        self.output.configure(state="disabled")

    def refresh(self):
        pdfs = self.s.db.list_pdfs(self.uid)
        self.docs = {f"#{p['id']}  {p['filename']}": p for p in pdfs}
        names = list(self.docs) or ["(no PDFs yet)"]
        self.picker.configure(values=names)
        if self.picker.get() not in names:
            self.picker.set(names[0])
        self._show_info()

    def _show_info(self):
        d = self.docs.get(self.picker.get())
        self.info.configure(text=f"{d['pages']} pages" if d else "")

    def _write(self, text, append=False):
        self.output.configure(state="normal")
        if not append:
            self.output.delete("1.0", "end")
        self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def upload(self):
        path = filedialog.askopenfilename(title="Choose a PDF", filetypes=[("PDF files", "*.pdf")])
        if not path:
            return
        self._write("Reading PDF...")

        def work():
            try:
                text, pages = pdf_reader.extract_text(path)
                pdf_reader.store_pdf_copy(path, self.uid)
                name = path.replace("\\", "/").split("/")[-1][:80]
                self.s.db.add_pdf(self.uid, name, pages, text)
                self.dash.post(self._uploaded, f"Added '{name}' ({pages} pages). Ask a question or summarize it.")
            except pdf_reader.PDFError as exc:
                self.dash.post(self._write, str(exc))
        threading.Thread(target=work, daemon=True).start()

    def _uploaded(self, msg):
        self.refresh()
        self.picker.set(list(self.docs)[0])
        self._show_info()
        self._write(msg)

    def delete(self):
        d = self.docs.get(self.picker.get())
        if d and messagebox.askyesno("Delete PDF", f"Remove '{d['filename']}'?"):
            self.s.db.delete_pdf(self.uid, d["id"])
            self.refresh()
            self._write("PDF removed.")

    def run(self, mode):
        d = self.docs.get(self.picker.get())
        if not d:
            self._write("Upload a PDF first.")
            return
        question = self.question.get().strip()
        if mode == "ask" and not question:
            self._write("Type a question first.")
            return
        doc = self.s.db.get_pdf(self.uid, d["id"])
        self._write("Thinking...\n\n")
        first = [True]

        def on_token(tok):
            def add():
                if first[0]:
                    self._write("")
                    first[0] = False
                self._write(tok, append=True)
            self.dash.post(add)

        def work():
            brain, sp = self.s.brain, self.dash.system_prompt()
            try:
                if mode == "ask":
                    reply = brain.answer_from_document(question, pdf_reader.top_chunks(question, doc["content"]),
                                                       sp, on_token)
                elif mode == "summary":
                    reply = brain.summarize(pdf_reader.sample_for_summary(doc["content"]), sp, on_token)
                else:
                    topic = question or "the main ideas of this document"
                    reply = brain.explain_simply(topic, pdf_reader.top_chunks(topic, doc["content"]), sp, on_token)
                self.dash.post(self._write, reply)
            except AIError as exc:
                self.dash.post(self._write, str(exc))
            except Exception:
                log.exception("PDF AI failed")
                self.dash.post(self._write, "Something went wrong while reading the document.")
        threading.Thread(target=work, daemon=True).start()


# ======================================================================
class RemindersPage(BasePage):
    def __init__(self, master, dash):
        super().__init__(master, dash, "Reminders")
        form = self.panel()
        form.pack(fill="x", padx=30)
        self.task = ctk.CTkEntry(form, placeholder_text="What should I remind you about?", width=340,
                                 fg_color=T["bg_card"], border_color=T["border"])
        self.task.pack(side="left", padx=14, pady=14)
        self.when = ctk.CTkEntry(form, placeholder_text="When? e.g. in 30 minutes / at 5 pm / tomorrow at 9 am",
                                 width=380, fg_color=T["bg_card"], border_color=T["border"])
        self.when.pack(side="left", padx=6)
        self.button(form, "Add", self.add, width=80).pack(side="left", padx=10)
        self.msg = ctk.CTkLabel(self, text="Tip: you can also say \"remind me to call mom at 5 pm\".",
                                text_color=T["text_muted"])
        self.msg.pack(anchor="w", padx=34, pady=6)
        self.listbox = ctk.CTkScrollableFrame(self, fg_color=T["bg_panel"], corner_radius=16,
                                              border_width=1, border_color=T["border"])
        self.listbox.pack(fill="both", expand=True, padx=30, pady=(4, 24))

    def add(self):
        task, when = self.task.get().strip(), self.when.get().strip()
        parsed = parse_reminder(f"remind me to {task} {when}") if task and when else None
        if not parsed:
            self.msg.configure(text="Please enter a task and a time like 'in 30 minutes' or 'at 5 pm'.",
                               text_color=T["error"])
            return
        self.dash.reminders.add(parsed)
        self.task.delete(0, "end")
        self.when.delete(0, "end")
        self.msg.configure(text=f"Saved for {parsed.due_text}.", text_color=T["success"])
        self.refresh()

    def refresh(self):
        for w in self.listbox.winfo_children():
            w.destroy()
        items = self.dash.reminders.all()
        if not items:
            ctk.CTkLabel(self.listbox, text="No reminders yet.", text_color=T["text_muted"]).pack(pady=20)
        for r in items:
            done = bool(r["completed"])
            row = ctk.CTkFrame(self.listbox, fg_color=T["bg_card"], corner_radius=12)
            row.pack(fill="x", pady=4, padx=4)
            ctk.CTkLabel(row, text=("✔ " if done else "⏰ ") + r["text"], anchor="w",
                         text_color=T["text_muted"] if done else T["text"], font=("Segoe UI", 14)
                         ).pack(side="left", padx=14, pady=10)
            ctk.CTkLabel(row, text=r["due_at"][:16], text_color=T["text_muted"]).pack(side="left")
            self.button(row, "Delete", lambda i=r["id"]: self._do(self.dash.reminders.delete, i),
                        T["error"], width=70).pack(side="right", padx=8)
            if not done:
                self.button(row, "Done", lambda i=r["id"]: self._do(self.dash.reminders.complete, i),
                            T["success"], width=70, text_color="#04210f").pack(side="right")

    def _do(self, fn, rid):
        fn(rid)
        self.refresh()


# ======================================================================
class SettingsPage(BasePage):
    def __init__(self, master, dash):
        super().__init__(master, dash, "Settings & Personalisation")
        body = ctk.CTkScrollableFrame(self, fg_color=T["bg_panel"], corner_radius=16, border_width=1,
                                      border_color=T["border"])
        body.pack(fill="both", expand=True, padx=30, pady=(0, 24))
        p = dash.prefs

        def field(label, widget_factory):
            ctk.CTkLabel(body, text=label, text_color=T["text_muted"], anchor="w").pack(fill="x", padx=20,
                                                                                         pady=(12, 2))
            w = widget_factory()
            w.pack(anchor="w", padx=20)
            return w

        def entry(value, width=360):
            def make():
                e = ctk.CTkEntry(body, width=width, fg_color=T["bg_card"], border_color=T["border"])
                e.insert(0, value)
                return e
            return make

        self.display_name = field("Your name (how JARVIS addresses you)", entry(dash.user["display_name"]))
        self.assistant_name = field("Assistant name", entry(p["assistant_name"]))
        self.personality = field("Personality", lambda: ctk.CTkOptionMenu(
            body, values=list(config.PERSONALITIES), fg_color=T["bg_card"], button_color=T["accent_blue"]))
        self.personality.set(p["personality"])
        self.rate_label = ctk.CTkLabel(body, text="", text_color=T["text"])
        self.rate = field("Voice speed (words per minute)", lambda: ctk.CTkSlider(
            body, from_=110, to=240, number_of_steps=26, width=360, command=self._rate_changed))
        self.rate.set(p["voice_rate"])
        self.rate_label.pack(anchor="w", padx=20)
        self._rate_changed(p["voice_rate"])
        self.speak = field("Voice replies", lambda: ctk.CTkSwitch(
            body, text="Speak every reply aloud (voice questions are always answered aloud)",
            progress_color=T["accent_blue"]))
        if p["speak_replies"]:
            self.speak.select()
        self.model = field("Ollama model (must be installed, e.g. llama3.2:1b)", entry(p["model"]))
        self.interests = field("Your interests (helps JARVIS personalise answers)", entry(p["interests"], 520))
        ctk.CTkLabel(body, text="Custom shortcuts: one per line, e.g.  college = https://myschool.edu\n"
                                "Then say \"open college\".", text_color=T["text_muted"], anchor="w",
                     justify="left").pack(fill="x", padx=20, pady=(12, 2))
        self.shortcuts = ctk.CTkTextbox(body, width=520, height=90, fg_color=T["bg_card"],
                                        border_width=1, border_color=T["border"])
        self.shortcuts.pack(anchor="w", padx=20)
        self.shortcuts.insert("1.0", "\n".join(f"{k} = {v}" for k, v in p["shortcuts"].items()))
        self.result = ctk.CTkLabel(body, text="", wraplength=600, justify="left")
        self.button(body, "Save settings", self.save, width=160).pack(anchor="w", padx=20, pady=(16, 4))
        self.result.pack(anchor="w", padx=20)

        ctk.CTkLabel(body, text="Security", font=("Segoe UI", 16, "bold"), text_color=T["accent"]
                     ).pack(anchor="w", padx=20, pady=(24, 4))
        self.old_pw = self._pw(body, "Current password")
        self.new_pw = self._pw(body, "New password")
        self.new_pw2 = self._pw(body, "Confirm new password")
        self.button(body, "Change password", self.change_password, width=160).pack(anchor="w", padx=20, pady=8)
        self.button(body, "Delete my account", self.delete_account, T["error"], width=160
                    ).pack(anchor="w", padx=20, pady=(4, 24))

    @staticmethod
    def _pw(parent, placeholder):
        e = ctk.CTkEntry(parent, placeholder_text=placeholder, show="*", width=300, fg_color=T["bg_card"],
                         border_color=T["border"])
        e.pack(anchor="w", padx=20, pady=3)
        return e

    def _rate_changed(self, value):
        self.rate_label.configure(text=f"{int(float(value))} words per minute")

    def _say(self, text, ok=True):
        self.result.configure(text=text, text_color=T["success"] if ok else T["error"])

    def save(self):
        shortcuts = {}
        for line in self.shortcuts.get("1.0", "end").splitlines():
            if not line.strip():
                continue
            name, sep, url = line.partition("=")
            name, url = name.strip().lower(), url.strip()
            if not sep or not name or len(name) > 30 or not url.startswith(("http://", "https://")):
                self._say(f"Invalid shortcut line: '{line.strip()}'. Use  name = https://...", False)
                return
            shortcuts[name] = url
        model = self.model.get().strip()
        if not model:
            self._say("Model name cannot be empty.", False)
            return
        prefs = dict(self.dash.prefs)
        prefs.update(assistant_name=self.assistant_name.get().strip()[:30] or "JARVIS",
                     personality=self.personality.get(), voice_rate=int(self.rate.get()),
                     speak_replies=bool(self.speak.get()), model=model[:60],
                     interests=self.interests.get().strip()[:200], shortcuts=shortcuts)
        try:
            self.dash.user = self.s.auth.save_profile(self.uid, self.display_name.get(), prefs)
        except AuthError as exc:
            self._say(str(exc), False)
            return
        self.dash.reload_prefs()
        self.dash.update_user_label()
        self._say("Settings saved. JARVIS is now personalised for you.")

    def change_password(self):
        try:
            self.s.auth.change_password(self.uid, self.old_pw.get(), self.new_pw.get(), self.new_pw2.get())
        except AuthError as exc:
            self._say(str(exc), False)
            return
        for e in (self.old_pw, self.new_pw, self.new_pw2):
            e.delete(0, "end")
        self._say("Password changed.")

    def delete_account(self):
        if not self.old_pw.get():
            self._say("Enter your current password in the first box to confirm deletion.", False)
            return
        if not messagebox.askyesno("Delete account", "This permanently deletes your account, chats, "
                                                      "reminders and PDFs. Continue?"):
            return
        try:
            self.s.auth.delete_account(self.uid, self.old_pw.get())
        except AuthError as exc:
            self._say(str(exc), False)
            return
        self.dash.on_logout()
