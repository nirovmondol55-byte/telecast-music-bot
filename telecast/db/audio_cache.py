# Copyright (C) @itsSmartDev

from datetime import datetime, timezone


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


class AudioCacheMixin:
    """Maps a music track id to the Telegram file_id of its already-uploaded audio."""

    async def get_audio_cache(self, video_id):
        def op(conn):
            row = conn.execute(
                "SELECT video_id, file_id, file_unique_id, title, duration, size, cached_at "
                "FROM audio_cache WHERE video_id = ?",
                (video_id,),
            ).fetchone()
            return dict(row) if row is not None else None

        return await self._run(op)

    async def set_audio_cache(self, video_id, file_id, file_unique_id, title, duration, size):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO audio_cache "
                    "(video_id, file_id, file_unique_id, title, duration, size, cached_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(video_id) DO UPDATE SET "
                    "file_id = excluded.file_id, file_unique_id = excluded.file_unique_id, "
                    "title = excluded.title, duration = excluded.duration, "
                    "size = excluded.size, cached_at = excluded.cached_at",
                    (
                        video_id,
                        file_id,
                        file_unique_id,
                        title,
                        int(duration or 0),
                        int(size or 0),
                        _now_iso(),
                    ),
                )

        await self._run(op)

    async def delete_audio_cache(self, video_id):
        def op(conn):
            with conn:
                conn.execute("DELETE FROM audio_cache WHERE video_id = ?", (video_id,))

        await self._run(op)
