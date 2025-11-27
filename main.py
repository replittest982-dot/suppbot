import asyncio
import logging
import os
from typing import Union
from aiogram import Bot, Dispatcher, Router, F, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, 
    InlineKeyboardMarkup, InlineKeyboardButton, 
    Message
)
from aiogram.filters import Command
from aiogram.client.default import DefaultBotProperties
from aiogram.exceptions import TelegramBadRequest

# =========================================================================
# I. КОНФИГУРАЦИЯ
# =========================================================================

# !!! ВАШИ КЛЮЧИ !!!
# Токен для нового бота Support StatPro
SUPPORT_BOT_TOKEN = "8334906493:AAFKNX2_34VO6Kxk8kZFXcz5UZE_6GuYxB0" 
# Ваш ID администратора (совпадает с ID владельца первого бота)
ADMIN_ID = 6256576302 

# --- НАСТРОЙКА AIOGRAM ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
storage = MemoryStorage()
default_properties = DefaultBotProperties(parse_mode='HTML') 
bot = Bot(token=SUPPORT_BOT_TOKEN, default=default_properties)
dp = Dispatcher(storage=storage)
user_router = Router()

# =========================================================================
# II. FSM СОСТОЯНИЯ
# =========================================================================

class UserRequest(StatesGroup):
    """Состояния для сбора вопроса или идеи от пользователя."""
    waiting_for_question = State()
    waiting_for_idea = State()

class AdminReply(StatesGroup):
    """Состояние для ответа администратора на запрос пользователя."""
    waiting_for_reply = State()

# =========================================================================
# III. КЛАВИАТУРЫ
# =========================================================================

def get_main_reply_kb():
    """Главная Reply-клавиатура для пользователя."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❓ Задать вопрос")],
            [KeyboardButton(text="💡 Предложить идею")]
        ],
        resize_keyboard=True,
        one_time_keyboard=False
    )

def get_admin_reply_kb():
    """Reply-клавиатура для администратора, чтобы вернуться из FSM."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⬅️ Отмена / Назад")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )

def get_admin_answer_kb(user_id: int):
    """Inline-кнопка для ответа администратора."""
    return InlineKeyboardMarkup(inline_keyboard=[
        # Callback содержит ID пользователя, которому нужно ответить
        [InlineKeyboardButton(text="💬 Ответить", callback_data=f"admin_reply_{user_id}")]
    ])

# =========================================================================
# IV. ХЭНДЛЕРЫ ДЛЯ ПОЛЬЗОВАТЕЛЯ
# =========================================================================

@user_router.message(Command('start'))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    if message.from_user.id == ADMIN_ID:
        await message.answer("🛠 Вы вошли как **Администратор**.", reply_markup=get_main_reply_kb())
    else:
        await message.answer(
            "👋 Добро пожаловать в службу поддержки **SUPPORT STATPRO**!\n\n"
            "Выберите действие ниже, чтобы задать вопрос или предложить идею.", 
            reply_markup=get_main_reply_kb()
        )

@user_router.message(F.text == "❓ Задать вопрос")
async def start_question(message: types.Message, state: FSMContext):
    await state.set_state(UserRequest.waiting_for_question)
    await message.answer(
        "✍️ **Ваш вопрос:**\nВведите текст вашего вопроса.", 
        reply_markup=get_admin_reply_kb()
    )

@user_router.message(F.text == "💡 Предложить идею")
async def start_idea(message: types.Message, state: FSMContext):
    await state.set_state(UserRequest.waiting_for_idea)
    await message.answer(
        "✨ **Ваша идея:**\nОпишите вашу новую функцию или улучшение.", 
        reply_markup=get_admin_reply_kb()
    )

@user_router.message(F.text == "⬅️ Отмена / Назад")
async def cancel_action_reply(message: types.Message, state: FSMContext):
    await state.clear()
    
    await message.answer(
        "✅ Действие отменено. Выберите следующее действие.", 
        reply_markup=get_main_reply_kb()
    )

@user_router.message(UserRequest.waiting_for_question)
async def process_question(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("✅ Ваш вопрос отправлен администратору. Ожидайте ответа!", reply_markup=get_main_reply_kb())
    await forward_to_admin(message, "❓ **НОВЫЙ ВОПРОС**")

@user_router.message(UserRequest.waiting_for_idea)
async def process_idea(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("✅ Ваша идея отправлена администратору. Спасибо за предложение!", reply_markup=get_main_reply_kb())
    await forward_to_admin(message, "💡 **НОВАЯ ИДЕЯ**")

async def forward_to_admin(message: types.Message, subject: str):
    """Форматирует и пересылает запрос администратору с кнопкой ответа."""
    user = message.from_user
    text = (
        f"{subject}\n"
        f"**От пользователя:** `{user.id}`\n"
        f"**Имя:** {user.full_name}\n"
        f"**Username:** @{user.username if user.username else 'Нет'}\n"
        f"---"
        f"\n{message.text}"
    )
    
    # Отправка администратору
    try:
        await bot.send_message(
            ADMIN_ID,
            text,
            reply_markup=get_admin_answer_kb(user.id)
        )
    except Exception as e:
        logging.error(f"Не удалось отправить запрос администратору {ADMIN_ID}: {e}")

# =========================================================================
# V. ХЭНДЛЕРЫ ДЛЯ АДМИНИСТРАТОРА
# =========================================================================

@user_router.callback_query(F.data.startswith("admin_reply_"))
async def start_admin_reply(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return await call.answer("Доступ запрещен.", show_alert=True)
        
    # Извлекаем ID пользователя из callback_data
    try:
        target_user_id = int(call.data.split('_')[2])
    except:
        return await call.answer("Ошибка: Неверный формат ID.", show_alert=True)
    
    await state.set_state(AdminReply.waiting_for_reply)
    await state.update_data(target_user_id=target_user_id)
    
    # Отправляем новое сообщение, чтобы не редактировать сообщение с запросом
    await bot.send_message(
        call.from_user.id,
        f"📝 **Ответ пользователю `{target_user_id}`**\nВведите текст ответа (включая приветствие).",
        reply_markup=get_admin_reply_kb()
    )
    await call.answer("Начните вводить ответ.")
    
@user_router.message(AdminReply.waiting_for_reply)
async def process_admin_reply(message: types.Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID: 
        return await message.answer("❌ У вас нет доступа к этой команде.")
    
    data = await state.get_data()
    target_user_id = data.get('target_user_id')
    reply_text = message.text
    
    await state.clear()
    
    if not target_user_id:
        return await message.answer("❌ **Ошибка:** ID пользователя для ответа потерян.", reply_markup=get_main_reply_kb())

    # Форматирование и отправка ответа пользователю
    final_response = (
        "💬 **Ответ Администратора Support StatPro:**\n"
        "---"
        f"\n{reply_text}"
    )
    
    try:
        await bot.send_message(target_user_id, final_response)
        await message.answer(
            f"✅ Ответ успешно отправлен пользователю `{target_user_id}`.", 
            reply_markup=get_main_reply_kb()
        )
    except Exception as e:
        await message.answer(
            f"❌ **Ошибка отправки:** Не удалось отправить ответ пользователю `{target_user_id}` (пользователь заблокировал бота).\nОшибка: {e.__class__.__name__}", 
            reply_markup=get_main_reply_kb()
        )


# =========================================================================
# VI. ЗАПУСК
# =========================================================================

async def main():
    dp.include_router(user_router)
    # Удаляем старые обновления и запускаем бот
    await bot.delete_webhook(drop_pending_updates=True)
    print("Support Bot запущен и ожидает сообщений...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Bot остановлен.")
    except Exception as e:
        print(f"Критическая ошибка: {e}")
