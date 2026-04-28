from aiogram import Router

from bot.handlers.admin import get_admin_router
from bot.handlers.user import get_user_router


def setup_routers() -> list[Router]:
    return [get_admin_router(), get_user_router()]
