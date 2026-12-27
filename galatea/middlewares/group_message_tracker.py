from __future__ import annotations

import logging
from typing import Any, Awaitable, Callable

from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.types import Message, TelegramObject
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from galatea.database.models import Chat
from galatea.services.message_service import record_group_message

logger = logging.getLogger(__name__)


class GroupMessageTrackerMiddleware(BaseMiddleware):
    """Record group messages before command handlers process them."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if (
            isinstance(event, Message)
            and event.chat.type in {"group", "supergroup"}
            and (
                event.sender_chat is not None
                or (event.from_user is not None and not event.from_user.is_bot)
            )
        ):
            session_factory: async_sessionmaker[AsyncSession] | None = data.get("session_factory")
            if session_factory is not None:
                try:
                    async with session_factory() as session:
                        chat = await session.scalar(
                            select(Chat).where(Chat.telegram_id == event.chat.id)
                        )
                        statistics_enabled = True
                        if chat is not None:
                            modules = (chat.settings or {}).get("modules", {})
                            statistics_enabled = modules.get("statistics", True) is not False
                        if statistics_enabled:
                            await record_group_message(session, event)
                except Exception:
                    # A statistics write failure should not make the bot stop answering.
                    logger.exception("Could not record a group message")

        return await handler(event, data)
