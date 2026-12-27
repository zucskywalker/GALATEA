from __future__ import annotations

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from galatea.database.models import Chat, MessageEvent, User


async def get_chat_statistics(
    session: AsyncSession,
    telegram_chat_id: int,
    since_timestamp: int,
    top_limit: int = 5,
) -> tuple[int, list[tuple[str, str | None, int]]]:
    """Return total messages and a top-user list for one chat and time range."""
    chat_id = await session.scalar(select(Chat.id).where(Chat.telegram_id == telegram_chat_id))
    if chat_id is None:
        return 0, []

    total = await session.scalar(
        select(func.count(MessageEvent.id)).where(
            MessageEvent.chat_id == chat_id,
            MessageEvent.sent_at >= since_timestamp,
        )
    )

    result = await session.execute(
        select(
            User.first_name,
            User.username,
            func.count(MessageEvent.id).label("message_count"),
        )
        .join(User, User.id == MessageEvent.user_id)
        .where(
            MessageEvent.chat_id == chat_id,
            MessageEvent.sent_at >= since_timestamp,
        )
        .group_by(User.id, User.first_name, User.username)
        .order_by(desc("message_count"))
        .limit(top_limit)
    )

    top_users = [
        (first_name, username, int(message_count))
        for first_name, username, message_count in result.all()
    ]
    return int(total or 0), top_users
