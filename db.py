"""All SQL lives here. Every query on checks also filters by user_id."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

SESSION_DAYS = 7

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    created_at TEXT NOT NULL,
    score INTEGER,
    job_post TEXT NOT NULL,
    result_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS checks_by_user ON checks(user_id);
"""


def now() -> datetime:
    return datetime.now(timezone.utc)


@contextmanager
def connect():
    connection = sqlite3.connect(os.environ.get("MATCH_CHECKER_DB", "match_checker.db"))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:  # commits, or rolls back on an error
            yield connection
    finally:
        connection.close()


def create_tables():
    with connect() as c:
        c.executescript(SCHEMA)


def add_user(username: str, password_hash: str) -> bool:
    try:
        with connect() as c:
            c.execute("INSERT INTO users (username, password_hash) VALUES (?, ?)", (username, password_hash))
        return True
    except sqlite3.IntegrityError:
        return False


def get_user(username: str) -> sqlite3.Row | None:
    with connect() as c:
        return c.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def add_session(token_hash: str, user_id: int):
    expires = (now() + timedelta(days=SESSION_DAYS)).isoformat()
    with connect() as c:
        c.execute("DELETE FROM sessions WHERE expires_at < ?", (now().isoformat(),))
        c.execute("INSERT INTO sessions VALUES (?, ?, ?)", (token_hash, user_id, expires))


def get_session_user(token_hash: str) -> int | None:
    with connect() as c:
        row = c.execute(
            "SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?", (token_hash, now().isoformat())
        ).fetchone()
    return row["user_id"] if row else None


def delete_session(token_hash: str):
    with connect() as c:
        c.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))


def add_check(user_id: int, title: str, job_post: str, score: int | None, result_json: str) -> int:
    with connect() as c:
        return c.execute(
            "INSERT INTO checks (user_id, title, created_at, score, job_post, result_json) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, title, now().isoformat(timespec="seconds"), score, job_post, result_json),
        ).lastrowid


def list_checks(user_id: int) -> list[sqlite3.Row]:
    with connect() as c:
        return c.execute(
            "SELECT id, title, created_at, score FROM checks WHERE user_id = ? ORDER BY id DESC", (user_id,)
        ).fetchall()


def get_check(user_id: int, check_id: int) -> sqlite3.Row | None:
    with connect() as c:
        return c.execute("SELECT * FROM checks WHERE id = ? AND user_id = ?", (check_id, user_id)).fetchone()


def delete_check(user_id: int, check_id: int) -> bool:
    with connect() as c:
        return c.execute("DELETE FROM checks WHERE id = ? AND user_id = ?", (check_id, user_id)).rowcount == 1
