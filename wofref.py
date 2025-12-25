import asyncio
import logging
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup,
    ReplyKeyboardMarkup, KeyboardButton, CallbackQuery
)

# === НАСТРОЙКИ ===
API_TOKEN = "7545606619:AAGMTYpu8-2t_KmLrkE6SD3U4Rpx0Cd6i60"
ADMIN_ID = 1217600448

# Каналы для подписки
REQUIRED_CHANNELS = ["@wolf_ref"]

# Храним в памяти (при перезапуске бота всё сбросится)
users = {}
payments = []

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

# === ПРОВЕРКА ПОДПИСКИ ===
async def check_subscriptions(user_id: int):
    for channel in REQUIRED_CHANNELS:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status not in ["member", "creator", "administrator"]:
                return False
        except:
            return False
    return True

# === РЕГИСТРАЦИЯ ===
def register_user(user_id: int, username: str, referrer_id: int = None):
    if user_id not in users:
        users[user_id] = {
            "username": username,
            "balance": 0.0,
            "referrer": referrer_id,
            "date": datetime.now().strftime("%d/%m/%Y")
        }
        # Начисляем рефералу 0.01
        if referrer_id and referrer_id in users:
            users[referrer_id]["balance"] += 0.01
            try:
                asyncio.create_task(bot.send_message(referrer_id, f"💰 Новый реферал @{username}! +0.01 $."))
            except:
                pass

# === КЛАВИАТУРЫ ===
def get_main_menu():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💸 Заработать")],
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="ℹ️ Информация")],
        ],
        resize_keyboard=True
    )

def get_subscription_keyboard(referrer_id: int = 0):
    buttons = []
    for channel in REQUIRED_CHANNELS:
        buttons.append([InlineKeyboardButton(text="Подписаться на спонсора", url=f"https://t.me/{channel.lstrip('@')}")])
    buttons.append([InlineKeyboardButton(text="✅ Проверить подписку", callback_data=f"check:{referrer_id}")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

# === КОМАНДА /start ===
@dp.message(Command("start"))
async def start_handler(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username or "Без_ника"
    
    # Парсим реферала
    referrer_id = None
    if len(message.text.split()) > 1:
        try:
            referrer_id = int(message.text.split()[1])
        except:
            pass
    
    # Проверяем подписку
    if not await check_subscriptions(user_id):
        await message.answer("❗ Чтобы пользоваться ботом, подпишись на канал:", reply_markup=get_subscription_keyboard(referrer_id or 0))
        return
    
    # Регистрируем
    register_user(user_id, username, referrer_id)
    await message.answer("Добро пожаловать в Wolf Ref 🐺\nВыберите действие:", reply_markup=get_main_menu())

# === ПРОВЕРКА ПОДПИСКИ ===
@dp.callback_query(F.data.startswith("check:"))
async def check_subs(callback: CallbackQuery):
    user_id = callback.from_user.id
    referrer_id = int(callback.data.split(":")[1]) if ":" in callback.data else None
    
    if await check_subscriptions(user_id):
        await callback.answer("✅ Подписка подтверждена!")
        try:
            await callback.message.delete()
        except:
            pass
        username = callback.from_user.username or "Без_ника"
        register_user(user_id, username, referrer_id)
        await bot.send_message(user_id, "Добро пожаловать в Wolf Ref 🐺\nВыберите действие:", reply_markup=get_main_menu())
    else:
        await callback.answer("❌ Подпишись на канал и попробуй снова.")
        # === ЗАРАБОТАТЬ ===
@dp.message(F.text == "💸 Заработать")
async def earn(message: types.Message):
    user_id = message.from_user.id
    referral_link = f"https://t.me/wolf_ref_bot?start={user_id}"
    await message.answer(f"👥 Приглашай друзей и получай по 0.01 $ за каждого!\n\n🔗 Твоя ссылка:\n{referral_link}")

# === ПРОФИЛЬ ===
@dp.message(F.text == "👤 Профиль")
async def profile(message: types.Message):
    user_id = message.from_user.id
    if user_id in users:
        user = users[user_id]
        keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📤 Вывести", callback_data="withdraw")]])
        await message.answer(f"🆔 ID: {user_id}\n💸 Баланс: {user['balance']:.2f} $\n📅 Регистрация: {user['date']}", reply_markup=keyboard)
    else:
        await message.answer("Используй /start чтобы зарегистрироваться.")

# === ВЫВОД ===
@dp.callback_query(F.data == "withdraw")
async def withdraw(query: CallbackQuery):
    user_id = query.from_user.id
    if user_id in users and users[user_id]["balance"] >= 0.10:
        amount = users[user_id]["balance"]
        users[user_id]["balance"] = 0
        payments.append({"user_id": user_id, "amount": amount, "date": datetime.now().strftime("%d/%m/%Y %H:%M:%S")})
        await bot.send_message(user_id, f"✅ Вывод {amount:.2f}$ обработан.")
        await bot.send_message(ADMIN_ID, f"📤 Запрос на вывод от @{query.from_user.username} — {amount:.2f}$")
    else:
        await bot.send_message(user_id, "❌ Недостаточно средств. Минимум — 0.10 $.")

# === ИНФОРМАЦИЯ ===
@dp.message(F.text == "ℹ️ Информация")
async def info(message: types.Message):
    total_users = len(users)
    total_payments = sum(p["amount"] for p in payments)
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💸 Выплаты", url="https://t.me/wolf_ref")],
            [InlineKeyboardButton(text="👮 Администратор", url="https://t.me/a_krutoy52")],
        ]
    )
    await message.answer(
        f"😎 Пользователей онлайн: {total_users}\n"
        f"📤 Выплачено всего: {total_payments:.2f} $\n"
        f"🕘 Бот работает с 10.04.2025",
        reply_markup=keyboard
    )

# === ЗАПУСК ===
async def main():
    print("✅ Бот запущен!")
    await dp.start_polling(bot)

if name == "main":
    asyncio.run(main())