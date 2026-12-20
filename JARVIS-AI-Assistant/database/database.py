"""SQLite storage: users, conversations, messages, reminders, PDFs.
A fresh connection is opened per operation, so it is safe to call from any thread."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import config

FMT = "%Y-%m-%d %H:%M:%S"


def now_str() -> str:
    return datetime.now().strftime(FMT)


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    preferences TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user','assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text TEXT NOT NULL,
    due_at TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    notified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pdf_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename TEXT NOT NULL,
    pages INTEGER NOT NULL,
    content TEXT NOT NULL,
    added_at TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path=None):
        self.path = Path(path or config.DB_PATH)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _all(self, sql, params=()):
        with self._conn() as c:
            return [dict(r) for r in c.execute(sql, params).fetchall()]

    def _one(self, sql, params=()):
        rows = self._all(sql, params)
        return rows[0] if rows else None

    def _run(self, sql, params=()):
        with self._conn() as c:
            return c.execute(sql, params).lastrowid

    def init_schema(self):
        with self._conn() as c:
            c.executescript(SCHEMA)

    # ---------------- users ----------------
    def create_user(self, username, display_name, password_hash, salt, preferences=None):
        try:
            return self._run(
                "INSERT INTO users (username, display_name, password_hash, salt, preferences, created_at)"
                " VALUES (?,?,?,?,?,?)",
                (username, display_name, password_hash, salt, json.dumps(preferences or {}), now_str()),
            )
        except sqlite3.IntegrityError:
            raise ValueError("That username is already taken.")

    def get_user_by_username(self, username):
        return self._one("SELECT * FROM users WHERE username = ?", (username,))

    def get_user(self, user_id):
        return self._one("SELECT * FROM users WHERE id = ?", (user_id,))

    def update_profile(self, user_id, display_name, preferences: dict):
        self._run("UPDATE users SET display_name=?, preferences=? WHERE id=?",
                  (display_name, json.dumps(preferences), user_id))

    def update_password(self, user_id, password_hash, salt):
        self._run("UPDATE users SET password_hash=?, salt=? WHERE id=?", (password_hash, salt, user_id))

    def delete_user(self, user_id):
        self._run("DELETE FROM users WHERE id=?", (user_id,))

    # ---------------- conversations ----------------
    def create_conversation(self, user_id, title):
        return self._run("INSERT INTO conversations (user_id,title,created_at) VALUES (?,?,?)",
                         (user_id, title[:60], now_str()))

    def list_conversations(self, user_id, limit=50):
        return self._all("SELECT * FROM conversations WHERE user_id=? ORDER BY id DESC LIMIT ?",
                         (user_id, limit))

    def delete_conversation(self, user_id, conv_id):
        self._run("DELETE FROM conversations WHERE id=? AND user_id=?", (conv_id, user_id))

    def clear_conversations(self, user_id):
        self._run("DELETE FROM conversations WHERE user_id=?", (user_id,))

    def conversation_belongs_to(self, user_id, conv_id) -> bool:
        return self._one("SELECT 1 FROM conversations WHERE id=? AND user_id=?", (conv_id, user_id)) is not None

    def add_message(self, conv_id, role, content):
        return self._run("INSERT INTO messages (conversation_id,role,content,created_at) VALUES (?,?,?,?)",
                         (conv_id, role, content, now_str()))

    def get_messages(self, conv_id):
        return self._all("SELECT role, content, created_at FROM messages WHERE conversation_id=? ORDER BY id",
                         (conv_id,))

    # ---------------- reminders ----------------
    def add_reminder(self, user_id, text, due_at: str):
        return self._run("INSERT INTO reminders (user_id,text,due_at,created_at) VALUES (?,?,?,?)",
                         (user_id, text, due_at, now_str()))

    def list_reminders(self, user_id, include_completed=True):
        sql = "SELECT * FROM reminders WHERE user_id=?"
        if not include_completed:
            sql += " AND completed=0"
        return self._all(sql + " ORDER BY completed, due_at", (user_id,))

    def complete_reminder(self, user_id, rid):
        self._run("UPDATE reminders SET completed=1 WHERE id=? AND user_id=?", (rid, user_id))

    def delete_reminder(self, user_id, rid):
        self._run("DELETE FROM reminders WHERE id=? AND user_id=?", (rid, user_id))

    def due_reminders(self, user_id, now: str):
        return self._all("SELECT * FROM reminders WHERE user_id=? AND completed=0 AND notified=0 AND due_at<=?",
                         (user_id, now))

    def mark_notified(self, rid):
        self._run("UPDATE reminders SET notified=1 WHERE id=?", (rid,))

    # ---------------- PDFs ----------------
    def add_pdf(self, user_id, filename, pages, content):
        return self._run("INSERT INTO pdf_documents (user_id,filename,pages,content,added_at) VALUES (?,?,?,?,?)",
                         (user_id, filename, pages, content, now_str()))

    def list_pdfs(self, user_id):
        return self._all("SELECT id, filename, pages, added_at FROM pdf_documents WHERE user_id=? ORDER BY id DESC",
                         (user_id,))

    def get_pdf(self, user_id, pdf_id):
        return self._one("SELECT * FROM pdf_documents WHERE id=? AND user_id=?", (pdf_id, user_id))

    def delete_pdf(self, user_id, pdf_id):
        self._run("DELETE FROM pdf_documents WHERE id=? AND user_id=?", (pdf_id, user_id))
