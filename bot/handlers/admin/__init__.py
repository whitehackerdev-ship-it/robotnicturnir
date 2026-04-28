from aiogram import Router

from bot.handlers.admin.broadcast import router as broadcast_router
from bot.handlers.admin.channels import router as channels_router
from bot.handlers.admin.leads import router as leads_router
from bot.handlers.admin.panel import router as panel_router
from bot.handlers.admin.participants import router as participants_router


def get_admin_router() -> Router:
    router = Router(name="admin")
    router.include_routers(
        panel_router,
        channels_router,
        participants_router,
        broadcast_router,
        leads_router,
    )
    return router

