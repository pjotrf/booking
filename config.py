import os
from dotenv import load_dotenv

# Загружаем переменные из .env
load_dotenv()

# Токен бота
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Администраторы (список числовых ID)
ADMINS = [int(x) for x in os.getenv("ADMINS", "").split(",") if x.strip()]

# URL базы данных (по умолчанию SQLite)
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///booking.db")

# Опционально — режимы
DEBUG = os.getenv("DEBUG", "false").lower() == "true"
