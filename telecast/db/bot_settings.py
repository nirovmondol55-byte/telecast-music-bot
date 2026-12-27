# Copyright (C) @itsSmartDev

import json


class BotSettingsMixin:
    """Global key/value settings for the whole bot (log group, support link, ...)."""

    async def get_bot_setting(self, key, default=None):
        def op(conn):
            row = conn.execute(
                "SELECT value FROM bot_settings WHERE key = ?", (key,)
            ).fetchone()
            if row is None:
                return default
            try:
                return json.loads(row["value"])
            except (TypeError, ValueError):
                return row["value"]

        return await self._run(op)

    async def set_bot_setting(self, key, value):
        def op(conn):
            with conn:
                conn.execute(
                    "INSERT INTO bot_settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value, ensure_ascii=False)),
                )

        await self._run(op)

    async def delete_bot_setting(self, key):
        def op(conn):
            with conn:
                conn.execute("DELETE FROM bot_settings WHERE key = ?", (key,))

        await self._run(op)

    async def get_all_bot_settings(self):
        def op(conn):
            rows = conn.execute("SELECT key, value FROM bot_settings").fetchall()
            result = {}
            for row in rows:
                try:
                    result[row["key"]] = json.loads(row["value"])
                except (TypeError, ValueError):
                    result[row["key"]] = row["value"]
            return result

        return await self._run(op)
