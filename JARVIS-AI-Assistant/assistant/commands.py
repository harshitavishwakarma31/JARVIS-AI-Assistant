"""Safe voice-command handling. Only whitelisted actions run; AI text is NEVER executed."""
import re
import subprocess
import sys
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import quote_plus

import config
from assistant.reminders import ReminderManager, parse_reminder


@dataclass
class CommandResult:
    response: str


def _start_process(exe: str) -> None:
    subprocess.Popen([exe], shell=False)  # fixed whitelist value, no user text


class CommandHandler:
    def __init__(self, reminders: ReminderManager | None = None, shortcuts: dict | None = None):
        self.reminders = reminders
        self.shortcuts = {k.lower(): v for k, v in (shortcuts or {}).items()}

    @staticmethod
    def _clean(text: str) -> str:
        t = text.lower().replace("'", "")
        t = re.sub(r"[^\w\s:/.-]", " ", t)
        return re.sub(r"\s+", " ", t).strip()

    def handle(self, text: str) -> CommandResult | None:
        """Return a result if the text is a command, else None (-> send to the AI)."""
        t = self._clean(text)
        if not t:
            return None
        for fn in (self._reminder, self._list_reminders, self._datetime, self._search, self._open):
            result = fn(t)
            if result:
                return result
        return None

    # ---- reminders ----
    def _reminder(self, t):
        if not re.match(r"^(please )?(remind me|(set|create|add) (a )?reminder)", t):
            return None
        if not self.reminders:
            return CommandResult("Reminders are not available right now.")
        parsed = parse_reminder(t)
        if not parsed:
            return CommandResult("I couldn't work out the time. Try: 'remind me to call mom at 5 pm' "
                                 "or 'remind me to stretch in 30 minutes'.")
        self.reminders.add(parsed)
        return CommandResult(f"Done. I'll remind you to {parsed.task} on {parsed.due_text}.")

    def _list_reminders(self, t):
        if not re.search(r"\b(show|list|what are|read|tell me)\b.*\breminders?\b|^my reminders$", t):
            return None
        if not self.reminders:
            return CommandResult("Reminders are not available right now.")
        items = self.reminders.pending()
        if not items:
            return CommandResult("You have no pending reminders.")
        lines = [f"{i}. {r['text']} ({r['due_at'][:16]})" for i, r in enumerate(items, 1)]
        return CommandResult("Your pending reminders:\n" + "\n".join(lines))

    # ---- date/time ----
    def _datetime(self, t):
        now = datetime.now()
        if re.search(r"\bwhat(s| is)? (the )?(current )?time\b|\btime is it\b|\bcurrent time\b", t):
            return CommandResult(f"It's {now.strftime('%I:%M %p').lstrip('0')}.")
        if re.search(r"\btodays date\b|\bwhat(s| is)? (the |todays )?date\b|\bwhat day is it\b|\bwhich day\b", t):
            return CommandResult(f"Today is {now.strftime('%A, %d %B %Y')}.")
        return None

    # ---- web search ----
    def _search(self, t):
        m = re.match(r"^(?:please )?(?:search|google|look up)(?: on google| the web| online)?(?: for)? (.+)$", t)
        if not m:
            return None
        query = m.group(1).strip()[:200]
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
        return CommandResult(f"Searching the web for {query}.")

    # ---- open apps / sites ----
    def _open(self, t):
        m = re.match(r"^(?:please )?(?:open|launch) (.+)$", t)
        if not m:
            return None
        target = re.sub(r"^(the|my) ", "", m.group(1).strip())
        target = re.sub(r" (app|application|website|site|please)$", "", target).strip()
        if target in self.shortcuts:
            url = self.shortcuts[target]
            if url.startswith(("http://", "https://")):
                webbrowser.open(url)
                return CommandResult(f"Opening your {target} shortcut.")
        if target in config.APPROVED_WEBSITES:
            webbrowser.open(config.APPROVED_WEBSITES[target])
            return CommandResult(f"Opening {target.title()}.")
        if target in config.APPROVED_APPS:
            if sys.platform != "win32":
                return CommandResult("Launching desktop apps is supported on Windows only.")
            try:
                _start_process(config.APPROVED_APPS[target])
            except OSError:
                return CommandResult(f"I couldn't start {target}.")
            return CommandResult(f"Opening {target.title()}.")
        allowed = sorted(set(config.APPROVED_APPS) | set(config.APPROVED_WEBSITES) | set(self.shortcuts))
        return CommandResult(f"For safety I can only open approved apps. I don't have '{target}'. "
                             f"I can open: {', '.join(allowed)}.")
