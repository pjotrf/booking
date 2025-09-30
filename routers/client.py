from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime, date as date_cls, timedelta

from database import SessionLocal
from models.service import Service
from models.user import User
from models.booking import Booking
from models.schedule import Schedule

from utils.calendar_kb import month_calendar
from utils.time_slots import generate_time_slots

router = Router()

# FSM для брони
class BookingFSM(StatesGroup):
    service = State()
    day = State()
    time = State()

# ---------- ВСПОМОГАТЕЛЬНОЕ ----------
async def build_day_slots(session, service_id: int, year: int, month: int):
    """Возвращает словарь вида {YYYY-MM-DD: {"free": X, "busy": Y}}"""
    result = await session.execute(Service.__table__.select().where(Service.id == service_id))
    service = result.fetchone()
    if not service:
        return {}

    result = await session.execute(
        Schedule.__table__.select().where(Schedule.owner_id == service.owner_id)
    )
    schedule = result.fetchone()
    if not schedule:
        return {}

    result = await session.execute(
        Booking.__table__.select().join(Service, Booking.service_id == Service.id)
        .where(Service.owner_id == service.owner_id)
    )
    bookings = result.fetchall()
    busy_slots = [b.date for b in bookings]

    day_slots = {}
    start_of_month = datetime(year, month, 1)
    next_month = datetime(year + 1, 1, 1) if month == 12 else datetime(year, month + 1, 1)

    current_day = start_of_month
    while current_day < next_month:
        total_free, total_busy = 0, 0
        slot_time = datetime.combine(current_day.date(), schedule.start_time)
        end_time = datetime.combine(current_day.date(), schedule.end_time)
        while slot_time < end_time:
            if slot_time in busy_slots:
                total_busy += 1
            else:
                total_free += 1
            slot_time += timedelta(minutes=schedule.step_minutes)
        if total_free + total_busy > 0:
            day_slots[current_day.date().isoformat()] = {
                "free": total_free,
                "busy": total_busy,
            }
        current_day += timedelta(days=1)

    return day_slots

# ---------- МЕНЮ КЛИЕНТА ----------
@router.callback_query(F.data == "client_menu")
async def client_menu(callback: types.CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Записаться", callback_data="book")],
        [InlineKeyboardButton(text="📋 Мои записи", callback_data="my_bookings")],
        [InlineKeyboardButton(text="🔄 В начало", callback_data="to_start")],
    ])
    await callback.message.edit_text("📌 Меню клиента:", reply_markup=kb)
    await callback.answer()

# ---------- ПРОСМОТР ЗАПИСЕЙ ----------
@router.callback_query(F.data == "my_bookings")
async def show_my_bookings(callback: types.CallbackQuery, state: FSMContext):
    async with SessionLocal() as session:
        result = await session.execute(
            User.__table__.select().where(User.tg_id == callback.from_user.id)
        )
        user = result.fetchone()

        if not user:
            await callback.message.edit_text("❌ У вас пока нет записей.")
            await callback.answer()
            return

        result = await session.execute(
            Booking.__table__.select().where(Booking.user_id == user.id)
        )
        bookings = result.fetchall()

        if not bookings:
            await callback.message.edit_text("❌ У вас пока нет записей.")
            await callback.answer()
            return

        text = "📋 Ваши записи:\n\n"
        for b in bookings:
            result = await session.execute(
                Service.__table__.select().where(Service.id == b.service_id)
            )
            service = result.fetchone()
            service_name = service.name if service else "Неизвестная услуга"
            dt_str = b.date.strftime("%d.%m.%Y %H:%M")
            text += f"• {service_name} — {dt_str} — {b.status}\n"

        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="client_menu")]
        ])

        await callback.message.edit_text(text, reply_markup=kb)
        await callback.answer()

# ---------- ЛОГИКА БРОНИ ----------
@router.callback_query(F.data == "book")
async def choose_service(callback: types.CallbackQuery, state: FSMContext):
    async with SessionLocal() as session:
        result = await session.execute(Service.__table__.select())
        services = result.fetchall()

    if not services:
        await callback.message.edit_text("Пока нет доступных услуг.")
        await callback.answer()
        return

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(
                text=f"{s.name} ({s.price}€)",
                callback_data=f"service_{s.id}"
            )] for s in services
        ] + [[InlineKeyboardButton(text="❌ Выход", callback_data="cancel")]]
    )

    await state.set_state(BookingFSM.service)
    await callback.message.edit_text("Выберите услугу:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("service_"), BookingFSM.service)
async def show_calendar(callback: types.CallbackQuery, state: FSMContext):
    service_id = int(callback.data.split("_")[1])
    await state.update_data(service_id=service_id)

    today = datetime.today()
    async with SessionLocal() as session:
        day_slots = await build_day_slots(session, service_id, today.year, today.month)

    kb = month_calendar(today.year, today.month, day_slots)

    await state.set_state(BookingFSM.day)
    await callback.message.edit_text("📅 Выберите дату:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("day_"), BookingFSM.day)
async def show_time_slots(callback: types.CallbackQuery, state: FSMContext):
    date_str = callback.data.split("_")[1]
    chosen_date = datetime.fromisoformat(date_str)

    data = await state.get_data()
    service_id = data["service_id"]

    async with SessionLocal() as session:
        result = await session.execute(Service.__table__.select().where(Service.id == service_id))
        service = result.fetchone()

        result = await session.execute(
            Schedule.__table__.select().where(Schedule.owner_id == service.owner_id)
        )
        schedule = result.fetchone()

        if not schedule:
            await callback.message.edit_text("❌ У мастера нет расписания.")
            await callback.answer()
            return

        result = await session.execute(
            Booking.__table__.select().join(Service, Booking.service_id == Service.id)
            .where(Service.owner_id == service.owner_id)
        )
        bookings = result.fetchall()
        busy_slots = [b.date for b in bookings]

    kb = generate_time_slots(chosen_date, schedule, busy_slots)

    await state.update_data(day=chosen_date.date().isoformat())
    await state.set_state(BookingFSM.time)
    await callback.message.edit_text("⏰ Выберите время:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("time_"), BookingFSM.time)
async def confirm_booking(callback: types.CallbackQuery, state: FSMContext):
    dt_str = callback.data.split("_", 1)[1]
    chosen_dt = datetime.fromisoformat(dt_str)

    data = await state.get_data()
    service_id = data["service_id"]

    async with SessionLocal() as session:
        result = await session.execute(
            User.__table__.select().where(User.tg_id == callback.from_user.id)
        )
        db_user = result.fetchone()
        if not db_user:
            new_user = User(
                tg_id=callback.from_user.id,
                name=callback.from_user.full_name,
                is_master=False
            )
            session.add(new_user)
            await session.flush()
            user_id = new_user.id
        else:
            user_id = db_user.id

        new_booking = Booking(
            user_id=user_id,
            service_id=service_id,
            date=chosen_dt,
            status="confirmed"
        )
        session.add(new_booking)
        await session.commit()

        result = await session.execute(Service.__table__.select().where(Service.id == service_id))
        service = result.fetchone()

    await state.clear()
    await callback.message.edit_text(
        f"✅ Вы записаны на {service.name} ({service.price}€)\n"
        f"📅 {chosen_dt.strftime('%d.%m.%Y %H:%M')}"
    )
    await callback.answer()

# ---------- НАВИГАЦИЯ ----------
@router.callback_query(F.data == "back_to_calendar")
async def back_to_calendar(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    d_str = data.get("day")
    year, month = None, None
    if d_str:
        try:
            d = date_cls.fromisoformat(d_str)
            year, month = d.year, d.month
        except Exception:
            pass
    if year is None:
        today = datetime.today()
        year, month = today.year, today.month

    service_id = data["service_id"]
    async with SessionLocal() as session:
        day_slots = await build_day_slots(session, service_id, year, month)

    kb = month_calendar(year, month, day_slots)
    await state.set_state(BookingFSM.day)
    await callback.message.edit_text("📅 Выберите дату:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("prev_"), BookingFSM.day)
async def prev_month(callback: types.CallbackQuery, state: FSMContext):
    _, y, m = callback.data.split("_")
    y, m = int(y), int(m)
    if m == 1:
        y -= 1
        m = 12
    else:
        m -= 1

    data = await state.get_data()
    service_id = data["service_id"]

    async with SessionLocal() as session:
        day_slots = await build_day_slots(session, service_id, y, m)

    kb = month_calendar(y, m, day_slots)
    await callback.message.edit_text("📅 Выберите дату:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("next_"), BookingFSM.day)
async def next_month(callback: types.CallbackQuery, state: FSMContext):
    _, y, m = callback.data.split("_")
    y, m = int(y), int(m)
    if m == 12:
        y += 1
        m = 1
    else:
        m += 1

    data = await state.get_data()
    service_id = data["service_id"]

    async with SessionLocal() as session:
        day_slots = await build_day_slots(session, service_id, y, m)

    kb = month_calendar(y, m, day_slots)
    await callback.message.edit_text("📅 Выберите дату:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data == "cancel")
async def cancel_booking(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ Вы вышли из бронирования.")
    await callback.answer()

@router.callback_query(F.data == "ignore")
async def ignore_cb(callback: types.CallbackQuery):
    await callback.answer()
