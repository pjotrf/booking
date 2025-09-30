from sqlalchemy import Column, Integer, ForeignKey, Time
from database import Base

class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"))
    weekday = Column(Integer, nullable=False)      # 0=понедельник, 6=воскресенье
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    step_minutes = Column(Integer, default=30)     # шаг в минутах
