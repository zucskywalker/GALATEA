from aiogram import F, Router
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

router = Router(name="private")


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="О проекте", callback_data="about")],
            [InlineKeyboardButton(text="Проверить систему", callback_data="test")],
        ]
    )


@router.message(CommandStart(), F.chat.type == "private")
async def start(message: Message) -> None:
    await message.answer(
        "Привет! Я Galatea.\n\n"
        "Добро пожаловать в систему.\n"
        "Выбери действие:",
        reply_markup=main_menu(),
    )


@router.callback_query(F.data == "about")
async def about(callback: CallbackQuery) -> None:
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(
            "Galatea — модульный Telegram-бот для RP-сообществ, "
            "статистики и помощи администраторам. Проект развивается."
        )


@router.callback_query(F.data == "test")
async def test(callback: CallbackQuery) -> None:
    await callback.answer("Система работает!", show_alert=True)
