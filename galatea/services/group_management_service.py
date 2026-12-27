from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from galatea.database.models import AuditEvent, Chat, ChatRole, User

DEFAULT_SETTINGS: dict[str, Any] = {
    "modules": {"statistics": True, "rp": False, "moderation": False},
    "rp": {
        "mode": "off",
        "persona": "galatea_default",
        "scenario": "general",
        "memory_enabled": False,
        "provider": "local",
    },
    "locale": "ru",
    "timezone": "UTC",
}


def _default_settings() -> dict[str, Any]:
    # Return a fresh nested object so settings changes do not mutate shared defaults.
    return {
        "modules": dict(DEFAULT_SETTINGS["modules"]),
        "rp": dict(DEFAULT_SETTINGS["rp"]),
        "locale": DEFAULT_SETTINGS["locale"],
        "timezone": DEFAULT_SETTINGS["timezone"],
    }


async def ensure_chat(
    session: AsyncSession,
    telegram_chat_id: int,
    title: str = "",
    chat_type: str = "supergroup",
) -> Chat:
    chat = await session.scalar(select(Chat).where(Chat.telegram_id == telegram_chat_id))
    if chat is None:
        chat = Chat(
            telegram_id=telegram_chat_id,
            title=title,
            chat_type=chat_type,
            settings=_default_settings(),
        )
        session.add(chat)
        await session.flush()
    else:
        if title:
            chat.title = title
        if chat_type:
            chat.chat_type = chat_type
        # Merge defaults into old JSON settings without discarding unknown/future keys.
        merged = _default_settings()
        existing = chat.settings or {}
        merged.update({key: value for key, value in existing.items() if key not in {"modules", "rp"}})
        merged["modules"].update(existing.get("modules", {}))
        merged["rp"].update(existing.get("rp", {}))
        # RP mode is the source of truth for whether the RP module is active.
        merged["modules"]["rp"] = merged["rp"].get("mode", "off") != "off"
        chat.settings = merged
        chat.is_active = True
    return chat


async def get_chat_role(
    session: AsyncSession,
    telegram_chat_id: int,
    telegram_user_id: int,
) -> str | None:
    query = (
        select(ChatRole.role)
        .join(Chat, Chat.id == ChatRole.chat_id)
        .join(User, User.id == ChatRole.user_id)
        .where(Chat.telegram_id == telegram_chat_id, User.telegram_id == telegram_user_id)
    )
    return await session.scalar(query)


async def set_chat_role(
    session: AsyncSession,
    *,
    telegram_chat_id: int,
    chat_title: str,
    chat_type: str,
    target_telegram_id: int,
    target_username: str | None,
    target_first_name: str,
    target_last_name: str | None,
    actor_telegram_id: int,
    role: str | None,
) -> None:
    chat = await ensure_chat(session, telegram_chat_id, chat_title, chat_type)
    user = await session.scalar(select(User).where(User.telegram_id == target_telegram_id))
    if user is None:
        user = User(
            telegram_id=target_telegram_id,
            username=target_username,
            first_name=target_first_name or "",
            last_name=target_last_name,
            is_bot=False,
        )
        session.add(user)
        await session.flush()
    else:
        user.username = target_username
        user.first_name = target_first_name or user.first_name
        user.last_name = target_last_name

    membership = await session.scalar(
        select(ChatRole).where(ChatRole.chat_id == chat.id, ChatRole.user_id == user.id)
    )
    if role is None:
        if membership is not None:
            await session.delete(membership)
        action = "chat_role_revoked"
    else:
        if membership is None:
            session.add(
                ChatRole(
                    chat_id=chat.id,
                    user_id=user.id,
                    role=role,
                    granted_by_telegram_id=actor_telegram_id,
                )
            )
        else:
            membership.role = role
            membership.granted_by_telegram_id = actor_telegram_id
            membership.created_at = datetime.now(timezone.utc)
        action = "chat_role_granted"

    session.add(
        AuditEvent(
            chat_id=chat.id,
            actor_telegram_id=actor_telegram_id,
            action=action,
            target_telegram_id=target_telegram_id,
            details={"role": role},
        )
    )
    await session.commit()


async def list_chat_roles(
    session: AsyncSession,
    telegram_chat_id: int,
) -> list[tuple[int, str, str | None, str]]:
    result = await session.execute(
        select(User.telegram_id, User.first_name, User.username, ChatRole.role)
        .join(ChatRole, ChatRole.user_id == User.id)
        .join(Chat, Chat.id == ChatRole.chat_id)
        .where(Chat.telegram_id == telegram_chat_id)
        .order_by(User.first_name.asc())
    )
    return [(int(uid), str(name), username, str(role)) for uid, name, username, role in result.all()]


async def set_group_setting(
    session: AsyncSession,
    *,
    telegram_chat_id: int,
    chat_title: str,
    chat_type: str,
    actor_telegram_id: int,
    path: str,
    value: Any,
) -> None:
    chat = await ensure_chat(session, telegram_chat_id, chat_title, chat_type)
    settings = dict(chat.settings or {})
    if path == "modules.statistics":
        modules = dict(settings.get("modules", {}))
        modules["statistics"] = bool(value)
        settings["modules"] = modules
        audit_details = {"module": "statistics", "enabled": bool(value)}
        action = "group_module_changed"
    elif path == "rp.mode":
        rp = dict(settings.get("rp", {}))
        rp["mode"] = str(value)
        settings["rp"] = rp
        modules = dict(settings.get("modules", {}))
        modules["rp"] = str(value) != "off"
        settings["modules"] = modules
        audit_details = {"rp_mode": str(value), "enabled": str(value) != "off"}
        action = "group_rp_mode_changed"
    elif path == "rp.scenario":
        rp = dict(settings.get("rp", {}))
        rp["scenario"] = str(value)
        settings["rp"] = rp
        audit_details = {"rp_scenario": str(value)}
        action = "group_rp_scenario_changed"
    elif path == "rp.persona":
        rp = dict(settings.get("rp", {}))
        rp["persona"] = str(value)
        settings["rp"] = rp
        audit_details = {"rp_persona": str(value)}
        action = "group_rp_persona_changed"
    elif path == "rp.memory_enabled":
        rp = dict(settings.get("rp", {}))
        rp["memory_enabled"] = bool(value)
        settings["rp"] = rp
        audit_details = {"rp_memory_enabled": bool(value)}
        action = "group_rp_memory_changed"
    else:
        raise ValueError(f"Unsupported group setting: {path}")

    chat.settings = settings
    session.add(
        AuditEvent(
            chat_id=chat.id,
            actor_telegram_id=actor_telegram_id,
            action=action,
            details=audit_details,
        )
    )
    await session.commit()


async def get_group_settings(
    session: AsyncSession,
    telegram_chat_id: int,
    title: str = "",
    chat_type: str = "supergroup",
) -> dict[str, Any]:
    chat = await ensure_chat(session, telegram_chat_id, title, chat_type)
    settings = chat.settings
    await session.commit()
    return settings
