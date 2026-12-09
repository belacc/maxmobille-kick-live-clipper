from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .paths import DATA_DIR, ensure_dirs


class Database:
    def __init__(self, path: Path | None = None):
        if path is None:
            ensure_dirs()
            self.path = DATA_DIR / "maxmobille.db"
        else:
            self.path = path
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.migrate()

    @contextmanager
    def connect(self):
        with self._lock:
            connection = sqlite3.connect(self.path, timeout=20)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA foreign_keys=ON")
            try:
                yield connection
                connection.commit()
            finally:
                connection.close()

    def migrate(self) -> None:
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS streamers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS clips (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    streamer TEXT NOT NULL,
                    path TEXT NOT NULL UNIQUE,
                    duration INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    source_start TEXT,
                    viral_score INTEGER,
                    status TEXT NOT NULL DEFAULT 'ready'
                );
            """)

    def add_streamer(self, username: str) -> None:
        username = normalize_username(username)
        if not username:
            raise ValueError("Unesi Kick korisničko ime ili link.")
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO streamers(username, created_at) VALUES (?, ?)",
                (username, datetime.now(timezone.utc).isoformat()),
            )

    def list_streamers(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM streamers ORDER BY username")]

    def remove_streamer(self, streamer_id: int) -> None:
        with self.connect() as db:
            db.execute("DELETE FROM streamers WHERE id=?", (streamer_id,))

    def set_streamer_enabled(self, streamer_id: int, enabled: bool) -> None:
        with self.connect() as db:
            db.execute("UPDATE streamers SET enabled=? WHERE id=?", (int(enabled), streamer_id))

    def setting(self, key: str, default: str = "") -> str:
        with self.connect() as db:
            row = db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
            return row[0] if row else default

    def set_setting(self, key: str, value: object) -> None:
        with self.connect() as db:
            db.execute(
                "INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, str(value)),
            )

    def add_clip(self, streamer: str, path: Path, duration: int, viral_score: int | None = None, status: str = "ready") -> None:
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO clips(streamer,path,duration,created_at,viral_score,status) VALUES(?,?,?,?,?,?)",
                (streamer, str(path), duration, datetime.now(timezone.utc).isoformat(), viral_score, status),
            )

    def list_clips(self):
        with self.connect() as db:
            return [dict(row) for row in db.execute("SELECT * FROM clips ORDER BY created_at DESC")]


def normalize_username(value: str) -> str:
    value = value.strip().rstrip("/")
    if "/" in value:
        value = value.rsplit("/", 1)[-1]
    return "".join(ch for ch in value if ch.isalnum() or ch in "_-.").lower()

