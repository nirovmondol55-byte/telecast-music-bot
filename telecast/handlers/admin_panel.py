# Copyright (C) @itsSmartDev

import html
import json
import os
import re
import sys
import time
from urllib.parse import urlparse

from pyrogram import Client, StopPropagation, filters
from pyrogram.enums import ParseMode
from pyrogram.types import CallbackQuery, Message

from telecast.core.config import Config
from telecast.core.logging import logger
from telecast.db import db
from telecast.handlers.broadcast import broadcast_message
from telecast.ui.keyboards import keyboards
from telecast.utils.bot_admins import is_owner, is_panel_admin
from telecast.utils.monitor import monitor_logger

# user_id -> {"action": str, "expires": float}
_pending_inputs = {}
PENDING_TIMEOUT = 15 * 60


def _esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=False)


def _set_pending(user_id: int, action: str):
    _pending_inputs[int(user_id)] = {
        "action": action,
        "expires": time.time() + PENDING_TIMEOUT,
    }


def _clear_pending(user_id: int):
    _pending_inputs.pop(int(user_id), None)


def _get_pending(user_id: int):
    item = _pending_inputs.get(int(user_id))
    if not item:
        return None
    if item["expires"] < time.time():
        _pending_inputs.pop(int(user_id), None)
        return None
    return item


# ---------------------------------------------------------------------------
# Settings helpers
# ---------------------------------------------------------------------------

async def get_log_chat_id() -> int:
    value = await db.get_bot_setting("log_chat_id", Config.LOG_CHAT_ID)
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


async def get_support_url() -> str:
    value = await db.get_bot_setting("support_url")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return Config.DEFAULT_SUPPORT_URL


def apply_log_chat_id(chat_id):
    monitor_logger.log_chat_id = int(chat_id or 0)


def apply_support_url(url):
    keyboards.set_support_url(url)


async def load_runtime_settings():
    """Load persisted global settings into the in-memory runtime helpers."""
    apply_log_chat_id(await get_log_chat_id())
    apply_support_url(await get_support_url())


def read_log_tail(max_lines: int = 50, max_chars: int = 3500) -> str:
    log_path = os.path.join(Config.LOGS_DIR, "bot.log")
    try:
        with open(log_path, "r", errors="replace") as f:
            lines = f.readlines()
    except Exception:
        return "❌ লগ ফাইল পড়া যায়নি।"
    if not lines:
        return "📄 লগ ফাইল খালি।"
    return "".join(lines[-max_lines:])[:max_chars]


# ---------------------------------------------------------------------------
# Screen texts
# ---------------------------------------------------------------------------

async def _panel_home_text() -> str:
    admins = await db.get_bot_admins()
    log_chat_id = await get_log_chat_id()
    support_url = await get_support_url()
    total_users = len(await db.get_all_broadcast_users())
    total_groups = len(await db.get_all_broadcast_groups())
    total_songs = await db.get_total_songs_played()
    log_text = f"<code>{log_chat_id}</code>" if log_chat_id else "❌ সেট করা নেই"

    return "\n".join([
        "🛡️ <b>বট অ্যাডমিন প্যানেল</b>",
        "",
        f"👑 <b>ওনার ID:</b> <code>{Config.BOT_OWNER_ID}</code>",
        f"👥 <b>বট অ্যাডমিন:</b> {len(admins)} জন",
        f"📝 <b>লগ গ্রুপ:</b> {log_text}",
        f"🔗 <b>সাপোর্ট লিংক:</b> <code>{_esc(support_url)}</code>",
        "",
        f"📊 <b>ইউজার:</b> {total_users} | <b>গ্রুপ:</b> {total_groups} | <b>গান:</b> {total_songs}",
        "",
        "নিচের বাটন থেকে কাজ বেছে নাও।",
    ])


async def _log_screen_text(note: str = None) -> str:
    current = await get_log_chat_id()
    current_line = f"<code>{current}</code>" if current else "❌ সেট করা নেই"
    parts = ["📝 <b>লগ গ্রুপ সেটআপ</b>", ""]
    if note:
        parts += [note, ""]
    parts += [
        f"<b>বর্তমান লগ গ্রুপ:</b> {current_line}",
        "",
        "লগ গ্রুপ সেট করতে:",
        "• নিচের বাটনে চেপে <b>এই চ্যাটকেই</b> লগ গ্রুপ বানাও, অথবা",
        "• গ্রুপের ID পাঠাও (যেমন <code>-1001234567890</code>), অথবা",
        "• <code>@groupusername</code> বা <code>https://t.me/...</code> লিংক পাঠাও, অথবা",
        "• লগ গ্রুপের কোনো মেসেজ এখানে ফরোয়ার্ড করো।",
    ]
    return "\n".join(parts)


async def _admins_screen_text(note: str = None) -> str:
    admins = await db.get_bot_admins()
    parts = ["👥 <b>বট অ্যাডমিন ম্যানেজ</b>", ""]
    if note:
        parts += [note, ""]
    parts.append(f"👑 <b>ওনার:</b> <code>{Config.BOT_OWNER_ID}</code> (সবসময় অ্যাডমিন)")
    if admins:
        parts.append(f"\n👥 <b>অতিরিক্ত অ্যাডমিন ({len(admins)} জন):</b>")
        for idx, admin in enumerate(admins, 1):
            parts.append(f"{idx}. {_esc(admin.get('user_name'))} — <code>{admin.get('user_id')}</code>")
        parts.append("\nকাউকে বাদ দিতে নিচের বাটনে চাপো।")
    else:
        parts.append("\nএখনো কোনো অতিরিক্ত অ্যাডমিন যোগ করা হয়নি।")
    return "\n".join(parts)


async def _support_screen_text(note: str = None) -> str:
    url = await get_support_url()
    parts = ["🔗 <b>সাপোর্ট লিংক সেটআপ</b>", ""]
    if note:
        parts += [note, ""]
    parts += [
        f"<b>বর্তমান লিংক:</b> <code>{_esc(url)}</code>",
        "",
        "নতুন লিংক পাঠাও (<code>http://</code>, <code>https://</code> বা <code>tg://</code> দিয়ে শুরু হতে হবে)।",
        "শুরু মেনুর <b>Support</b> বাটন এবং ভবিষ্যতের সব Support বাটন এই লিংকেই নেবে।",
    ]
    return "\n".join(parts)


async def _status_screen_text(player=None) -> str:
    total_users = len(await db.get_all_broadcast_users())
    total_groups = len(await db.get_all_broadcast_groups())
    total_songs = await db.get_total_songs_played()
    log_chat_id = await get_log_chat_id()
    support_url = await get_support_url()
    admins = await db.get_bot_admins()

    lines = [
        "📊 <b>বট স্ট্যাটাস</b>",
        "",
        f"👤 <b>মোট ইউজার:</b> {total_users}",
        f"👥 <b>মোট গ্রুপ:</b> {total_groups}",
        f"🎵 <b>মোট বাজানো গান:</b> {total_songs}",
        f"👥 <b>বট অ্যাডমিন:</b> {len(admins)} জন",
        f"📝 <b>লগ গ্রুপ:</b> {f'<code>{log_chat_id}</code>' if log_chat_id else '❌ সেট করা নেই'}",
        f"🔗 <b>সাপোর্ট লিংক:</b> <code>{_esc(support_url)}</code>",
    ]

    if player is not None and getattr(player, "tgcalls", None):
        try:
            active_vcs = sum(
                1 for chat_id in player.tgcalls.streams.keys()
                if player.tgcalls.streams[chat_id].get("playing", False)
            )
            lines.append(f"🔊 <b>অ্যাক্টিভ ভয়েস চ্যাট:</b> {active_vcs}")
        except Exception as e:
            logger.warning(f"Could not read active voice chats: {e}")
        try:
            ping = await player.tgcalls.get_ping()
            if ping is not None:
                lines.append(f"🛰 <b>ভয়েস ইঞ্জিন পিং:</b> {ping:.1f} ms")
        except Exception as e:
            logger.warning(f"Could not read voice-engine ping: {e}")
        try:
            cpu = await player.tgcalls.get_cpu_usage()
            if cpu is not None:
                lines.append(f"🖥 <b>CPU:</b> {cpu:.1f}%")
        except Exception as e:
            logger.warning(f"Could not read voice-engine CPU: {e}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Editing / sending helpers
# ---------------------------------------------------------------------------

async def _edit_panel(message: Message, text: str, markup):
    try:
        await message.edit_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
    except Exception as e:
        if "MESSAGE_NOT_MODIFIED" in str(e):
            return
        logger.warning(f"Admin panel edit failed in {message.chat.id}: {e}")
        try:
            await message.delete()
        except Exception:
            pass
        try:
            await message._client.send_message(
                message.chat.id, text, reply_markup=markup, parse_mode=ParseMode.HTML
            )
        except Exception as send_err:
            logger.error(f"Admin panel resend failed: {send_err}")


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

async def admin_command(client: Client, message: Message):
    if not message.from_user:
        return
    if not await is_panel_admin(message.from_user.id):
        await message.reply_text("❌ এই কমান্ড শুধু বট ওনার ও অ্যাডমিনদের জন্য।")
        return

    _clear_pending(message.from_user.id)
    text = await _panel_home_text()
    markup = keyboards.admin_panel_menu(is_owner(message.from_user.id))
    await message.reply_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)


async def cancel_command(client: Client, message: Message):
    if not message.from_user:
        return
    if _pending_inputs.pop(int(message.from_user.id), None) is not None:
        await message.reply_text("❌ পেন্ডিং কাজ বাতিল করা হয়েছে।")


# ---------------------------------------------------------------------------
# Setting actions
# ---------------------------------------------------------------------------

async def _set_log_chat(client: Client, ref, actor_id: int):
    try:
        chat = await client.get_chat(ref)
    except Exception as e:
        logger.warning(f"Log group lookup failed for {ref!r}: {e}")
        return False, "❌ চ্যাট খুঁজে পাওয়া যায়নি। বটকে ওই গ্রুপে অ্যাড করে ID/লিংক আবার পাঠাও।"

    target_id = int(chat.id)
    title = (
        getattr(chat, "title", None)
        or (f"@{chat.username}" if getattr(chat, "username", None) else str(target_id))
    )

    try:
        await client.send_message(target_id, "✅ এই চ্যাটটি এখন লগ গ্রুপ হিসেবে সেট করা হয়েছে।")
    except Exception as e:
        logger.warning(f"Log group test message failed for {target_id}: {e}")
        return (
            False,
            f"❌ <code>{target_id}</code> চ্যাটে মেসেজ পাঠানো যাচ্ছে না। "
            "বটকে ওই গ্রুপে অ্যাডমিন বানিয়ে আবার চেষ্টা করো।",
        )

    await db.set_bot_setting("log_chat_id", target_id)
    apply_log_chat_id(target_id)
    logger.info(f"Log group set to {target_id} by {actor_id}")
    return True, f"✅ লগ গ্রুপ সেট হয়েছে: <b>{_esc(title)}</b> (<code>{target_id}</code>)"


def _valid_support_url(url: str) -> bool:
    if not url or len(url) > 2048 or any(ch.isspace() for ch in url):
        return False
    try:
        parsed = urlparse(url)
    except Exception:
        return False
    if parsed.scheme not in ("http", "https", "tg"):
        return False
    if parsed.scheme in ("http", "https"):
        return bool(parsed.netloc)
    return bool(parsed.netloc or parsed.path)


def _extract_chat_ref(message: Message, text: str):
    fwd = getattr(message, "forward_from_chat", None)
    if fwd is not None and getattr(fwd, "id", None):
        return fwd.id

    origin = getattr(message, "forward_origin", None)
    if origin is not None:
        chat = getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)
        if chat is not None and getattr(chat, "id", None):
            return chat.id

    if not text:
        return None
    t = text.strip()
    if re.fullmatch(r"-?\d+", t):
        return int(t)
    if t.startswith("@") and len(t) > 1:
        return t
    m = re.match(r"^(?:https?://)?t\.me/c/(\d+)(?:/\d+)?/?$", t)
    if m:
        return int("-100" + m.group(1))
    m = re.match(r"^(?:https?://)?t\.me/([A-Za-z0-9_]{3,})(?:/\d+)?/?$", t)
    if m:
        return "@" + m.group(1)
    return None


def _extract_user_ref(message: Message, text: str):
    if message.reply_to_message and getattr(message.reply_to_message, "from_user", None):
        return message.reply_to_message.from_user.id

    fwd = getattr(message, "forward_from", None)
    if fwd is not None and getattr(fwd, "id", None):
        return fwd.id

    origin = getattr(message, "forward_origin", None)
    if origin is not None:
        sender = getattr(origin, "sender_user", None) or getattr(origin, "user", None)
        if sender is not None and getattr(sender, "id", None):
            return sender.id

    if not text:
        return None
    t = text.strip()
    if re.fullmatch(r"\d+", t):
        return int(t)
    if t.startswith("@") and len(t) > 1:
        return t
    m = re.match(r"^(?:https?://)?t\.me/([A-Za-z0-9_]{3,})/?$", t)
    if m:
        return "@" + m.group(1)
    return None


# ---------------------------------------------------------------------------
# Pending text input handler (runs before normal handlers)
# ---------------------------------------------------------------------------

async def _handle_log_group_input(client: Client, message: Message, text: str):
    ref = _extract_chat_ref(message, text)
    if ref is None:
        _set_pending(message.from_user.id, "log_group")
        await message.reply_text(
            "❌ চ্যাট চিনতে পারিনি। গ্রুপের ID (যেমন <code>-1001234567890</code>), "
            "<code>@username</code>, <code>https://t.me/...</code> লিংক পাঠাও, "
            "অথবা লগ গ্রুপের কোনো মেসেজ এখানে ফরোয়ার্ড করো।",
            parse_mode=ParseMode.HTML,
        )
        return

    ok, note = await _set_log_chat(client, ref, message.from_user.id)
    if not ok:
        _set_pending(message.from_user.id, "log_group")
    await message.reply_text(note, parse_mode=ParseMode.HTML)


async def _handle_add_admin_input(client: Client, message: Message, text: str):
    ref = _extract_user_ref(message, text)
    if ref is None:
        _set_pending(message.from_user.id, "add_admin")
        await message.reply_text(
            "❌ ইউজার চিনতে পারিনি। ইউজারের ID (যেমন <code>123456789</code>), "
            "<code>@username</code> পাঠাও, অথবা ওই ইউজারের মেসেজ ফরোয়ার্ড করো।",
            parse_mode=ParseMode.HTML,
        )
        return

    try:
        user = await client.get_users(ref)
    except Exception as e:
        logger.warning(f"Admin add lookup failed for {ref!r}: {e}")
        _set_pending(message.from_user.id, "add_admin")
        await message.reply_text("❌ ইউজার খুঁজে পাওয়া যায়নি। ID / @username আবার পাঠাও।")
        return

    if is_owner(user.id):
        await message.reply_text("ℹ️ ইনি তো বট ওনার — সবসময়ই অ্যাডমিন।")
        return
    if getattr(user, "is_bot", False):
        await message.reply_text("❌ বটকে অ্যাডমিন করা যায় না।")
        return

    name = " ".join(
        p for p in [(user.first_name or "").strip(), (user.last_name or "").strip()] if p
    ).strip()
    if not name:
        name = f"@{user.username}" if user.username else str(user.id)

    already = await db.is_bot_admin(user.id)
    await db.add_bot_admin(user.id, name)
    if already:
        await message.reply_text(
            f"ℹ️ <b>{_esc(name)}</b> (<code>{user.id}</code>) আগে থেকেই অ্যাডমিন।",
            parse_mode=ParseMode.HTML,
        )
    else:
        logger.info(f"New bot admin added: {name} ({user.id}) by {message.from_user.id}")
        await message.reply_text(
            f"✅ নতুন অ্যাডমিন যোগ হয়েছে: <b>{_esc(name)}</b> (<code>{user.id}</code>)\n"
            "এখন থেকে ও /admin দিয়ে প্যানেল খুলতে পারবে।",
            parse_mode=ParseMode.HTML,
        )


async def _handle_support_input(message: Message, text: str):
    url = text.strip()
    if not _valid_support_url(url):
        _set_pending(message.from_user.id, "support_url")
        await message.reply_text(
            "❌ লিংক সঠিক নয়। <code>http://</code>, <code>https://</code> বা <code>tg://</code> "
            "দিয়ে শুরু হওয়া সঠিক লিংক পাঠাও।",
            parse_mode=ParseMode.HTML,
        )
        return

    await db.set_bot_setting("support_url", url)
    apply_support_url(url)
    logger.info(f"Support URL updated by {message.from_user.id}: {url}")
    await message.reply_text(
        f"✅ সাপোর্ট লিংক সেট হয়েছে:\n<code>{_esc(url)}</code>",
        parse_mode=ParseMode.HTML,
    )


async def _handle_broadcast_input(client: Client, message: Message):
    status = await message.reply_text("📢 ব্রডকাস্ট শুরু হচ্ছে...")
    success, failed, total = await broadcast_message(client, message)
    try:
        await status.edit_text(
            "📢 <b>ব্রডকাস্ট সম্পন্ন</b>\n\n"
            f"✅ সফল: {success}\n"
            f"❌ ব্যর্থ: {failed}\n"
            f"📊 মোট: {total}",
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.warning(f"Broadcast status edit failed: {e}")


async def handle_pending_input(client: Client, message: Message):
    if not message.from_user:
        return
    user_id = message.from_user.id
    item = _pending_inputs.get(user_id)
    if not item:
        return
    if item["expires"] < time.time():
        _pending_inputs.pop(user_id, None)
        return

    text = (message.text or message.caption or "").strip()
    if text.startswith("/"):
        # Let the command handler deal with it; cancel the pending prompt.
        _pending_inputs.pop(user_id, None)
        return

    if not await is_panel_admin(user_id):
        _pending_inputs.pop(user_id, None)
        return

    action = item["action"]
    _pending_inputs.pop(user_id, None)
    try:
        if action == "log_group":
            await _handle_log_group_input(client, message, text)
        elif action == "add_admin":
            await _handle_add_admin_input(client, message, text)
        elif action == "support_url":
            await _handle_support_input(message, text)
        elif action == "broadcast":
            await _handle_broadcast_input(client, message)
        else:
            return
    except Exception as e:
        logger.error(f"Admin panel input failed ({action}): {e}")
        try:
            await message.reply_text("❌ কিছু ভুল হয়েছে। আবার চেষ্টা করো।")
        except Exception:
            pass
    raise StopPropagation


def register_admin_panel_handlers(app: Client):
    all_messages = filters.create(lambda _, __, ___: True)
    app.on_message(all_messages, group=-1)(handle_pending_input)


# ---------------------------------------------------------------------------
# Callback handler (/admin panel buttons)
# ---------------------------------------------------------------------------

async def _answer(callback_query: CallbackQuery, text: str = None, alert: bool = False):
    try:
        if text is None:
            await callback_query.answer()
        else:
            await callback_query.answer(text, show_alert=alert)
    except Exception:
        pass


async def handle_admin_callback(client: Client, callback_query: CallbackQuery, player=None):
    data = callback_query.data or ""
    user = callback_query.from_user
    user_id = user.id
    message = callback_query.message

    if not await is_panel_admin(user_id):
        await _answer(callback_query, "❌ শুধু বট ওনার ও অ্যাডমিনদের জন্য।", alert=True)
        return

    owner = is_owner(user_id)

    if data == "apanel_close":
        _clear_pending(user_id)
        await _answer(callback_query)
        try:
            await message.delete()
        except Exception:
            pass
        return

    if data in ("apanel_home", "apanel_cancel"):
        _clear_pending(user_id)
        await _edit_panel(
            message,
            await _panel_home_text(),
            keyboards.admin_panel_menu(owner),
        )
        await _answer(callback_query, "বাতিল করা হয়েছে" if data == "apanel_cancel" else None)
        return

    # ------------------------------------------------------------------ log
    if data == "apanel_log":
        _set_pending(user_id, "log_group")
        has_log = bool(await get_log_chat_id())
        await _edit_panel(message, await _log_screen_text(), keyboards.admin_log_menu(has_log))
        await _answer(callback_query)
        return

    if data == "apanel_log_here":
        _clear_pending(user_id)
        ok, note = await _set_log_chat(client, message.chat.id, user_id)
        await _edit_panel(
            message,
            await _log_screen_text(note),
            keyboards.admin_log_menu(bool(await get_log_chat_id())),
        )
        await _answer(callback_query, "✅ লগ গ্রুপ সেট হয়েছে" if ok else "❌ সেট করা যায়নি", alert=not ok)
        return

    if data == "apanel_log_clear":
        _clear_pending(user_id)
        await db.set_bot_setting("log_chat_id", 0)
        apply_log_chat_id(0)
        logger.info(f"Log group removed by {user_id}")
        await _edit_panel(
            message,
            await _log_screen_text("🗑️ লগ গ্রুপ রিমুভ করা হয়েছে।"),
            keyboards.admin_log_menu(False),
        )
        await _answer(callback_query, "🗑️ লগ গ্রুপ রিমুভ হয়েছে")
        return

    # --------------------------------------------------------------- admins
    if data == "apanel_admins":
        _clear_pending(user_id)
        admins = await db.get_bot_admins()
        await _edit_panel(message, await _admins_screen_text(), keyboards.admin_manage_menu(admins))
        await _answer(callback_query)
        return

    if data == "apanel_admin_add":
        _set_pending(user_id, "add_admin")
        await _edit_panel(
            message,
            "👥 <b>নতুন অ্যাডমিন এড</b>\n\n"
            "ইউজারের <b>ID</b> (যেমন <code>123456789</code>), <b>@username</b> পাঠাও, "
            "অথবা ওই ইউজারের কোনো মেসেজ এখানে ফরোয়ার্ড করো।\n\n"
            "নতুন অ্যাডমিনও <code>/admin</code> প্যানেল ব্যবহার করতে পারবে।",
            keyboards.admin_pending_menu("apanel_admins"),
        )
        await _answer(callback_query)
        return

    if data.startswith("apanel_admin_del_"):
        target_raw = data[len("apanel_admin_del_"):]
        try:
            target_id = int(target_raw)
        except ValueError:
            await _answer(callback_query, "❌ ভুল ইউজার আইডি", alert=True)
            return
        if is_owner(target_id):
            await _answer(callback_query, "❌ ওনারকে বাদ দেওয়া যায় না", alert=True)
            return
        await db.remove_bot_admin(target_id)
        logger.info(f"Bot admin removed: {target_id} by {user_id}")
        admins = await db.get_bot_admins()
        await _edit_panel(
            message,
            await _admins_screen_text(f"🗑️ <code>{target_id}</code> অ্যাডমিন তালিকা থেকে বাদ দেওয়া হয়েছে।"),
            keyboards.admin_manage_menu(admins),
        )
        await _answer(callback_query, "🗑️ অ্যাডমিন বাদ দেওয়া হয়েছে")
        return

    # ------------------------------------------------------------ broadcast
    if data == "apanel_broadcast":
        _set_pending(user_id, "broadcast")
        await _edit_panel(
            message,
            "📢 <b>ব্রডকাস্ট</b>\n\n"
            "যে মেসেজটি সব ইউজার ও গ্রুপে পাঠাতে চাও সেটি এখন পাঠাও।\n"
            "টেক্সট, ছবি, ভিডিও, ডকুমেন্ট — যেকোনো কিছু পাঠাতে পারো "
            "(অথবা কোনো মেসেজে রিপ্লাই দিয়েও পাঠাতে পারো)।\n\n"
            "⚠️ পাঠানোর আগে একবার ভেবে নাও, এটি সবাইকে যাবে।",
            keyboards.admin_pending_menu("apanel_home"),
        )
        await _answer(callback_query)
        return

    # --------------------------------------------------------------- support
    if data == "apanel_support":
        _set_pending(user_id, "support_url")
        await _edit_panel(message, await _support_screen_text(), keyboards.admin_support_menu())
        await _answer(callback_query)
        return

    if data == "apanel_support_reset":
        await db.set_bot_setting("support_url", Config.DEFAULT_SUPPORT_URL)
        apply_support_url(Config.DEFAULT_SUPPORT_URL)
        _set_pending(user_id, "support_url")
        logger.info(f"Support URL reset to default by {user_id}")
        await _edit_panel(
            message,
            await _support_screen_text("♻️ ডিফল্ট লিংক রিসেট হয়েছে। চাইলে নতুন লিংক পাঠাতে পারো।"),
            keyboards.admin_support_menu(),
        )
        await _answer(callback_query, "♻️ ডিফল্ট লিংক রিসেট হয়েছে")
        return

    # ---------------------------------------------------------------- status
    if data == "apanel_status":
        _clear_pending(user_id)
        await _edit_panel(
            message,
            await _status_screen_text(player),
            keyboards.admin_back_menu("apanel_home"),
        )
        await _answer(callback_query)
        return

    # ------------------------------------------------------------------ logs
    if data == "apanel_logs":
        _clear_pending(user_id)
        await _edit_panel(
            message,
            "📄 <b>বট লগ</b>\n\nনিচের বাটন থেকে বেছে নাও:",
            keyboards.admin_logs_menu(),
        )
        await _answer(callback_query)
        return

    if data == "apanel_log_display":
        tail = read_log_tail()
        text = f"📄 <b>বট লগ (শেষ অংশ)</b>\n\n<pre>{_esc(tail)}</pre>"
        await _edit_panel(message, text, keyboards.admin_back_menu("apanel_logs"))
        await _answer(callback_query)
        return

    if data == "apanel_log_clearfile":
        log_path = os.path.join(Config.LOGS_DIR, "bot.log")
        try:
            with open(log_path, "w"):
                pass
            logger.info(f"Logs cleared by {user_id}")
            await _answer(callback_query, "🧹 লগ ক্লিয়ার হয়েছে")
        except Exception as e:
            logger.error(f"Log clear error: {e}")
            await _answer(callback_query, "❌ লগ ক্লিয়ার করা যায়নি", alert=True)
        return

    # --------------------------------------------------------------- restart
    if data == "apanel_restart":
        if not owner:
            await _answer(callback_query, "❌ শুধু বট ওনার রিস্টার্ট করতে পারবে।", alert=True)
            return
        _clear_pending(user_id)
        await _edit_panel(
            message,
            "♻️ <b>বট রিস্টার্ট</b>\n\nতুমি কি সত্যিই বট রিস্টার্ট করতে চাও?\n"
            "রিস্টার্টের সময় চলমান গান/ভয়েস চ্যাট বন্ধ হয়ে যাবে।",
            keyboards.admin_restart_menu(),
        )
        await _answer(callback_query)
        return

    if data == "apanel_restart_yes":
        if not owner:
            await _answer(callback_query, "❌ শুধু বট ওনার রিস্টার্ট করতে পারবে।", alert=True)
            return
        await _answer(callback_query, "♻️ রিস্টার্ট হচ্ছে...")
        logger.info(f"Bot restart initiated by owner (ID: {user_id})")
        try:
            await message.edit_text(
                "✅ <b>বট রিস্টার্ট হচ্ছে, একটু অপেক্ষা করো...</b>",
                parse_mode=ParseMode.HTML,
            )
            with open(".restart_info.json", "w") as f:
                json.dump({"chat_id": message.chat.id, "message_id": message.id}, f)
            import bot as bot_module
            if hasattr(bot_module, "music_bot") and bot_module.music_bot:
                await bot_module.music_bot.stop()
            os.execv(sys.executable, [sys.executable] + sys.argv)
        except Exception as e:
            logger.error(f"Error during restart: {e}")
            try:
                await message.edit_text(f"❌ রিস্টার্ট ব্যর্থ: {_esc(e)}", parse_mode=ParseMode.HTML)
            except Exception:
                pass
        return

    await _answer(callback_query)
