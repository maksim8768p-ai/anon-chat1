import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from handlers import router
import database as db

logging.basicConfig(level=logging.INFO)

async def main():
    db.init_db()
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(router)
    print("🎭 АнонЧат запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
