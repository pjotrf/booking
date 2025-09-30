from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import ADMINS

router = Router()

# Главное меню
def main_menu(user_id: int):
    buttons = [
        [InlineKeyboardButton(text="📅 Записаться", callback_data="book")],
        [InlineKeyboardButton(text="📋 Мои записи", callback_data="my_bookings")],
    ]

    # если юзер админ — показываем админку
    if user_id in ADMINS:
        buttons.append([InlineKeyboardButton(text="⚙️ Администратор", callback_data="admin_menu")])

    # всегда есть "в начало"
    buttons.append([InlineKeyboardButton(text="🔄 В начало", callback_data="to_start")])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

# Команда /start
@router.message(F.text == "/start")
async def start_cmd(message: types.Message):
    await message.answer("👋 Добро пожаловать! Выберите действие:", reply_markup=main_menu(message.from_user.id))

# Кнопка "В начало"
@router.callback_query(F.data == "to_start")
async def to_start(callback: types.CallbackQuery):
    await callback.message.edit_text("📌 Главное меню:", reply_markup=main_menu(callback.from_user.id))
    await callback.answer()
