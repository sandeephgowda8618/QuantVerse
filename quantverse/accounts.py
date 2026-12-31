"""People who can sign in: passwords, sessions and settings."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime
from typing import Literal
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from . import db, universe

SESSION_DAYS = 30
TRIES, WINDOW = 8, "15 minutes"               # wrong passwords allowed for one email from one address
COST = {"n": 2**15, "r": 8, "p": 3, "maxmem": 2**26}


class Refused(Exception):
    def __init__(self, reason: str, status: int = 400):
        super().__init__(reason)
        self.reason, self.status = reason, status


class Preferences(BaseModel):
    """Every one of these changes something in the web app."""
    start_page: Literal["brief", "ask", "moves", "options", "gaps", "risk"] = "brief"
    watchlist: list[str] = Field(["SPY", "QQQ", "NVDA", "AAPL"], min_length=1, max_length=6)
    chart_days: Literal[22, 45, 90] | None = Field(None, description="Empty lets each page choose.")
    candles: Literal["green-red", "blue-orange"] = "green-red"
    full_team: bool = Field(False, description="Ask with every agent switched on. Slower and no more accurate.")

    @field_validator("watchlist")
    @classmethod
    def covered(cls, tickers: list[str]) -> list[str]:
        tickers = list(dict.fromkeys(t.strip().upper() for t in tickers))
        if unknown := sorted(set(tickers) - {a["ticker"] for a in universe.assets()}):
            raise ValueError(f"{', '.join(unknown)} is not covered")
        return tickers


class User(BaseModel):
    id: UUID
    email: str
    name: str
    created_at: datetime
    settings: Preferences


class Session(BaseModel):
    id: UUID
    agent: str
    created_at: datetime
    seen_at: datetime
    current: bool


def clean_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+", email):
        raise Refused("That does not look like an email address.")
    return email


def clean_name(name: str) -> str:
    name = " ".join(name.split())
    if not 1 <= len(name) <= 80:
        raise Refused("Please give a name of up to 80 characters.")
    return name


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **COST).hex()}"


def matches(password: str, stored: str) -> bool:
    salt, digest = (bytes.fromhex(x) for x in stored.split("$"))
    return hmac.compare_digest(hashlib.scrypt(password.encode(), salt=salt, **COST), digest)


NOBODY = hash_password(secrets.token_hex())    # compared against when the email is unknown, so both cases take as long


def check_new(password: str, email: str) -> None:
    if not 10 <= len(password) <= 200:
        raise Refused("Use a password of at least 10 characters.")
    if password.lower() in (email, email.split("@")[0]) or len(set(password)) < 4:
        raise Refused("That password is too easy to guess.")


def _user(row: dict) -> User:
    return User(id=row["id"], email=row["email"], name=row["name"], created_at=row["created_at"], settings=Preferences(**row["settings"]))


def create(email: str, name: str, password: str) -> User:
    email, name = clean_email(email), clean_name(name)
    check_new(password, email)
    rows = db.query("INSERT INTO users (email, name, password) VALUES (%s, %s, %s) ON CONFLICT (email) DO NOTHING RETURNING *",
                    (email, name, hash_password(password)))
    if not rows:
        raise Refused("There is already an account with that email. Sign in instead.", 409)
    return _user(rows[0])


def check_sign_in(email: str, password: str, address: str) -> User:
    email = email.strip().lower()[:254]
    key = hashlib.sha256(f"{email} {address}".encode()).hexdigest()
    db.execute(f"DELETE FROM sign_in_failures WHERE at < now() - interval '{WINDOW}'")
    if db.query("SELECT count(*) AS n FROM sign_in_failures WHERE key = %s", (key,))[0]["n"] >= TRIES:
        raise Refused("Too many wrong passwords. Try again in 15 minutes.", 429)
    rows = db.query("SELECT * FROM users WHERE email = %s", (email,))
    if not matches(password[:200], rows[0]["password"] if rows else NOBODY) or not rows:
        db.execute("INSERT INTO sign_in_failures (key) VALUES (%s)", (key,))
        raise Refused("The email or password is wrong.", 401)
    db.execute("DELETE FROM sign_in_failures WHERE key = %s", (key,))
    return _user(rows[0])


def confirm(user: User, password: str) -> None:
    """Ask for the password again before something that can lock its owner out."""
    if not matches(password[:200], db.query("SELECT password FROM users WHERE id = %s", (user.id,))[0]["password"]):
        raise Refused("The current password is wrong.", 403)


def digest(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def start_session(user: User, agent: str) -> str:
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM sessions WHERE expires_at < now()")
    db.execute("INSERT INTO sessions (token, user_id, agent, expires_at) VALUES (%s, %s, %s, now() + make_interval(days => %s))",
               (digest(token), user.id, agent[:300], SESSION_DAYS))
    return token


def signed_in(token: str) -> User | None:
    rows = db.query("SELECT u.*, s.seen_at < now() - interval '10 minutes' AS stale FROM sessions s JOIN users u ON u.id = s.user_id "
                    "WHERE s.token = %s AND s.expires_at > now()", (digest(token),))
    if rows and rows[0]["stale"]:
        db.execute("UPDATE sessions SET seen_at = now() WHERE token = %s", (digest(token),))
    return _user(rows[0]) if rows else None


def end_session(token: str) -> None:
    db.execute("DELETE FROM sessions WHERE token = %s", (digest(token),))


def end_others(user: User, token: str) -> int:
    return db.execute("DELETE FROM sessions WHERE user_id = %s AND token <> %s", (user.id, digest(token)))


def sessions(user: User, token: str) -> list[Session]:
    return [Session(**r) for r in db.query("SELECT id, agent, created_at, seen_at, token = %s AS current FROM sessions "
                                           "WHERE user_id = %s AND expires_at > now() ORDER BY 5 DESC, seen_at DESC", (digest(token), user.id))]


def update(user: User, name: str, email: str, password: str | None) -> User:
    name, email = clean_name(name), clean_email(email)
    if email != user.email:
        confirm(user, password or "")
    try:
        return _user(db.query("UPDATE users SET name = %s, email = %s WHERE id = %s RETURNING *", (name, email, user.id))[0])
    except psycopg.errors.UniqueViolation as e:
        raise Refused("Another account already uses that email.", 409) from e


def save_settings(user: User, new: Preferences) -> User:
    return _user(db.query("UPDATE users SET settings = %s WHERE id = %s RETURNING *", (Jsonb(new.model_dump()), user.id))[0])


def set_password(user: User, new: str) -> None:
    check_new(new, user.email)
    db.execute("UPDATE users SET password = %s WHERE id = %s", (hash_password(new), user.id))


def reset(email: str, new: str) -> None:
    """For whoever runs the server. There is no reset by email, because the app sends none."""
    rows = db.query("SELECT * FROM users WHERE email = %s", (clean_email(email),))
    if not rows:
        raise Refused("There is no account with that email.")
    set_password(_user(rows[0]), new)
    db.execute("DELETE FROM sessions WHERE user_id = %s", (rows[0]["id"],))


def delete(user: User) -> None:
    db.execute("DELETE FROM users WHERE id = %s", (user.id,))
