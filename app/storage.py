"""Persistence for the local demo profile, saved titles, and recent activity."""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / ".data" / "watchlist.sqlite3"
ACTIVITY_ACTIONS = {"view", "like", "dislike", "watched"}
_database_override = None


def _default_profile():
    return {
        "name": "Movie lover",
        "favorite_genres": [],
        "preferred_type": "",
        "hide_unavailable": False,
    }


def _database_path():
    if _database_override is not None:
        return _database_override
    return Path(os.environ.get("WATCHLIST_DB_PATH") or DEFAULT_DB_PATH).expanduser()


@contextmanager
def _connection():
    connection = sqlite3.connect(_database_path(), timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db(db_path=None):
    """Initialize the store; an explicit path selects it until the next init call."""
    global _database_override
    _database_override = Path(db_path).expanduser() if db_path is not None else None
    _database_path().parent.mkdir(parents=True, exist_ok=True)
    with _connection() as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                data TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS watchlist (
                title_id TEXT PRIMARY KEY,
                added_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
            CREATE TABLE IF NOT EXISTS activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title_id TEXT NOT NULL,
                action TEXT NOT NULL CHECK (action IN ('view', 'like', 'dislike', 'watched')),
                created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
            );
        """)
        connection.execute(
            "INSERT OR IGNORE INTO profile (id, data) VALUES (1, ?)",
            (json.dumps(_default_profile()),),
        )


def get_profile():
    with _connection() as connection:
        row = connection.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    return json.loads(row["data"]) if row else _default_profile()


def save_profile(profile):
    defaults = _default_profile()
    data = {key: profile.get(key, default) for key, default in defaults.items()}
    with _connection() as connection:
        connection.execute(
            "INSERT INTO profile (id, data) VALUES (1, ?) "
            "ON CONFLICT(id) DO UPDATE SET data = excluded.data",
            (json.dumps(data),),
        )
    return data


def get_watchlist_ids():
    with _connection() as connection:
        rows = connection.execute(
            "SELECT title_id FROM watchlist ORDER BY added_at DESC, rowid DESC"
        ).fetchall()
    return [row["title_id"] for row in rows]


def set_saved(title_id, saved):
    with _connection() as connection:
        if saved:
            connection.execute("INSERT OR IGNORE INTO watchlist (title_id) VALUES (?)", (title_id,))
        else:
            connection.execute("DELETE FROM watchlist WHERE title_id = ?", (title_id,))


def record_activity(title_id, action):
    if action not in ACTIVITY_ACTIONS:
        raise ValueError("Unknown activity action")
    with _connection() as connection:
        connection.execute(
            "INSERT INTO activity (title_id, action) VALUES (?, ?)", (title_id, action)
        )
        connection.execute(
            "DELETE FROM activity WHERE id NOT IN "
            "(SELECT id FROM activity ORDER BY id DESC LIMIT 500)"
        )


def get_recent_activity(limit=30):
    with _connection() as connection:
        rows = connection.execute(
            "SELECT id, title_id, action, created_at FROM activity ORDER BY id DESC LIMIT ?",
            (max(0, min(int(limit), 500)),),
        ).fetchall()
    return [dict(row) for row in rows]


def clear_activity():
    with _connection() as connection:
        connection.execute("DELETE FROM activity")
