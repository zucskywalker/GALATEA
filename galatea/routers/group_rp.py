from __future__ import annotations

import logging
import re

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from galatea.services.group_management_service import get_group_settings
from galatea.services.rp_service import (
    count_rp_turns,
    generate_rp_response,
    get_recent_rp_context,
    save_rp_turn,
)

logger = logging.getLogger(__name__)
router = Router(name="group_rp")


def _is_group(message: Message) -> bool:
    chat_type = getattr(message.chat.type, "value", str(message.chat.type))
    return chat_type in {"group", "supergroup"}


def _message_text(message: Message) -> str:
    return (message.text or message.caption or "").strip()


def _is_reply_to_bot(message: Message, bot_id: int) -> bool:
    replied = message.reply_to_message
    return bool(replied and replied.from_user and replied.from_user.id == bot_id)


def _has_bot_mention(message: Message, bot_username: str, bot_id: int) -> bool:
    text = _message_text(message)
    if bot_username and re.search(rf"@{re.escape(bot_username)}\b", text, flags=re.IGNORECASE):
        return True

    entities = message.entities or message.caption_entities or []
    for entity in entities:
        entity_type = getattr(entity.type, "value", str(entity.type))
        mentioned_user = getattr(entity, "user", None)
        if entity_type == "text_mention" and mentioned_user and mentioned_user.id == bot_id:
            return True
    return False


def _remove_username_mention(text: str, bot_username: str) -> str:
    if not bot_username:
        return text.strip()
    cleaned = re.sub(rf"@{re.escape(bot_username)}\b", "", text, flags=re.IGNORECASE)
    return cleaned.strip(" \t\r\n,.:;—-!")


async def _respond_to_rp_prompt(
    message: Message,
    *,
    prompt: str,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not _is_group(message):
        await message.answer("RP-взаимодействие доступно в группах Telegram.")
        return
    if message.from_user is None or message.from_user.is_bot:
        return

    prompt = " ".join(prompt.split()).strip()
    if not prompt:
        await message.answer("Я на связи. Напиши, что должно произойти в сцене, или задай мне вопрос.")
        return

    chat_type = getattr(message.chat.type, "value", str(message.chat.type))
    async with session_factory() as session:
        settings = await get_group_settings(
            session,
            message.chat.id,
            message.chat.title or "",
            chat_type,
        )
        rp_settings = settings.get("rp", {})
        mode = rp_settings.get("mode", "off")
        if mode == "off":
            await message.answer("RP-режим сейчас выключен. Администратор может включить его командой /gmode character или /gmode narrator.")
            return

        scenario = rp_settings.get("scenario", "general")
        persona = rp_settings.get("persona", "galatea_default")
        provider_key = rp_settings.get("provider", "local")
        memory_enabled = bool(rp_settings.get("memory_enabled", False))
        history = []
        if memory_enabled:
            history = await get_recent_rp_context(
                session,
                telegram_chat_id=message.chat.id,
                thread_id=message.message_thread_id,
            )

    try:
        response_text = await generate_rp_response(
            prompt=prompt,
            mode=mode,
            scenario=scenario,
            persona=persona,
            user_name=message.from_user.full_name,
            history=history,
            provider_key=provider_key,
        )
    except Exception:
        logger.exception("RP provider failed")
        await message.answer("Сейчас не удалось подготовить RP-ответ. Попробуй повторить обращение позже.")
        return

    sent = await message.reply(response_text)

    if memory_enabled:
        try:
            async with session_factory() as session:
                await save_rp_turn(
                    session,
                    telegram_chat_id=message.chat.id,
                    chat_title=message.chat.title or "",
                    chat_type=chat_type,
                    telegram_user_id=message.from_user.id,
                    username=message.from_user.username,
                    first_name=message.from_user.first_name,
                    last_name=message.from_user.last_name,
                    trigger_message_id=message.message_id,
                    response_message_id=sent.message_id,
                    thread_id=message.message_thread_id,
                    mode=mode,
                    scenario=scenario,
                    prompt_text=prompt,
                    response_text=response_text,
                )
        except Exception:
            logger.exception("Could not save an explicitly addressed RP turn")


@router.message(Command("rp"))
async def invoke_rp_command(
    message: Message,
    command: CommandObject,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    prompt = (command.args or "").strip()
    if not prompt and message.reply_to_message is not None:
        prompt = _message_text(message.reply_to_message)
    if not prompt:
        await message.answer(
            "Использование: /rp текст обращения\n"
            "Также можно упомянуть Galatea или ответить на её сообщение."
        )
        return
    await _respond_to_rp_prompt(
        message,
        prompt=prompt,
        session_factory=session_factory,
    )


@router.message(Command("rphelp"))
async def rp_help(message: Message, bot_username: str) -> None:
    mention = f"@{bot_username}" if bot_username else "имя бота"
    await message.answer(
        "<b>RP-взаимодействие Galatea</b>\n\n"
        f"• Упомяни {mention} в сообщении.\n"
        "• Или ответь на сообщение Galatea.\n"
        "• Или используй /rp текст обращения.\n\n"
        "Настройки администратора: /gmode, /rpscenario, /rppersona, /rpmemory.\n"
        "Сценарии: general, mystery, expedition, archive.\n"
        "Личности: galatea_default, archivist, companion.\n\n"
        "Сейчас используется локальный набор сценарных шаблонов, не внешняя языковая модель.",
        parse_mode="HTML",
    )


@router.message(Command("rphistory"))
async def rp_history(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not _is_group(message):
        await message.answer("Команда /rphistory работает внутри групп.")
        return
    async with session_factory() as session:
        settings = await get_group_settings(
            session,
            message.chat.id,
            message.chat.title or "",
            getattr(message.chat.type, "value", str(message.chat.type)),
        )
        memory_enabled = bool(settings.get("rp", {}).get("memory_enabled", False))
        count = await count_rp_turns(
            session,
            telegram_chat_id=message.chat.id,
            thread_id=message.message_thread_id,
        )
    if not memory_enabled:
        await message.answer("Память RP выключена. Новые обращения не сохраняются. Включение: /rpmemory on (для администратора).")
        return
    await message.answer(f"В памяти этой группы и темы сохранено RP-взаимодействий: {count}.")


@router.message()
async def handle_group_mention_or_reply(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
    bot_username: str,
    bot_id: int,
) -> None:
    if not _is_group(message) or message.from_user is None or message.from_user.is_bot:
        return

    text = _message_text(message)
    if not text or text.startswith("/"):
        return

    mentioned = _has_bot_mention(message, bot_username, bot_id)
    replied = _is_reply_to_bot(message, bot_id)
    if not (mentioned or replied):
        return

    prompt = _remove_username_mention(text, bot_username) if mentioned else text
    await _respond_to_rp_prompt(
        message,
        prompt=prompt,
        session_factory=session_factory,
    )
