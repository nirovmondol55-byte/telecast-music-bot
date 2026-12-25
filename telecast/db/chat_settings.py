# Copyright (C) @itsSmartDev

import json

DEFAULT_CHAT_SETTINGS = {
    "mode": "audio",
    "quality": "720p",
    "audio_quality": "high",
    "audio_effect": "none",
    "playback_speed": 1.0,
    "autoplay": False,
    "autoplay_permission": "everyone",
    "title_update": False,
    "preferred_source": "jiosaavn",
    "loop_mode": "off",
    "mention_requester": True,
    "vc_welcome": True,
}


class ChatSettingsMixin:
    async def get_chat_settings(self, chat_id):
        def op(conn):
            with conn:
                row = conn.execute(
                    "SELECT data FROM chat_settings WHERE chat_id = ?", (chat_id,)
                ).fetchone()
                settings = dict(DEFAULT_CHAT_SETTINGS)
                settings["chat_id"] = chat_id
                if row is None:
                    conn.execute(
                        "INSERT INTO chat_settings (chat_id, data) VALUES (?, ?)",
                        (chat_id, json.dumps(settings, ensure_ascii=False)),
                    )
                else:
                    try:
                        stored = json.loads(row["data"])
                        if isinstance(stored, dict):
                            settings.update(stored)
                    except (TypeError, ValueError):
                        pass
                    settings["chat_id"] = chat_id
                return settings

        return await self._run(op)

    async def update_chat_settings(self, chat_id, updates):
        def op(conn):
            with conn:
                row = conn.execute(
                    "SELECT data FROM chat_settings WHERE chat_id = ?", (chat_id,)
                ).fetchone()
                settings = dict(DEFAULT_CHAT_SETTINGS)
                if row is not None:
                    try:
                        stored = json.loads(row["data"])
                        if isinstance(stored, dict):
                            settings.update(stored)
                    except (TypeError, ValueError):
                        pass
                settings["chat_id"] = chat_id
                if updates:
                    settings.update(updates)
                conn.execute(
                    "INSERT INTO chat_settings (chat_id, data) VALUES (?, ?) "
                    "ON CONFLICT(chat_id) DO UPDATE SET data = excluded.data",
                    (chat_id, json.dumps(settings, ensure_ascii=False)),
                )

        await self._run(op)
