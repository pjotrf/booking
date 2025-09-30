import asyncio
from database import engine, Base

# ВАЖНО: импортируем модели, чтобы они зарегистрировались в Base.metadata
from models import user, service, booking, schedule  # noqa: F401

async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ Таблицы созданы/актуальны.")

if __name__ == "__main__":
    asyncio.run(init_db())
