from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from sqlalchemy import select, update, delete
from datetime import datetime, time as time_cls

from config import ADMINS
from database import SessionLocal
from models.user import User
from models.service import Service
from models.schedule import Schedule
from models.booking import Booking

router = Router()

# ───────────────────── helpers ─────────────────────

def is_admin(user_id: int) -> bool:
    return user_id in ADMINS

async def get_or_create_user(session, tg_id: int, full_name: str, is_master: bool = True):
    res = await session.execute(select(User).where(User.tg_id == tg_id))
    user = res.scalar_one_or_none()
    if user:
        return user
    user = User(tg_id=tg_id, name=full_name, is_master=is_master)
    session.add(user)
    await session.flush()
    return user

def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить услугу", callback_data="add_service")],
        [InlineKeyboardButton(text="🗑 Удалить услугу", callback_data="delete_service")],
        [InlineKeyboardButton(text="🕒 Настроить расписание", callback_data="set_schedule")],
        [InlineKeyboardButton(text="✏️ Редактировать бронирования", callback_data="edit_bookings")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="to_start")],
    ])

# ───────────────────── entry ─────────────────────

@router.callback_query(F.data == "admin_menu")
async def show_admin_menu(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return
    await callback.message.edit_text("⚙️ Администраторское меню:", reply_markup=admin_menu())
    await callback.answer()

# ───────────────────── ADD SERVICE ─────────────────────

class AddServiceFSM(StatesGroup):
    name = State()
    price = State()
    duration = State()

@router.callback_query(F.data == "add_service")
async def add_service_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return
    await callback.message.edit_text("✏️ Введите название услуги:")
    await state.set_state(AddServiceFSM.name)
    await callback.answer()

@router.message(AddServiceFSM.name)
async def add_service_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await message.answer("💶 Укажите цену (целое число, €):")
    await state.set_state(AddServiceFSM.price)

@router.message(AddServiceFSM.price)
async def add_service_price(message: types.Message, state: FSMContext):
    try:
        price = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Цена должна быть целым числом. Попробуйте снова:")
        return
    await state.update_data(price=price)
    await message.answer("⏱ Укажите длительность (в минутах):")
    await state.set_state(AddServiceFSM.duration)

@router.message(AddServiceFSM.duration)
async def add_service_duration(message: types.Message, state: FSMContext):
    try:
        duration = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите длительность числом:")
        return

    data = await state.get_data()
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.full_name, True)
        new_service = Service(
            name=data["name"],
            price=data["price"],
            duration=duration,
            owner_id=owner.id
        )
        session.add(new_service)
        await session.commit()

    await state.clear()
    await message.answer(
        f"✅ Услуга «{data['name']}» добавлена.\n💶 {data['price']} € • ⏱ {duration} мин.",
        reply_markup=admin_menu()
    )

# ───────────────────── DELETE SERVICE ─────────────────────

@router.callback_query(F.data == "delete_service")
async def delete_service_list(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    async with SessionLocal() as session:
        owner = await get_or_create_user(session, callback.from_user.id, callback.from_user.full_name, True)
        res = await session.execute(select(Service).where(Service.owner_id == owner.id))
        services = res.scalars().all()

    if not services:
        await callback.message.edit_text("❌ Услуг пока нет.", reply_markup=admin_menu())
        await callback.answer()
        return

    kb = [[InlineKeyboardButton(text=f"🗑 {s.name}", callback_data=f"delete_service_{s.id}")]
          for s in services]
    kb.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_menu")])
    await callback.message.edit_text("Выберите услугу для удаления:", reply_markup=InlineKeyboardMarkup(inline_keyboard=kb))
    await callback.answer()

@router.callback_query(F.data.startswith("delete_service_"))
async def delete_service_confirm(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    service_id = int(callback.data.split("_")[-1])
    async with SessionLocal() as session:
        await session.execute(delete(Service).where(Service.id == service_id))
        await session.commit()

    await callback.message.edit_text(f"🗑 Услуга #{service_id} удалена.", reply_markup=admin_menu())
    await callback.answer()

# ───────────────────── SET SCHEDULE ─────────────────────

class ScheduleFSM(StatesGroup):
    weekday = State()
    start_time = State()
    end_time = State()
    step = State()

@router.callback_query(F.data == "set_schedule")
async def set_schedule_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return
    await callback.message.edit_text("📅 День недели (0=Пн … 6=Вс):")
    await state.set_state(ScheduleFSM.weekday)
    await callback.answer()

@router.message(ScheduleFSM.weekday)
async def schedule_weekday(message: types.Message, state: FSMContext):
    try:
        wd = int(message.text.strip())
        if wd < 0 or wd > 6:
            raise ValueError
    except ValueError:
        await message.answer("⚠️ Введите число от 0 до 6:")
        return
    await state.update_data(weekday=wd)
    await message.answer("⏰ Время начала (HH:MM):")
    await state.set_state(ScheduleFSM.start_time)

@router.message(ScheduleFSM.start_time)
async def schedule_start(message: types.Message, state: FSMContext):
    try:
        h, m = map(int, message.text.strip().split(":"))
        start = time_cls(h, m)
    except Exception:
        await message.answer("⚠️ Формат HH:MM. Введите снова:")
        return
    await state.update_data(start_time=start)
    await message.answer("⏰ Время окончания (HH:MM):")
    await state.set_state(ScheduleFSM.end_time)

@router.message(ScheduleFSM.end_time)
async def schedule_end(message: types.Message, state: FSMContext):
    try:
        h, m = map(int, message.text.strip().split(":"))
        end = time_cls(h, m)
    except Exception:
        await message.answer("⚠️ Формат HH:MM. Введите снова:")
        return
    await state.update_data(end_time=end)
    await message.answer("⏱ Шаг слотов (минуты, например 30):")
    await state.set_state(ScheduleFSM.step)

@router.message(ScheduleFSM.step)
async def schedule_step(message: types.Message, state: FSMContext):
    try:
        step = int(message.text.strip())
    except ValueError:
        await message.answer("⚠️ Введите число минут:")
        return

    data = await state.get_data()
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.full_name, True)
        # удалим старую запись на этот weekday (удобнее править)
        await session.execute(delete(Schedule).where(Schedule.owner_id == owner.id, Schedule.weekday == data["weekday"]))
        # добавим новую
        sch = Schedule(
            owner_id=owner.id,
            weekday=data["weekday"],
            start_time=data["start_time"],
            end_time=data["end_time"],
            step_minutes=step
        )
        session.add(sch)
        await session.commit()

    await state.clear()
    await message.answer("✅ Расписание сохранено (для указанного дня недели).", reply_markup=admin_menu())

# ───────────────────── EDIT BOOKINGS (FIX) ─────────────────────

@router.callback_query(F.data == "edit_bookings")
async def list_bookings(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    async with SessionLocal() as session:
        # join'ом сразу берём услугу и пользователя
        res = await session.execute(
            select(
                Booking.id,
                Booking.date,
                Booking.status,
                Service.name.label("service_name"),
                User.name.label("user_name")
            )
            .join(Service, Booking.service_id == Service.id)
            .join(User, Booking.user_id == User.id)
            .order_by(Booking.date.desc())
        )
        rows = res.all()

    if not rows:
        await callback.message.edit_text("❌ Бронирований пока нет.", reply_markup=admin_menu())
        await callback.answer()
        return

    text = "📋 Бронирования:\n\n"
    kb_rows = []
    for r in rows:
        dt_str = r.date.strftime("%d.%m.%Y %H:%M")
        text += f"• #{r.id} — {r.service_name} — {dt_str} — {r.status} — {r.user_name}\n"
        kb_rows.append([InlineKeyboardButton(text=f"✏️ #{r.id} ({dt_str})", callback_data=f"edit_booking_{r.id}")])

    kb_rows.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin_menu")])
    await callback.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))
    await callback.answer()

@router.callback_query(F.data.startswith("edit_booking_"))
async def choose_booking(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    booking_id = int(callback.data.split("_")[-1])
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data=f"set_status_{booking_id}_confirmed")],
        [InlineKeyboardButton(text="❌ Отменить", callback_data=f"set_status_{booking_id}_cancelled")],
        [InlineKeyboardButton(text="✔️ Выполнено", callback_data=f"set_status_{booking_id}_done")],
        [InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete_booking_{booking_id}")],
        [InlineKeyboardButton(text="🔙 Назад к списку", callback_data="edit_bookings")],
    ])
    await callback.message.edit_text(f"✏️ Выберите действие для брони #{booking_id}:", reply_markup=kb)
    await callback.answer()

@router.callback_query(F.data.startswith("set_status_"))
async def update_booking_status(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    _, _, booking_id, new_status = callback.data.split("_")
    booking_id = int(booking_id)

    async with SessionLocal() as session:
        await session.execute(
            update(Booking).where(Booking.id == booking_id).values(status=new_status)
        )
        await session.commit()

    await callback.message.edit_text(f"✅ Статус брони #{booking_id} обновлён на: {new_status}",
                                     reply_markup=admin_menu())
    await callback.answer()

@router.callback_query(F.data.startswith("delete_booking_"))
async def delete_booking(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return

    booking_id = int(callback.data.split("_")[-1])
    async with SessionLocal() as session:
        await session.execute(delete(Booking).where(Booking.id == booking_id))
        await session.commit()

    await callback.message.edit_text(f"🗑 Бронь #{booking_id} удалена.", reply_markup=admin_menu())
    await callback.answer()
