# Copyright (C) @itsSmartDev

from datetime import datetime, timezone


def _now_iso():
    return datetime.now(timezone.utc).isoformat()


class VCAdminsMixin:
    async def add_vc_admin(self, chat_id, user_id, user_name):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO vc_admins (chat_id, user_id, user_name, added_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(chat_id, user_id) DO UPDATE SET "
                    "user_name = excluded.user_name, added_at = excluded.added_at",
                    (chat_id, user_id, user_name, _now_iso()),
                )

        await self._run(op)

    async def remove_vc_admin(self, chat_id, user_id):
        def op(conn):
            with conn:
                conn.execute(
                    "DELETE FROM vc_admins WHERE chat_id = ? AND user_id = ?",
                    (chat_id, user_id),
                )

        await self._run(op)

    async def is_vc_admin(self, chat_id, user_id):
        def op(conn):
            row = conn.execute(
                "SELECT 1 FROM vc_admins WHERE chat_id = ? AND user_id = ?",
                (chat_id, user_id),
            ).fetchone()
            return row is not None

        return await self._run(op)

    async def get_vc_admins(self, chat_id):
        def op(conn):
            rows = conn.execute(
                "SELECT chat_id, user_id, user_name, added_at FROM vc_admins "
                "WHERE chat_id = ? ORDER BY added_at ASC LIMIT 100",
                (chat_id,),
            ).fetchall()
            return [dict(row) for row in rows]

        return await self._run(op)
