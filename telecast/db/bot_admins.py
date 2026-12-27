# Copyright (C) @itsSmartDev

from datetime import datetime, timezone


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


class BotAdminsMixin:
    """Global bot admins (can open /admin panel and use admin tools)."""

    async def add_bot_admin(self, user_id, user_name):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO bot_admins (user_id, user_name, added_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(user_id) DO UPDATE SET user_name = excluded.user_name",
                    (int(user_id), user_name, _now_iso()),
                )

        await self._run(op)

    async def remove_bot_admin(self, user_id):
        def op(conn):
            with conn:
                conn.execute(
                    "DELETE FROM bot_admins WHERE user_id = ?", (int(user_id),)
                )

        await self._run(op)

    async def get_bot_admins(self):
        def op(conn):
            rows = conn.execute(
                "SELECT user_id, user_name, added_at FROM bot_admins ORDER BY added_at ASC"
            ).fetchall()
            return [dict(row) for row in rows]

        return await self._run(op)

    async def is_bot_admin(self, user_id):
        def op(conn):
            row = conn.execute(
                "SELECT 1 FROM bot_admins WHERE user_id = ?", (int(user_id),)
            ).fetchone()
            return row is not None

        return await self._run(op)
