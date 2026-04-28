from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import TelegramObject

from bot.config import Config
from bot.utils.db import Database


class IsAdmin(BaseFilter):
    async def __call__(self, event: TelegramObject, config: Config, db: Database | None = None) -> bool:
        user = getattr(event, "from_user", None)
        if not user:
            return False
        if user.id in config.superadmin_ids:
            return True
        if db is None:
            return False
        return await db.is_admin(user.id)


AdminFilter = IsAdmin


class IsSuperAdmin(BaseFilter):
    async def __call__(self, event: TelegramObject, config: Config) -> bool:
        user = getattr(event, "from_user", None)
        return bool(user and user.id in config.superadmin_ids)


class PrivateChatFilter(BaseFilter):
    async def __call__(self, event: TelegramObject) -> bool:
        chat = getattr(event, "chat", None)
        return bool(chat and chat.type == "private")
