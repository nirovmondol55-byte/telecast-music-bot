# Copyright (C) @itsSmartDev

from pyrogram import Client, filters

from .player import (
    play_command,
    pause_command,
    resume_command,
    skip_command,
    stop_command,
    seek_command,
    rewind_command,
    mute_command,
    unmute_command,
)
from .queue import clearplaylist_command, playlist_command
from .settings import settings_command, vcadmin_command, vcunadmin_command
from .rankings import rank_command, ranking_command, show_rankings
from .admin import start_command, help_command, restart_command, status_command, logs_command
from telecast.handlers.admin_panel import admin_command, cancel_command


def register_commands(app: Client, player):
    async def play_wrapper(c, m):
        await play_command(c, m, player, None)

    async def pause_wrapper(c, m):
        await pause_command(c, m, player)

    async def resume_wrapper(c, m):
        await resume_command(c, m, player)

    async def skip_wrapper(c, m):
        await skip_command(c, m, player)

    async def stop_wrapper(c, m):
        await stop_command(c, m, player)

    async def seek_wrapper(c, m):
        await seek_command(c, m, player)

    async def rewind_wrapper(c, m):
        await rewind_command(c, m, player)

    async def mute_wrapper(c, m):
        await mute_command(c, m, player)

    async def unmute_wrapper(c, m):
        await unmute_command(c, m, player)

    async def playlist_wrapper(c, m):
        await playlist_command(c, m, player)

    async def status_wrapper(c, m):
        await status_command(c, m, player)

    prefixes = ["/", "."]

    # Register commands globally (private chats, groups/supergroups and channels).
    # No fixed GROUP_ID/CHANNEL_ID filter is used.
    command_filter = filters.command

    app.on_message(command_filter("start", prefixes))(start_command)
    app.on_message(command_filter("play", prefixes))(play_wrapper)
    app.on_message(command_filter("pause", prefixes))(pause_wrapper)
    app.on_message(command_filter("resume", prefixes))(resume_wrapper)
    app.on_message(command_filter("skip", prefixes))(skip_wrapper)
    app.on_message(command_filter("stop", prefixes))(stop_wrapper)
    app.on_message(command_filter("end", prefixes))(stop_wrapper)
    app.on_message(command_filter("seek", prefixes))(seek_wrapper)
    app.on_message(command_filter("rewind", prefixes))(rewind_wrapper)
    app.on_message(command_filter("vcmute", prefixes))(mute_wrapper)
    app.on_message(command_filter("vcunmute", prefixes))(unmute_wrapper)
    app.on_message(command_filter("clearplaylist", prefixes))(clearplaylist_command)
    app.on_message(command_filter("settings", prefixes))(settings_command)
    app.on_message(command_filter("playlist", prefixes))(playlist_wrapper)
    app.on_message(command_filter("vcadmin", prefixes))(vcadmin_command)
    app.on_message(command_filter("vcunadmin", prefixes))(vcunadmin_command)
    app.on_message(command_filter("help", prefixes))(help_command)
    app.on_message(command_filter("restart", prefixes))(restart_command)
    app.on_message(command_filter("logs", prefixes))(logs_command)
    app.on_message(command_filter("status", prefixes))(status_wrapper)
    app.on_message(command_filter("rank", prefixes))(rank_command)
    app.on_message(command_filter("ranking", prefixes))(ranking_command)
    app.on_message(command_filter("admin", prefixes))(admin_command)
    app.on_message(command_filter("cancel", prefixes))(cancel_command)
