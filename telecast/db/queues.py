# Copyright (C) @itsSmartDev

import json


def _dumps(obj):
    return json.dumps(obj, ensure_ascii=False, default=str)


class QueuesMixin:
    async def get_queue(self, chat_id):
        def op(conn):
            with conn:
                row = conn.execute(
                    "SELECT tracks, current_index FROM queues WHERE chat_id = ?",
                    (chat_id,),
                ).fetchone()
                if row is None:
                    conn.execute(
                        "INSERT INTO queues (chat_id, tracks, current_index) VALUES (?, '[]', 0)",
                        (chat_id,),
                    )
                    return {"chat_id": chat_id, "tracks": [], "current_index": 0}
                try:
                    tracks = json.loads(row["tracks"])
                except (TypeError, ValueError):
                    tracks = []
                return {
                    "chat_id": chat_id,
                    "tracks": tracks if isinstance(tracks, list) else [],
                    "current_index": row["current_index"],
                }

        return await self._run(op)

    async def update_queue(self, chat_id, tracks, current_index=0):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO queues (chat_id, tracks, current_index) VALUES (?, ?, ?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET "
                    "tracks = excluded.tracks, current_index = excluded.current_index",
                    (chat_id, _dumps(list(tracks or [])), int(current_index or 0)),
                )

        await self._run(op)

    async def clear_queue(self, chat_id):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO queues (chat_id, tracks, current_index) VALUES (?, '[]', 0) "
                    "ON CONFLICT(chat_id) DO UPDATE SET tracks = '[]', current_index = 0",
                    (chat_id,),
                )

        await self._run(op)
