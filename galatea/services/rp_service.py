from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from galatea.database.models import Chat, RPTurn, User
from galatea.rp.providers.registry import create_provider
from galatea.services.group_management_service import ensure_chat



async def generate_rp_response(
    *,
    prompt: str,
    mode: str,
    scenario: str,
    persona: str,
    user_name: str,
    history: list[dict[str, str]] | None = None,
    provider_key: str = "local",
) -> str:
    """Use the selected RP provider without coupling it to Telegram handlers."""
    provider = create_provider(provider_key)
    return await provider.generate(
        prompt=prompt,
        mode=mode,
        scenario=scenario,
        persona=persona,
        user_name=user_name,
        history=history or [],
    )


async def get_recent_rp_context(
    session: AsyncSession,
    *,
    telegram_chat_id: int,
    thread_id: int | None,
    limit: int = 8,
) -> list[dict[str, str]]:
    """Return recent explicitly addressed RP turns for a single chat/thread."""
    chat_id = await session.scalar(select(Chat.id).where(Chat.telegram_id == telegram_chat_id))
    if chat_id is None:
        return []

    statement = (
        select(RPTurn.prompt_text, RPTurn.response_text)
        .where(RPTurn.chat_id == chat_id, RPTurn.thread_id == thread_id)
        .order_by(RPTurn.created_at.desc(), RPTurn.id.desc())
        .limit(max(1, min(limit, 20)))
    )
    result = await session.execute(statement)
    rows = result.all()
    return [
        {"user": prompt, "assistant": response}
        for prompt, response in reversed(rows)
    ]


async def save_rp_turn(
    session: AsyncSession,
    *,
    telegram_chat_id: int,
    chat_title: str,
    chat_type: str,
    telegram_user_id: int,
    username: str | None,
    first_name: str,
    last_name: str | None,
    trigger_message_id: int,
    response_message_id: int | None,
    thread_id: int | None,
    mode: str,
    scenario: str,
    prompt_text: str,
    response_text: str,
) -> None:
    """Persist only a direct RP interaction when the group enabled RP memory."""
    chat = await ensure_chat(session, telegram_chat_id, chat_title, chat_type)
    existing = await session.scalar(
        select(RPTurn.id).where(
            RPTurn.chat_id == chat.id,
            RPTurn.trigger_message_id == trigger_message_id,
        )
    )
    if existing is not None:
        return

    user = await session.scalar(select(User).where(User.telegram_id == telegram_user_id))
    if user is None:
        user = User(
            telegram_id=telegram_user_id,
            username=username,
            first_name=first_name or "",
            last_name=last_name,
            is_bot=False,
        )
        session.add(user)
        await session.flush()
    else:
        user.username = username
        user.first_name = first_name or user.first_name
        user.last_name = last_name
        user.updated_at = datetime.now(timezone.utc)

    session.add(
        RPTurn(
            chat_id=chat.id,
            user_id=user.id,
            trigger_message_id=trigger_message_id,
            response_message_id=response_message_id,
            thread_id=thread_id,
            mode=mode,
            scenario=scenario,
            prompt_text=prompt_text[:8000],
            response_text=response_text[:8000],
        )
    )
    await session.commit()


async def count_rp_turns(
    session: AsyncSession,
    *,
    telegram_chat_id: int,
    thread_id: int | None,
) -> int:
    chat_id = await session.scalar(select(Chat.id).where(Chat.telegram_id == telegram_chat_id))
    if chat_id is None:
        return 0
    count = await session.scalar(
        select(func.count(RPTurn.id)).where(
            RPTurn.chat_id == chat_id,
            RPTurn.thread_id == thread_id,
        )
    )
    return int(count or 0)
