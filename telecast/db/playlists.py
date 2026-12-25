# Copyright (C) @itsSmartDev

import json
from datetime import datetime, timezone


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


def _row_to_playlist(row):
    try:
        tracks = json.loads(row["tracks"])
    except (TypeError, ValueError):
        tracks = []
    return {
        "chat_id": row["chat_id"],
        "name": row["name"],
        "tracks": tracks if isinstance(tracks, list) else [],
        "updated_at": row["updated_at"],
    }


class PlaylistsMixin:
    async def save_playlist(self, chat_id, name, tracks):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO playlists (chat_id, name, tracks, updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(chat_id, name) DO UPDATE SET "
                    "tracks = excluded.tracks, updated_at = excluded.updated_at",
                    (
                        chat_id,
                        name,
                        json.dumps(list(tracks or []), ensure_ascii=False, default=str),
                        _now_iso(),
                    ),
                )

        await self._run(op)

    async def get_playlist(self, chat_id, name):
        def op(conn):
            row = conn.execute(
                "SELECT chat_id, name, tracks, updated_at FROM playlists "
                "WHERE chat_id = ? AND name = ?",
                (chat_id, name),
            ).fetchone()
            return _row_to_playlist(row) if row is not None else None

        return await self._run(op)

    async def list_playlists(self, chat_id):
        def op(conn):
            rows = conn.execute(
                "SELECT chat_id, name, tracks, updated_at FROM playlists "
                "WHERE chat_id = ? ORDER BY updated_at DESC, name ASC LIMIT 100",
                (chat_id,),
            ).fetchall()
            return [_row_to_playlist(row) for row in rows]

        return await self._run(op)

    async def delete_playlist(self, chat_id, name):
        def op(conn):
            with conn:
                conn.execute(
                    "DELETE FROM playlists WHERE chat_id = ? AND name = ?",
                    (chat_id, name),
                )

        await self._run(op)
