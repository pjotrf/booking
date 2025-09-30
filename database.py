from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base
from config import DATABASE_URL

# Базовый класс моделей
Base = declarative_base()

# Движок SQLAlchemy
engine = create_async_engine(DATABASE_URL, echo=False, future=True)

# Фабрика сессий
SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)

# Создание таблиц
async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
