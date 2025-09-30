import calendar
from datetime import date
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

MONTHS = [
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"
]

def month_calendar(year: int, month: int, day_slots: dict = None):
    """
    Генерирует календарь с инлайн-кнопками.
    day_slots = {
        'YYYY-MM-DD': {'free': X, 'busy': Y}
    }
    """
    cal = calendar.Calendar(firstweekday=0)
    kb = []

    today = date.today()

    # Заголовок
    title = f"{MONTHS[month-1]} {year}"
    kb.append([InlineKeyboardButton(text=f"📅 {title}", callback_data="ignore")])

    # Дни недели
    days = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    kb.append([InlineKeyboardButton(text=d, callback_data="ignore") for d in days])

    # Дни месяца
    month_days = cal.itermonthdates(year, month)
    row = []
    for day in month_days:
        if day.month != month:
            label = " "
            data = "ignore"
        elif day < today:
            label = f"❌{day.day}"
            data = "ignore"
        else:
            key = day.isoformat()
            if day_slots and key in day_slots:
                free = day_slots[key]["free"]
                busy = day_slots[key]["busy"]

                if free > 0 and busy == 0:
                    label = f"{day.day} ✅"
                elif busy > 0 and free == 0:
                    label = f"{day.day} ❌"
                elif free > 0 and busy > 0:
                    label = f"{day.day} ⚠️"
                else:
                    label = str(day.day)
            else:
                label = str(day.day)

            data = f"day_{day.isoformat()}"

        row.append(InlineKeyboardButton(text=label, callback_data=data))
        if len(row) == 7:
            kb.append(row)
            row = []
    if row:
        kb.append(row)

    # Навигация
    kb.append([
        InlineKeyboardButton(text="«", callback_data=f"prev_{year}_{month}"),
        InlineKeyboardButton(text="❌ Выход", callback_data="cancel"),
        InlineKeyboardButton(text="🔄 В начало", callback_data="to_start"),
        InlineKeyboardButton(text="»", callback_data=f"next_{year}_{month}")
    ])

    return InlineKeyboardMarkup(inline_keyboard=kb)
