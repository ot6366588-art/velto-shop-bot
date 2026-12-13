
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    MenuButtonWebApp,
)

from app.config import BOT_TOKEN, WEBAPP_URL

logging.basicConfig(level=logging.INFO)
router = Router()


@router.message(CommandStart())
async def start_handler(message: Message):
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Открыть магазин",
                    web_app=WebAppInfo(url=WEBAPP_URL)
                )
            ]
        ]
    )

    await message.answer(
        "Добро пожаловать в Velto.Shop!\n\n"
        "Выберите кнопку ниже, чтобы открыть магазин.",
        reply_markup=keyboard
    )


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN не указан в Railway Variables")

    if not WEBAPP_URL.startswith("https://"):
        raise RuntimeError("WEBAPP_URL должен начинаться с https://")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text="Открыть магазин",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )
    )

    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
