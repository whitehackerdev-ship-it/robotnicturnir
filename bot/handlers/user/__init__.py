from aiogram import Router

from bot.handlers.user.registration import router as registration_router
from bot.handlers.user.start import router as start_router
from bot.middlewares import RateLimitMiddleware
from bot.utils.rate_limit import InMemoryRateLimiter


def get_user_router() -> Router:
    router = Router(name="user")
    limiter = InMemoryRateLimiter(max_events=5, window_seconds=10)
    router.message.outer_middleware(RateLimitMiddleware(limiter))
    router.callback_query.outer_middleware(RateLimitMiddleware(limiter))
    router.include_routers(start_router, registration_router)
    return router
