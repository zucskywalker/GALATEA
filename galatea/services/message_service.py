from __future__ import annotations

from datetime import datetime, timezone

from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from galatea.database.models import Chat, ChatMember, MessageEvent, User


async def record_group_message(session: AsyncSession, message: Message) -> None:
    """Persist message metadata for statistics without retaining its text."""
    sender = message.from_user
    is_anonymous_sender = message.sender_chat is not None
    if (sender is None or sender.is_bot) and not is_anonymous_sender:
        return

    chat = await session.scalar(select(Chat).where(Chat.telegram_id == message.chat.id))
    if chat is None:
        chat = Chat(
            telegram_id=message.chat.id,
            title=message.chat.title or "",
            chat_type=getattr(message.chat.type, "value", str(message.chat.type)),
        )
        session.add(chat)
        await session.flush()
    else:
        chat.title = message.chat.title or chat.title
        chat.chat_type = getattr(message.chat.type, "value", str(message.chat.type))
        chat.is_active = True

    user = None
    if sender is not None and not sender.is_bot and not is_anonymous_sender:
        user = await session.scalar(select(User).where(User.telegram_id == sender.id))
        if user is None:
            user = User(
                telegram_id=sender.id,
                username=sender.username,
                first_name=sender.first_name or "",
                last_name=sender.last_name,
                is_bot=False,
            )
            session.add(user)
            await session.flush()
        else:
            user.username = sender.username
            user.first_name = sender.first_name or ""
            user.last_name = sender.last_name

        membership = await session.scalar(
            select(ChatMember).where(ChatMember.chat_id == chat.id, ChatMember.user_id == user.id)
        )
        if membership is None:
            session.add(ChatMember(chat_id=chat.id, user_id=user.id))
        else:
            membership.last_seen_at = datetime.now(timezone.utc)
            membership.is_active = True

    existing_event = await session.scalar(
        select(MessageEvent.id).where(
            MessageEvent.chat_id == chat.id,
            MessageEvent.telegram_message_id == message.message_id,
        )
    )
    if existing_event is None:
        message_date = message.date
        if message_date.tzinfo is None:
            message_date = message_date.replace(tzinfo=timezone.utc)
        else:
            message_date = message_date.astimezone(timezone.utc)

        session.add(
            MessageEvent(
                chat_id=chat.id,
                user_id=user.id if user is not None else None,
                telegram_message_id=message.message_id,
                thread_id=message.message_thread_id,
                message_type=getattr(message.content_type, "value", str(message.content_type)),
                sent_at=int(message_date.timestamp()),
            )
        )

    await session.commit()
