import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, BotCommandScopeDefault
from aiogram.client.default import DefaultBotProperties

from config import BOT_TOKEN
from routers import common, client, admin

logging.basicConfig(level=logging.INFO)

async def main():
    # создаём бота с дефолтным parse_mode
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode="HTML")
    )
    dp = Dispatcher()

    # задаём только одну команду /start
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="Запустить бота"),
        ],
        scope=BotCommandScopeDefault()
    )

    # подключаем роутеры
    dp.include_router(common.router)
    dp.include_router(client.router)
    dp.include_router(admin.router)

    # стартуем бота
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
