from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher

from galatea.config import get_settings
from galatea.database.session import create_session_factory
from galatea.middlewares.group_message_tracker import GroupMessageTrackerMiddleware
from galatea.routers.group_admin import router as group_admin_router
from galatea.routers.group_rp import router as group_rp_router
from galatea.routers.group_stats import router as group_stats_router
from galatea.routers.private import router as private_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("galatea")


async def main() -> None:
    settings = get_settings()
    engine, session_factory = create_session_factory(settings.database_url)

    dispatcher = Dispatcher()
    dispatcher.message.outer_middleware(GroupMessageTrackerMiddleware())
    dispatcher.include_router(private_router)
    dispatcher.include_router(group_stats_router)
    dispatcher.include_router(group_admin_router)
    dispatcher.include_router(group_rp_router)

    try:
        async with Bot(token=settings.bot_token) as bot:
            bot_info = await bot.get_me()
            logger.info("Galatea запускается. База данных: %s", settings.database_url)
            logger.info("RP Engine: локальный шаблонный провайдер; username=@%s", bot_info.username)
            await dispatcher.start_polling(
                bot,
                session_factory=session_factory,
                bot_username=bot_info.username or "",
                bot_id=bot_info.id,
            )
    finally:
        await engine.dispose()
        logger.info("Galatea остановлена.")


if __name__ == "__main__":
    asyncio.run(main())
