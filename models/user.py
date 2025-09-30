from sqlalchemy import Column, Integer, String, Boolean, BigInteger
from database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    tg_id = Column(BigInteger, unique=True, index=True, nullable=False)
    name = Column(String, nullable=True)
    is_master = Column(Boolean, default=False, nullable=False)
    lang = Column(String, default="ru", nullable=False)
