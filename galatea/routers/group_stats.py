from __future__ import annotations

import html
import time

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from galatea.services.statistics_service import get_chat_statistics
from galatea.services.group_management_service import get_group_settings

router = Router(name="group_statistics")


@router.message(Command("stats"))
async def show_stats(
    message: Message,
    command: CommandObject,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Команда /stats работает внутри групп.")
        return

    async with session_factory() as session:
        settings = await get_group_settings(
            session,
            message.chat.id,
            message.chat.title or "",
            getattr(message.chat.type, "value", str(message.chat.type)),
        )
        if not settings.get("modules", {}).get("statistics", True):
            await message.answer("Статистика отключена для этой группы. Администратор может включить её командой /gstats on.")
            return

    try:
        days = int(command.args.strip()) if command.args else 7
    except (TypeError, ValueError):
        await message.answer("Использование: /stats или /stats 30")
        return

    if not 1 <= days <= 365:
        await message.answer("Укажи период от 1 до 365 дней.")
        return

    cutoff = int(time.time()) - days * 24 * 60 * 60
    async with session_factory() as session:
        total, top_users = await get_chat_statistics(
            session=session,
            telegram_chat_id=message.chat.id,
            since_timestamp=cutoff,
        )

    lines = [f"📊 <b>Статистика за последние {days} дн.</b>", f"Всего сообщений: <b>{total}</b>"]
    if top_users:
        lines.append("\n<b>Самые активные участники:</b>")
        for index, (first_name, username, count) in enumerate(top_users, start=1):
            display_name = first_name or (f"@{username}" if username else "Участник")
            if username:
                display_name += f" (@{username})" if first_name else ""
            lines.append(f"{index}. {html.escape(display_name)} — {count}")
    else:
        lines.append("\nПока нет собранных сообщений за этот период.")

    lines.append("\n<i>Учитываются сообщения, которые бот получил после подключения статистики.</i>")
    await message.answer("\n".join(lines), parse_mode="HTML")
