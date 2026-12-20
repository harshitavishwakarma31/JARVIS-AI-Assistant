"""Automated tests for the non-GUI parts of JARVIS."""
from datetime import datetime

import pytest

import config
from assistant import commands
from assistant.auth import AuthError, AuthService
from assistant.commands import CommandHandler
from assistant.pdf_reader import PDFError, chunk_text, sample_for_summary, top_chunks, validate_pdf
from assistant.reminders import ReminderManager, normalize_numbers, parse_reminder
from assistant.text_to_speech import clean_for_speech
from database.database import Database


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "test.db")


@pytest.fixture
def auth(db):
    return AuthService(db)


@pytest.fixture
def user(auth):
    return auth.sign_up("alice_1", "Alice", "secret123", "secret123")


# ---------- authentication ----------
def test_sign_up_and_sign_in(auth, user):
    assert user["display_name"] == "Alice"
    assert auth.sign_in("ALICE_1", "secret123")["id"] == user["id"]


def test_password_is_not_stored_in_plain_text(db, user):
    row = db.get_user(user["id"])
    assert "secret123" not in row["password_hash"] and len(row["salt"]) == 32


def test_duplicate_username_rejected(auth, user):
    with pytest.raises(AuthError):
        auth.sign_up("alice_1", "Other", "secret123", "secret123")


@pytest.mark.parametrize("name,pw", [("ab", "secret123"), ("bad name!", "secret123"),
                                     ("bob", "short1"), ("bob", "onlyletters")])
def test_invalid_signup(auth, name, pw):
    with pytest.raises(AuthError):
        auth.sign_up(name, "Bob", pw, pw)


def test_wrong_password_and_lockout(auth, user):
    for _ in range(config.MAX_LOGIN_ATTEMPTS):
        with pytest.raises(AuthError):
            auth.sign_in("alice_1", "wrongpass1")
    with pytest.raises(AuthError, match="Too many"):
        auth.sign_in("alice_1", "secret123")


def test_change_password_and_profile(auth, user):
    auth.change_password(user["id"], "secret123", "newpass456", "newpass456")
    assert auth.sign_in("alice_1", "newpass456")
    prefs = dict(user["preferences"], personality="witty", assistant_name="Friday")
    updated = auth.save_profile(user["id"], "Alicia", prefs)
    assert updated["display_name"] == "Alicia" and updated["preferences"]["assistant_name"] == "Friday"


def test_delete_account_removes_data(db, auth, user):
    cid = db.create_conversation(user["id"], "hi")
    db.add_message(cid, "user", "hello")
    auth.delete_account(user["id"], "secret123")
    assert db.get_messages(cid) == []


# ---------- per-user data isolation ----------
def test_users_cannot_see_each_others_history(db, auth, user):
    other = auth.sign_up("bob_22", "Bob", "secret123", "secret123")
    cid = db.create_conversation(user["id"], "private")
    assert db.list_conversations(other["id"]) == []
    assert not db.conversation_belongs_to(other["id"], cid)
    db.delete_conversation(other["id"], cid)  # must not delete Alice's chat
    assert len(db.list_conversations(user["id"])) == 1


# ---------- conversation history ----------
def test_messages_saved_in_order(db, user):
    cid = db.create_conversation(user["id"], "t")
    db.add_message(cid, "user", "a")
    db.add_message(cid, "assistant", "b")
    assert [m["content"] for m in db.get_messages(cid)] == ["a", "b"]
    db.clear_conversations(user["id"])
    assert db.list_conversations(user["id"]) == []


# ---------- reminders ----------
NOW = datetime(2026, 1, 10, 14, 0)


def test_number_words():
    assert normalize_numbers("five thirty p m") == "5 30 pm"
    assert normalize_numbers("twenty five") == "25"


def test_reminder_in_minutes():
    p = parse_reminder("remind me to call mom in 10 minutes", NOW)
    assert p.task == "call mom" and p.due == datetime(2026, 1, 10, 14, 10)


def test_reminder_spoken_time_pm():
    p = parse_reminder("remind me to buy milk at five thirty p m", NOW)
    assert p.task == "buy milk" and p.due == datetime(2026, 1, 10, 17, 30)


def test_reminder_tomorrow_and_past_time_rolls_over():
    assert parse_reminder("remind me to study tomorrow at 9 am", NOW).due == datetime(2026, 1, 11, 9, 0)
    assert parse_reminder("remind me to run at 8 am", NOW).due == datetime(2026, 1, 11, 8, 0)


def test_reminder_without_time_is_none():
    assert parse_reminder("remind me to dance", NOW) is None


def test_reminder_manager_flow(db, user):
    mgr = ReminderManager(db, user["id"])
    mgr.add(parse_reminder("remind me to test in 1 minute"))
    assert len(mgr.pending()) == 1 and mgr.pop_due() == []
    db.add_reminder(user["id"], "past", "2000-01-01 00:00:00")
    assert [r["text"] for r in mgr.pop_due()] == ["past"] and mgr.pop_due() == []
    mgr.complete(mgr.all()[0]["id"])
    assert len(mgr.pending()) == 1


# ---------- commands ----------
@pytest.fixture
def handler(db, user, monkeypatch):
    monkeypatch.setattr(commands.webbrowser, "open", lambda url: opened.append(url))
    monkeypatch.setattr(commands, "_start_process", lambda exe: started.append(exe))
    monkeypatch.setattr(commands.sys, "platform", "win32")
    opened.clear(); started.clear()
    return CommandHandler(ReminderManager(db, user["id"]), {"Docs": "https://docs.google.com"})


opened, started = [], []


def test_open_website_and_app(handler):
    assert "youtube" in handler.handle("Open YouTube").response.lower() and "youtube" in opened[0]
    handler.handle("open notepad")
    assert started == ["notepad.exe"]


def test_custom_shortcut(handler):
    handler.handle("open docs")
    assert opened == ["https://docs.google.com"]


def test_unapproved_app_is_refused(handler):
    r = handler.handle("open powershell")
    assert "approved" in r.response and not started


def test_search(handler):
    handler.handle("search for python tutorials")
    assert opened[0].endswith("python+tutorials")


def test_time_and_date(handler):
    assert "It's" in handler.handle("what time is it").response
    assert "Today is" in handler.handle("What's the date today?").response


def test_voice_reminder_command(handler):
    assert "remind you to call mom" in handler.handle("remind me to call mom in 5 minutes").response
    assert "call mom" in handler.handle("show my reminders").response


def test_normal_question_goes_to_ai(handler):
    assert handler.handle("Why is the sky blue?") is None


# ---------- PDF + misc ----------
def test_pdf_validation(tmp_path):
    fake = tmp_path / "x.pdf"
    fake.write_text("not a pdf")
    with pytest.raises(PDFError):
        validate_pdf(fake)
    with pytest.raises(PDFError):
        validate_pdf(tmp_path / "missing.pdf")


def test_top_chunks_finds_relevant_text():
    text = ("Cats are small animals. " * 100) + ("The mitochondria produces energy for the cell. " * 30)
    assert "mitochondria" in top_chunks("what does the mitochondria do", text, 1)[0]
    assert len(chunk_text(text)) > 3
    assert len(sample_for_summary(text * 5, 3000)) < 3600


def test_clean_for_speech():
    assert clean_for_speech("**Hello** see https://x.com") == "Hello see link"


def test_extract_text_from_real_pdf(tmp_path):
    fitz = pytest.importorskip("fitz")
    from assistant.pdf_reader import extract_text
    path = tmp_path / "doc.pdf"
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "Photosynthesis converts sunlight into chemical energy in plants.")
    doc.save(path)
    text, pages = extract_text(path)
    assert pages == 1 and "Photosynthesis" in text
