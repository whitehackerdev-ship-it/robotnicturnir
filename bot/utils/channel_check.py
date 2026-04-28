from __future__ import annotations

from typing import Any

from aiogram import Bot
from aiogram.enums import ChatMemberStatus
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError

from bot.utils.db import Database

_db: Database | None = None

try:
    from aiogram.exceptions import ChatMemberNotFound
except ImportError:  # pragma: no cover - compatibility across aiogram builds
    ChatMemberNotFound = None


def configure_channel_check(db: Database) -> None:
    global _db
    _db = db


def _join_url(channel: dict[str, Any]) -> str | None:
    if channel.get("invite_link"):
        return str(channel["invite_link"])
    if channel.get("username"):
        return f"https://t.me/{channel['username']}"
    return None


def _channel_error_info(exc: Exception) -> tuple[str, str]:
    description = str(exc).lower()
    if isinstance(exc, TelegramForbiddenError):
        if "member list is inaccessible" in description:
            return "bot_not_admin", "Bot admin emas, a'zolikni tekshira olmaydi"
        if "bot is not a member" in description:
            return "bot_not_member", "Bot kanalga qo'shilmagan"
        return "forbidden", "Kanalga kirish cheklangan"
    if isinstance(exc, TelegramBadRequest):
        if "chat not found" in description:
            return "channel_not_found", "Kanal topilmadi"
        if "bot is not a member" in description:
            return "bot_not_member", "Bot kanalga qo'shilmagan"
        if "member list is inaccessible" in description:
            return "bot_not_admin", "Bot admin emas, a'zolikni tekshira olmaydi"
        if "chatmembernotfound" in description:
            return "user_not_member", "Foydalanuvchi hali a'zo emas"
        return "bad_request", "Telegram API xatosi"
    return "api_error", "Telegram API xatosi"


async def check_user_channels(bot: Bot, user_id: int) -> tuple[bool, list[dict[str, Any]]]:
    if _db is None:
        raise RuntimeError("Channel check database is not configured")

    channels = await _db.list_required_channels()
    missing_channels: list[dict[str, Any]] = []
    allowed_statuses = {
        ChatMemberStatus.MEMBER,
        ChatMemberStatus.ADMINISTRATOR,
        ChatMemberStatus.CREATOR,
    }

    for channel in channels:
        try:
            member = await bot.get_chat_member(chat_id=channel["chat_id"], user_id=user_id)
            if member.status not in allowed_statuses:
                channel = dict(channel)
                channel["join_url"] = _join_url(channel)
                missing_channels.append(channel)
        except Exception as exc:
            if ChatMemberNotFound is not None and isinstance(exc, ChatMemberNotFound):
                channel = dict(channel)
                channel["join_url"] = _join_url(channel)
                channel["error_type"] = "user_not_member"
                channel["error_message"] = "Foydalanuvchi hali a'zo emas"
                missing_channels.append(channel)
                continue

            if isinstance(exc, (TelegramForbiddenError, TelegramBadRequest, TelegramAPIError)):
                channel = dict(channel)
                channel["join_url"] = _join_url(channel)
                error_type, error_message = _channel_error_info(exc)
                channel["error_type"] = error_type
                channel["error_message"] = error_message
                missing_channels.append(channel)
                continue

            raise

    return not missing_channels, missing_channels


async def get_channel_check_result(*, bot: Bot, db: Database, user_id: int) -> dict[str, Any]:
    configure_channel_check(db)
    is_subscribed, missing_channels = await check_user_channels(bot, user_id)
    return {
        "is_subscribed": is_subscribed,
        "missing_channels": missing_channels,
        "required_channels": await db.list_required_channels(),
    }
