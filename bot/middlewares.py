from __future__ import annotations

import logging
import traceback
from datetime import datetime
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware, Bot
from aiogram.types import TelegramObject

from bot.utils.rate_limit import InMemoryRateLimiter


class RateLimitMiddleware(BaseMiddleware):
    def __init__(self, limiter: InMemoryRateLimiter) -> None:
        self.limiter = limiter

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = getattr(event, "from_user", None)
        if user and not self.limiter.allow(user.id):
            return None
        return await handler(event, data)


class ErrorHandlingMiddleware(BaseMiddleware):
    def __init__(self, superadmin_ids: set[int]) -> None:
        self.superadmin_ids = superadmin_ids
        self.logger = logging.getLogger(__name__)

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except Exception as exc:
            self.logger.error("Unhandled bot error\n%s", traceback.format_exc())
            bot: Bot | None = data.get("bot")
            user = getattr(event, "from_user", None)
            user_id = user.id if user else "unknown"
            text = (
                "⚠️ Bot xatosi\n\n"
                f"Foydalanuvchi: {user_id}\n"
                f"Xato: {type(exc).__name__}\n"
                f"Vaqt: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"
            )
            if bot:
                for admin_id in self.superadmin_ids:
                    try:
                        await bot.send_message(admin_id, text)
                    except Exception:
                        self.logger.exception("Failed to notify superadmin %s", admin_id)
            return None
