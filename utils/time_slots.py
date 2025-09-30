from datetime import datetime, timedelta
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def generate_time_slots(date: datetime, schedule, existing_bookings):
    kb = []
    start_dt = datetime.combine(date.date(), schedule.start_time)
    end_dt = datetime.combine(date.date(), schedule.end_time)

    now = datetime.now()

    current = start_dt
    row = []
    while current < end_dt:
        label = current.strftime("%H:%M")
        if current <= now:
            # прошедшее время
            row.append(InlineKeyboardButton(text=f"❌ {label}", callback_data="ignore"))
        elif current in existing_bookings:
            # занято
            row.append(InlineKeyboardButton(text=f"❌ {label}", callback_data="ignore"))
        else:
            row.append(InlineKeyboardButton(text=label, callback_data=f"time_{current.isoformat()}"))
        if len(row) == 3:
            kb.append(row)
            row = []
        current += timedelta(minutes=schedule.step_minutes)
    if row:
        kb.append(row)

    # нижняя панель навигации
    kb.append([
        InlineKeyboardButton(text="« Назад", callback_data="back_to_calendar"),
        InlineKeyboardButton(text="🔄 В начало", callback_data="to_start")
    ])

    return InlineKeyboardMarkup(inline_keyboard=kb)
