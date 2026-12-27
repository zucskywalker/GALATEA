from __future__ import annotations

import html

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from galatea.rp.personas import PERSONAS
from galatea.rp.scenarios import SCENARIOS
from galatea.services.group_management_service import (
    get_chat_role,
    get_group_settings,
    list_chat_roles,
    set_chat_role,
    set_group_setting,
)

router = Router(name="group_management")

RP_MODES = {
    "off": "выключен",
    "character": "персонаж",
    "narrator": "рассказчик",
    "observer": "наблюдатель",
}


def _chat_type(message: Message) -> str:
    return getattr(message.chat.type, "value", str(message.chat.type))


async def _is_telegram_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    member = await bot.get_chat_member(chat_id, user_id)
    status = getattr(member.status, "value", str(member.status))
    return status in {"creator", "administrator"}


async def _require_group_admin(message: Message, bot: Bot) -> bool:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Эта команда доступна только в группах.")
        return False
    if message.from_user is None:
        await message.answer("Не удалось определить пользователя, отправившего команду.")
        return False
    try:
        is_admin = await _is_telegram_admin(bot, message.chat.id, message.from_user.id)
    except Exception:
        await message.answer("Не удалось проверить права в Telegram. Попробуй ещё раз позже.")
        return False
    if not is_admin:
        await message.answer("Изменять настройки Galatea могут только администраторы Telegram-группы.")
        return False
    return True


@router.message(Command("gstatus"))
async def group_status(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Команда /gstatus работает внутри групп.")
        return

    async with session_factory() as session:
        settings = await get_group_settings(
            session, message.chat.id, message.chat.title or "", _chat_type(message)
        )
        role = None
        if message.from_user is not None:
            role = await get_chat_role(session, message.chat.id, message.from_user.id)

    modules = settings.get("modules", {})
    rp_settings = settings.get("rp", {})
    rp_mode = rp_settings.get("mode", "off")
    scenario = rp_settings.get("scenario", "general")
    persona = rp_settings.get("persona", "galatea_default")
    memory_enabled = rp_settings.get("memory_enabled", False)
    provider = rp_settings.get("provider", "local")
    lines = [
        f"<b>Настройки Galatea · {html.escape(message.chat.title or 'Группа')}</b>",
        f"Статистика: {'включена' if modules.get('statistics', True) else 'выключена'}",
        f"RP-режим: {html.escape(RP_MODES.get(rp_mode, str(rp_mode)))}",
        f"Сценарий: {html.escape(SCENARIOS.get(scenario, SCENARIOS['general']).title)}",
        f"Личность: {html.escape(PERSONAS.get(persona, PERSONAS['galatea_default']).title)}",
        f"Память RP: {'включена' if memory_enabled else 'выключена'}",
        f"Провайдер RP: {html.escape(str(provider))}",
        f"Ваша роль Galatea: {html.escape(role or 'участник')}",
        "",
        "Команды: /gsettings, /gstats on|off, /gmode off|character|narrator|observer, "
        "/rpscenario, /rppersona, /rpmemory, /groles.",
    ]
    await message.answer("\n".join(lines), parse_mode="HTML")


@router.message(Command("gsettings"))
async def group_settings(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Команда /gsettings работает внутри групп.")
        return
    async with session_factory() as session:
        settings = await get_group_settings(
            session, message.chat.id, message.chat.title or "", _chat_type(message)
        )
    modules = settings.get("modules", {})
    rp_settings = settings.get("rp", {})
    rp_mode = rp_settings.get("mode", "off")
    scenario = rp_settings.get("scenario", "general")
    persona = rp_settings.get("persona", "galatea_default")
    memory_enabled = rp_settings.get("memory_enabled", False)
    provider = rp_settings.get("provider", "local")
    await message.answer(
        "<b>Текущая конфигурация группы</b>\n"
        f"• Статистика: {'вкл.' if modules.get('statistics', True) else 'выкл.'}\n"
        f"• RP-режим: {html.escape(RP_MODES.get(rp_mode, str(rp_mode)))}\n"
        f"• Сценарий: {html.escape(SCENARIOS.get(scenario, SCENARIOS['general']).title)}\n"
        f"• Личность: {html.escape(PERSONAS.get(persona, PERSONAS['galatea_default']).title)}\n"
        f"• Память RP: {'вкл.' if memory_enabled else 'выкл.'}\n"
        f"• Провайдер RP: {html.escape(str(provider))}\n"
        "• Модерация: пока не подключена\n\n"
        "Изменение настроек доступно администраторам Telegram.",
        parse_mode="HTML",
    )


@router.message(Command("gstats"))
async def configure_statistics(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    value = (command.args or "").strip().lower()
    if value not in {"on", "off"}:
        await message.answer("Использование: /gstats on или /gstats off")
        return
    async with session_factory() as session:
        await set_group_setting(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            actor_telegram_id=message.from_user.id,
            path="modules.statistics",
            value=value == "on",
        )
    await message.answer(f"Сбор статистики {'включён' if value == 'on' else 'выключен'} для этой группы.")


@router.message(Command("gmode"))
async def configure_rp_mode(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    value = (command.args or "").strip().lower()
    if value not in RP_MODES:
        await message.answer("Использование: /gmode off, /gmode character, /gmode narrator или /gmode observer")
        return
    async with session_factory() as session:
        await set_group_setting(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            actor_telegram_id=message.from_user.id,
            path="rp.mode",
            value=value,
        )
    note = (
        " Сейчас ответы формируются локальным сценарным шаблонизатором; языковая модель ещё не подключена."
        if value != "off"
        else ""
    )
    await message.answer(f"RP-режим установлен: {RP_MODES[value]}.{note}")


@router.message(Command("rpscenario"))
async def configure_rp_scenario(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    value = (command.args or "").strip().lower()
    if value not in SCENARIOS:
        await message.answer("Сценарии: general, mystery, expedition, archive. Пример: /rpscenario mystery")
        return
    async with session_factory() as session:
        await set_group_setting(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            actor_telegram_id=message.from_user.id,
            path="rp.scenario",
            value=value,
        )
    await message.answer(f"RP-сценарий установлен: {SCENARIOS[value].title}.")


@router.message(Command("rppersona"))
async def configure_rp_persona(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    value = (command.args or "").strip().lower()
    if value not in PERSONAS:
        await message.answer("Личности: galatea_default, archivist, companion. Пример: /rppersona archivist")
        return
    async with session_factory() as session:
        await set_group_setting(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            actor_telegram_id=message.from_user.id,
            path="rp.persona",
            value=value,
        )
    await message.answer(f"Личность Galatea установлена: {PERSONAS[value].title}.")


@router.message(Command("rpmemory"))
async def configure_rp_memory(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    value = (command.args or "").strip().lower()
    if value not in {"on", "off"}:
        await message.answer("Использование: /rpmemory on или /rpmemory off")
        return
    async with session_factory() as session:
        await set_group_setting(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            actor_telegram_id=message.from_user.id,
            path="rp.memory_enabled",
            value=value == "on",
        )
    if value == "on":
        await message.answer(
            "Память RP включена. Будут сохраняться только сообщения, адресованные Galatea, и её ответы. "
            "Обычная переписка группы в RP-память не копируется."
        )
    else:
        await message.answer("Память RP выключена. Новые обращения к Galatea сохраняться не будут; старые записи не удалены.")


@router.message(Command("grole"))
async def configure_role(
    message: Message,
    command: CommandObject,
    bot: Bot,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if not await _require_group_admin(message, bot):
        return
    target_message = message.reply_to_message
    if target_message is None or target_message.from_user is None:
        await message.answer("Ответь командой на сообщение участника: /grole moderator или /grole revoke")
        return
    target = target_message.from_user
    if target.is_bot:
        await message.answer("Нельзя назначить внутреннюю роль другому боту.")
        return
    action = (command.args or "").strip().lower()
    if action not in {"moderator", "revoke"}:
        await message.answer("Использование: ответь на сообщение участника командой /grole moderator или /grole revoke")
        return

    async with session_factory() as session:
        await set_chat_role(
            session,
            telegram_chat_id=message.chat.id,
            chat_title=message.chat.title or "",
            chat_type=_chat_type(message),
            target_telegram_id=target.id,
            target_username=target.username,
            target_first_name=target.first_name,
            target_last_name=target.last_name,
            actor_telegram_id=message.from_user.id,
            role="moderator" if action == "moderator" else None,
        )

    target_name = html.escape(target.full_name)
    if action == "moderator":
        await message.answer(f"{target_name} назначен внутренним модератором Galatea.", parse_mode="HTML")
    else:
        await message.answer(f"Внутренняя роль Galatea отозвана у {target_name}.", parse_mode="HTML")


@router.message(Command("groles"))
async def show_roles(
    message: Message,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    if message.chat.type not in {"group", "supergroup"}:
        await message.answer("Команда /groles работает внутри групп.")
        return
    async with session_factory() as session:
        roles = await list_chat_roles(session, message.chat.id)
    if not roles:
        await message.answer("Внутренние роли Galatea пока не назначены.")
        return
    lines = ["<b>Внутренние роли Galatea</b>"]
    for telegram_id, first_name, username, role in roles[:30]:
        name = first_name or (f"@{username}" if username else str(telegram_id))
        if username and first_name:
            name += f" (@{username})"
        lines.append(f"• {html.escape(name)} — {html.escape(role)}")
    await message.answer("\n".join(lines), parse_mode="HTML")
