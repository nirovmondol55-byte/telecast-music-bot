# Copyright (C) @itsSmartDev

from datetime import datetime, timezone


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


class BroadcastMixin:
    async def save_broadcast_user(self, user_id, user_name, username=None):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO broadcast_users (user_id, user_name, username, last_interaction) "
                    "VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(user_id) DO UPDATE SET "
                    "user_name = excluded.user_name, username = excluded.username, "
                    "last_interaction = excluded.last_interaction",
                    (user_id, user_name, username, _now_iso()),
                )

        await self._run(op)

    async def save_broadcast_group(self, chat_id, chat_title):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO broadcast_groups (chat_id, chat_title, joined_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET "
                    "chat_title = excluded.chat_title, joined_at = excluded.joined_at",
                    (chat_id, chat_title, _now_iso()),
                )

        await self._run(op)

    async def get_all_broadcast_users(self):
        def op(conn):
            rows = conn.execute(
                "SELECT user_id, user_name, username, last_interaction FROM broadcast_users"
            ).fetchall()
            return [dict(row) for row in rows]

        return await self._run(op)

    async def get_all_broadcast_groups(self):
        def op(conn):
            rows = conn.execute(
                "SELECT chat_id, chat_title, joined_at FROM broadcast_groups"
            ).fetchall()
            return [dict(row) for row in rows]

        return await self._run(op)
