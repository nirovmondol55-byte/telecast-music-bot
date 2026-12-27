# Copyright (C) @itsSmartDev

from .connection import SQLiteDatabase
from .chat_settings import ChatSettingsMixin
from .queues import QueuesMixin
from .playlists import PlaylistsMixin
from .vc_admins import VCAdminsMixin
from .broadcast import BroadcastMixin
from .history import HistoryMixin
from .audio_cache import AudioCacheMixin
from .bot_settings import BotSettingsMixin
from .bot_admins import BotAdminsMixin


class Database(
    SQLiteDatabase,
    ChatSettingsMixin,
    QueuesMixin,
    PlaylistsMixin,
    VCAdminsMixin,
    BroadcastMixin,
    HistoryMixin,
    AudioCacheMixin,
    BotSettingsMixin,
    BotAdminsMixin,
):
    pass


db = Database()
