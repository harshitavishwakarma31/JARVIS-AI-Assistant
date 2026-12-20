"""Reminder parsing (works on spoken text like 'five thirty p m') and management."""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from database.database import FMT, Database

UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50}


def normalize_numbers(text: str) -> str:
    """Turn spoken number words into digits: 'twenty five' -> '25'."""
    text = re.sub(r"\b([ap]) m\b", r"\1m", text)
    text = re.sub(r"\bo'?\s?clock\b", "", text)
    tokens, out, i = text.split(), [], 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in TENS:
            value = TENS[tok]
            if i + 1 < len(tokens) and tokens[i + 1] in UNITS and 1 <= UNITS[tokens[i + 1]] <= 9:
                value += UNITS[tokens[i + 1]]
                i += 1
            out.append(str(value))
        elif tok in UNITS:
            out.append(str(UNITS[tok]))
        else:
            out.append(tok)
        i += 1
    return " ".join(out)


@dataclass
class ParsedReminder:
    task: str
    due: datetime

    @property
    def due_text(self) -> str:
        return self.due.strftime("%d %b %Y, %I:%M %p")


def parse_reminder(text: str, now: datetime | None = None) -> ParsedReminder | None:
    now = now or datetime.now()
    t = normalize_numbers(text.lower().strip())
    t = re.sub(r"^(?:please )?(?:remind me|(?:set|create|add) (?:a )?reminder)\s*(?:to |about |for |that )?", "", t)
    tomorrow = bool(re.search(r"\btomorrow\b", t))
    t = re.sub(r"\b(tomorrow|today|tonight)\b", " ", t)

    due = None
    m = re.search(r"\bin (\d+|an?) (second|minute|hour|day)s?\b", t)
    if m:
        n = 1 if m.group(1) in ("a", "an") else int(m.group(1))
        due = now + timedelta(**{m.group(2) + "s": n})
        t = t[:m.start()] + " " + t[m.end():]
    else:
        m = re.search(r"\b(?:at )?(\d{1,2})(?:[: ](\d{2}))?\s*(am|pm)\b", t)
        meridiem = None
        if m:
            meridiem = m.group(3)
        else:
            m = re.search(r"\bat (\d{1,2})(?:[: ](\d{2}))?\b", t)
        if m:
            hour, minute = int(m.group(1)), int(m.group(2) or 0)
            if hour > 23 or minute > 59 or (meridiem and not 1 <= hour <= 12):
                return None
            day = now.date() + timedelta(days=1 if tomorrow else 0)
            if meridiem:
                hour = hour % 12 + (12 if meridiem == "pm" else 0)
                candidates = [hour]
            else:
                candidates = [hour] + ([hour + 12] if hour < 12 else [])
            due = None
            for h in candidates:
                cand = datetime.combine(day, datetime.min.time()).replace(hour=h, minute=minute)
                if cand > now:
                    due = cand
                    break
            if due is None:  # time already passed today -> tomorrow
                due = datetime.combine(day + timedelta(days=1), datetime.min.time()).replace(
                    hour=candidates[0], minute=minute)
            t = t[:m.start()] + " " + t[m.end():]
    if due is None:
        return None
    task = re.sub(r"\s+", " ", t).strip()
    task = re.sub(r"^(to|for|about|that)\s+", "", task)
    task = re.sub(r"\s+(at|on|by)$", "", task).strip()
    return ParsedReminder(task or "your reminder", due)


class ReminderManager:
    def __init__(self, db: Database, user_id: int):
        self.db, self.user_id = db, user_id

    def add(self, parsed: ParsedReminder) -> int:
        return self.db.add_reminder(self.user_id, parsed.task, parsed.due.strftime(FMT))

    def pending(self):
        return self.db.list_reminders(self.user_id, include_completed=False)

    def all(self):
        return self.db.list_reminders(self.user_id)

    def pop_due(self):
        """Return reminders that are due now and mark them as notified."""
        due = self.db.due_reminders(self.user_id, datetime.now().strftime(FMT))
        for r in due:
            self.db.mark_notified(r["id"])
        return due

    def complete(self, rid):
        self.db.complete_reminder(self.user_id, rid)

    def delete(self, rid):
        self.db.delete_reminder(self.user_id, rid)
