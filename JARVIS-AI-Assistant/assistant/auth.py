"""Sign up / sign in with salted PBKDF2 password hashing (no plain-text passwords)."""
import hashlib
import hmac
import json
import re
import secrets
import time

import config
from database.database import Database


class AuthError(Exception):
    """Raised with a user-friendly message."""


def hash_password(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt,
                               config.PASSWORD_ITERATIONS).hex()


def merged_preferences(raw: str) -> dict:
    prefs = dict(config.DEFAULT_PREFERENCES)
    try:
        prefs.update(json.loads(raw or "{}"))
    except json.JSONDecodeError:
        pass
    return prefs


class AuthService:
    def __init__(self, db: Database):
        self.db = db
        self._fails = {}  # username -> (count, locked_until)

    # ---------- validation ----------
    @staticmethod
    def validate_username(username: str) -> str:
        username = (username or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
            raise AuthError("Username must be 3-20 characters: letters, numbers or underscore.")
        return username

    @staticmethod
    def validate_password(password: str) -> None:
        if len(password or "") < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
            raise AuthError("Password must be at least 8 characters with a letter and a number.")

    @staticmethod
    def validate_display_name(name: str) -> str:
        name = " ".join((name or "").split())
        if not 1 <= len(name) <= 30:
            raise AuthError("Display name must be 1-30 characters.")
        return name

    @staticmethod
    def _public(row: dict) -> dict:
        return {"id": row["id"], "username": row["username"], "display_name": row["display_name"],
                "preferences": merged_preferences(row["preferences"])}

    # ---------- actions ----------
    def sign_up(self, username, display_name, password, confirm) -> dict:
        username = self.validate_username(username)
        display_name = self.validate_display_name(display_name)
        self.validate_password(password)
        if password != confirm:
            raise AuthError("Passwords do not match.")
        salt = secrets.token_bytes(16)
        try:
            uid = self.db.create_user(username, display_name, hash_password(password, salt), salt.hex(),
                                      {"assistant_name": "JARVIS"})
        except ValueError as e:
            raise AuthError(str(e))
        return self._public(self.db.get_user(uid))

    def sign_in(self, username, password) -> dict:
        key = (username or "").strip().lower()
        count, until = self._fails.get(key, (0, 0))
        if until > time.time():
            raise AuthError(f"Too many attempts. Try again in {int(until - time.time()) + 1} seconds.")
        row = self.db.get_user_by_username(key)
        # Always hash, so response time does not reveal whether the user exists.
        salt = bytes.fromhex(row["salt"]) if row else b"\0" * 16
        candidate = hash_password(password or "", salt)
        if not row or not hmac.compare_digest(candidate, row["password_hash"]):
            count += 1
            until = time.time() + config.LOCKOUT_SECONDS if count >= config.MAX_LOGIN_ATTEMPTS else 0
            self._fails[key] = (0 if until else count, until)
            raise AuthError("Incorrect username or password.")
        self._fails.pop(key, None)
        return self._public(row)

    def change_password(self, user_id, old_password, new_password, confirm):
        row = self.db.get_user(user_id)
        if not row or not hmac.compare_digest(hash_password(old_password or "", bytes.fromhex(row["salt"])),
                                              row["password_hash"]):
            raise AuthError("Current password is incorrect.")
        self.validate_password(new_password)
        if new_password != confirm:
            raise AuthError("New passwords do not match.")
        salt = secrets.token_bytes(16)
        self.db.update_password(user_id, hash_password(new_password, salt), salt.hex())

    def save_profile(self, user_id, display_name, preferences) -> dict:
        self.db.update_profile(user_id, self.validate_display_name(display_name), preferences)
        return self._public(self.db.get_user(user_id))

    def delete_account(self, user_id, password):
        row = self.db.get_user(user_id)
        if not row or not hmac.compare_digest(hash_password(password or "", bytes.fromhex(row["salt"])),
                                              row["password_hash"]):
            raise AuthError("Password is incorrect.")
        self.db.delete_user(user_id)
