# Copyright (C) @itsSmartDev

import time

from telecast.core.logging import logger


class HistoryMixin:
    async def increment_songs_played(self):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO stats (key, value) VALUES ('total_songs_played', 1) "
                    "ON CONFLICT(key) DO UPDATE SET value = value + 1"
                )

        await self._run(op)

    async def get_total_songs_played(self):
        def op(conn):
            row = conn.execute(
                "SELECT value FROM stats WHERE key = 'total_songs_played'"
            ).fetchone()
            return int(row["value"]) if row is not None else 0

        return await self._run(op)

    async def track_song_play(self, chat_id, user_id, user_name, song_title, duration=0, thumbnail=""):
        played_at = time.time()

        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO play_history "
                    "(chat_id, user_id, user_name, song_title, duration, thumbnail, played_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        chat_id,
                        user_id,
                        user_name,
                        song_title,
                        float(duration or 0),
                        thumbnail or "",
                        played_at,
                    ),
                )

        await self._run(op)
        logger.info(f"Tracked play: {user_name} played {song_title} in chat {chat_id}")

    async def get_group_stats(self, chat_id, period="daily"):
        since = time.time() - (86400 if period == "daily" else 7 * 86400)

        def op(conn):
            top_users = conn.execute(
                "SELECT user_id, user_name, COUNT(*) AS count FROM play_history "
                "WHERE chat_id = ? AND played_at >= ? "
                "GROUP BY user_id, user_name ORDER BY count DESC LIMIT 5",
                (chat_id, since),
            ).fetchall()

            top_songs = conn.execute(
                "SELECT song_title, COUNT(*) AS count, MAX(thumbnail) AS thumb FROM play_history "
                "WHERE chat_id = ? AND played_at >= ? "
                "GROUP BY song_title ORDER BY count DESC LIMIT 5",
                (chat_id, since),
            ).fetchall()

            total = conn.execute(
                "SELECT COUNT(*) AS total_songs, COALESCE(SUM(duration), 0) AS total_duration "
                "FROM play_history WHERE chat_id = ? AND played_at >= ?",
                (chat_id, since),
            ).fetchone()

            total_stats = None
            if total is not None and total["total_songs"] > 0:
                unique_users = [
                    row["user_id"]
                    for row in conn.execute(
                        "SELECT DISTINCT user_id FROM play_history "
                        "WHERE chat_id = ? AND played_at >= ?",
                        (chat_id, since),
                    ).fetchall()
                ]
                total_stats = {
                    "_id": None,
                    "total_songs": int(total["total_songs"]),
                    "total_duration": total["total_duration"] or 0,
                    "unique_users": unique_users,
                }

            return {
                "top_users": [
                    {
                        "_id": {"user_id": row["user_id"], "user_name": row["user_name"]},
                        "count": int(row["count"]),
                    }
                    for row in top_users
                ],
                "top_songs": [
                    {"_id": row["song_title"], "count": int(row["count"]), "thumb": row["thumb"]}
                    for row in top_songs
                ],
                "total_stats": total_stats,
            }

        return await self._run(op)

    async def get_global_stats(self):
        def op(conn):
            top_groups = conn.execute(
                "SELECT chat_id, COUNT(*) AS count FROM play_history "
                "GROUP BY chat_id ORDER BY count DESC LIMIT 5"
            ).fetchall()

            top_users = conn.execute(
                "SELECT user_id, user_name, COUNT(*) AS count FROM play_history "
                "GROUP BY user_id, user_name ORDER BY count DESC LIMIT 5"
            ).fetchall()

            top_songs = conn.execute(
                "SELECT song_title, COUNT(*) AS count, MAX(thumbnail) AS thumb FROM play_history "
                "GROUP BY song_title ORDER BY count DESC LIMIT 5"
            ).fetchall()

            total = conn.execute(
                "SELECT COUNT(*) AS total_songs, COALESCE(SUM(duration), 0) AS total_duration "
                "FROM play_history"
            ).fetchone()

            total_stats = None
            if total is not None and total["total_songs"] > 0:
                unique_groups = [
                    row["chat_id"]
                    for row in conn.execute(
                        "SELECT DISTINCT chat_id FROM play_history"
                    ).fetchall()
                ]
                total_stats = {
                    "_id": None,
                    "total_songs": int(total["total_songs"]),
                    "total_duration": total["total_duration"] or 0,
                    "unique_groups": unique_groups,
                }

            groups = []
            for row in top_groups:
                chat_info = conn.execute(
                    "SELECT chat_title FROM broadcast_groups WHERE chat_id = ?",
                    (row["chat_id"],),
                ).fetchone()
                groups.append({
                    "_id": row["chat_id"],
                    "count": int(row["count"]),
                    "chat_title": (chat_info["chat_title"] if chat_info else None) or "Unknown Group",
                })

            return {
                "top_groups": groups,
                "top_users": [
                    {
                        "_id": {"user_id": row["user_id"], "user_name": row["user_name"]},
                        "count": int(row["count"]),
                    }
                    for row in top_users
                ],
                "top_songs": [
                    {"_id": row["song_title"], "count": int(row["count"]), "thumb": row["thumb"]}
                    for row in top_songs
                ],
                "total_stats": total_stats,
            }

        return await self._run(op)
