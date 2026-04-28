from __future__ import annotations

import asyncio
import logging
from typing import Any

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

from bot.config import Config, load_config
from bot.handlers import setup_routers
from bot.middlewares import ErrorHandlingMiddleware
from bot.utils.channel_check import configure_channel_check
from bot.utils.db import Database


def _configure_logging(config: Config) -> None:
    logging.basicConfig(
        level=getattr(logging, config.log_level, logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


async def _create_runtime(config: Config) -> tuple[Bot, Dispatcher, Database]:
    db = Database(config.database_path)
    await db.connect()
    await db.init_schema()
    await db.ensure_superadmins(config.superadmin_ids)
    configure_channel_check(db)

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.update.outer_middleware(ErrorHandlingMiddleware(config.superadmin_ids))
    for router in setup_routers():
        dispatcher.include_router(router)

    dispatcher.startup.register(_on_startup)
    dispatcher.shutdown.register(_on_shutdown)

    return bot, dispatcher, db


async def _on_startup(bot: Bot, config: Config, **_: Any) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Botni ishga tushirish"),
            BotCommand(command="help", description="Yordam"),
            BotCommand(command="admin", description="Admin panel"),
            BotCommand(command="leads", description="Lead panel"),
            BotCommand(command="admins", description="Adminlar ro'yxati"),
        ]
    )
    if config.webhook_enabled:
        try:
            await bot.set_webhook(
                url=config.webhook_url,
                secret_token=config.webhook_secret or None,
                ip_address=config.webhook_ip_address or None,
                drop_pending_updates=True,
            )
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Webhook registration failed for %s: %s",
                config.webhook_url,
                exc,
            )
    else:
        await bot.delete_webhook(drop_pending_updates=True)


async def _on_shutdown(bot: Bot, db: Database, config: Config, **_: Any) -> None:
    if not config.webhook_enabled:
        await bot.session.close()
    await db.close()


async def _run_polling(bot: Bot, dispatcher: Dispatcher, db: Database, config: Config) -> None:
    await dispatcher.start_polling(
        bot,
        db=db,
        config=config,
        close_bot_session=False,
    )


async def _run_webhook(bot: Bot, dispatcher: Dispatcher, db: Database, config: Config) -> None:
    app = web.Application()
    SimpleRequestHandler(
        dispatcher=dispatcher,
        bot=bot,
        secret_token=config.webhook_secret or None,
        db=db,
        config=config,
    ).register(app, path=config.webhook_path)
    setup_application(app, dispatcher, bot=bot, db=db, config=config)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host=config.webhook_host, port=config.webhook_port)
    await site.start()

    logging.getLogger(__name__).info(
        "Webhook server listening on http://%s:%s%s",
        config.webhook_host,
        config.webhook_port,
        config.webhook_path,
    )

    try:
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()


async def main() -> None:
    config = load_config()
    _configure_logging(config)
    bot, dispatcher, db = await _create_runtime(config)
    if config.webhook_enabled:
        await _run_webhook(bot, dispatcher, db, config)
        return
    await _run_polling(bot, dispatcher, db, config)


if __name__ == "__main__":
    asyncio.run(main())
