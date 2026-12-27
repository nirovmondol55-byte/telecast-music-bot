# Copyright (C) @itsSmartDev

from telecast.core.config import Config
from telecast.db import db


def is_owner(user_id) -> bool:
    """True when user_id is the configured bot owner."""
    return bool(user_id) and int(user_id) == Config.BOT_OWNER_ID


async def is_panel_admin(user_id) -> bool:
    """True for the bot owner and every admin added from the /admin panel."""
    if not user_id:
        return False
    if is_owner(user_id):
        return True
    return await db.is_bot_admin(user_id)
