# Copyright (C) @itsSmartDev

"""SQLite database layer (replaces the old MongoDB/motor backend).

Everything is stored in a single local SQLite file (``Config.DB_PATH``,
default ``data/vcbot.db``). The blocking ``sqlite3`` calls run in a worker
thread so the asyncio event loop (and voice chat streaming) never blocks.
"""

import asyncio
import os
import sqlite3
import threading

from telecast.core.config import Config
from telecast.core.logging import logger


SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_settings (
    chat_id INTEGER PRIMARY KEY,
    data TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS queues (
    chat_id INTEGER PRIMARY KEY,
    tracks TEXT NOT NULL DEFAULT '[]',
    current_index INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS playlists (
    chat_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    tracks TEXT NOT NULL DEFAULT '[]',
    updated_at TEXT,
    PRIMARY KEY (chat_id, name)
);

CREATE TABLE IF NOT EXISTS vc_admins (
    chat_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    user_name TEXT,
    added_at TEXT,
    PRIMARY KEY (chat_id, user_id)
);

CREATE TABLE IF NOT EXISTS broadcast_users (
    user_id INTEGER PRIMARY KEY,
    user_name TEXT,
    username TEXT,
    last_interaction TEXT
);

CREATE TABLE IF NOT EXISTS broadcast_groups (
    chat_id INTEGER PRIMARY KEY,
    chat_title TEXT,
    joined_at TEXT
);

CREATE TABLE IF NOT EXISTS stats (
    key TEXT PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS play_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    user_id INTEGER,
    user_name TEXT,
    song_title TEXT,
    duration REAL DEFAULT 0,
    thumbnail TEXT DEFAULT '',
    played_at REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_play_history_chat_time
    ON play_history (chat_id, played_at);

CREATE INDEX IF NOT EXISTS idx_play_history_time
    ON play_history (played_at);

CREATE TABLE IF NOT EXISTS audio_cache (
    video_id TEXT PRIMARY KEY,
    file_id TEXT,
    file_unique_id TEXT,
    title TEXT,
    duration INTEGER DEFAULT 0,
    size INTEGER DEFAULT 0,
    cached_at TEXT
);

CREATE TABLE IF NOT EXISTS bot_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS bot_admins (
    user_id INTEGER PRIMARY KEY,
    user_name TEXT,
    added_at TEXT
);
"""


class SQLiteDatabase:
    def __init__(self):
        self.conn = None
        self.path = None
        self._lock = threading.Lock()

    async def connect(self):
        self.path = Config.DB_PATH
        try:
            await asyncio.to_thread(self._open)
            logger.info(f"Connected to SQLite database: {os.path.abspath(self.path)}")
        except Exception as e:
            logger.error(f"SQLite connection failed: {e}")
            raise

    def _open(self):
        with self._lock:
            db_dir = os.path.dirname(os.path.abspath(self.path))
            if db_dir:
                os.makedirs(db_dir, exist_ok=True)
            conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA busy_timeout=30000")
            self.conn = conn
            with self.conn:
                self.conn.executescript(SCHEMA)

    async def close(self):
        if self.conn:
            await asyncio.to_thread(self._close)
            logger.info("SQLite database closed")

    def _close(self):
        with self._lock:
            if self.conn:
                try:
                    self.conn.commit()
                finally:
                    self.conn.close()
                    self.conn = None

    async def _run(self, func, *args):
        """Run ``func(conn)`` in a worker thread under the DB lock."""
        def runner():
            with self._lock:
                if self.conn is None:
                    raise RuntimeError("Database is not connected")
                return func(self.conn)

        return await asyncio.to_thread(runner)
