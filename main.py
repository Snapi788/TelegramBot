from mistralai.client import Mistral
import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.methods import DeleteWebhook
from aiogram.types import Message
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
import sqlite3
import pandas as pd
import os

EXCEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'text.xlsx')

def get_products():
    if not os.path.isfile(EXCEL_FILE):
        return None
    try:
        df = pd.read_excel(EXCEL_FILE)
        return df
    except Exception as e:
        print(f"Ошибка при чтении фаила")
        return None

# -------------------------
# ПОДКЛЮЧЕНИЕ БАЗЫ
# -------------------------
conn = sqlite3.connect("bot.db")
cursor = conn.cursor()


cursor.execute("""
   CREATE TABLE IF NOT EXISTS messages (
   id INTEGER PRIMARY KEY AUTOINCREMENT,
   chat_id INTEGER,
   role TEXT,
   content TEXT)
""")
conn.commit()
# -------------------------
# ФУНКЦИИ БАЗЫ
# -------------------------
def save_message(chat_id, role, content):
   cursor.execute(
       "INSERT INTO messages ("
       "chat_id, role, content) VALUES (?, ?, ?)",
       (chat_id, role, content)
   )
   conn.commit()


def load_history(chat_id):
   cursor.execute(
       "SELECT role, content FROM messages WHERE chat_id = ?",
       (chat_id,)
   )
   rows = cursor.fetchall()
   history = []
   for row in rows:
       history.append({ "role": row[0], "content": row[1]   })
   return history


def clear_history_db(chat_id):
   cursor.execute("DELETE FROM messages WHERE "
                  "chat_id = ?", (chat_id,))
   conn.commit()


mistral_api_key = "lO2lStWBfpgzWTOr07LdckBXUDJTZTOt"
TOKEN = "8693756476:AAFvmZWea2mwl_k0cjjseDN5hvpce4DEnPA"


# Выбранные роли пользователей
user_roles = {}


# Возможные роли бота
roles = {
   "👨‍🏫 Учитель": "Ты учитель программирования. Объясняй просто и понятно.",
   "😂 Шутник": "Ты комик. Отвечай с юмором.",
   "🧙 Волшебник": "Ты волшебник из фэнтези мира. Отвечай загадочно.",
   "👨‍💻 Программист": "Ты опытный программист. Отвечай технически."
}


# Клавиатура бота
keyboard = ReplyKeyboardMarkup(
   keyboard=[
       [KeyboardButton(text="👨‍🏫 Учитель"), KeyboardButton(text="😂 Шутник")],
       [KeyboardButton(text="🧙 Волшебник"), KeyboardButton(text="👨‍💻 Программист")],
       [KeyboardButton(text="Очистить память"), KeyboardButton(text="Показать историю")],
       [KeyboardButton(text="Товары")]
   ],
   resize_keyboard=True
)




model = "mistral-large-latest"
client = Mistral(api_key=mistral_api_key)
logging.basicConfig(level=logging.INFO)
bot = Bot(TOKEN)
dp = Dispatcher()
# Словарь для хранения истории сообщений для каждого чата
chat_history = {}
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
   await message.answer('Привет! Я - бот с подключенной нейросетью, отправь свой запрос', reply_markup=keyboard)


@dp.message(Command("clear"))
async def clear_history(message: Message):
   chat_id = message.chat.id
   clear_history_db(chat_id)
   await message.answer("Память очищена.")


@dp.message(Command("memory"))
async def show_memory(message: Message):
   chat_id = message.chat.id
   history = load_history(chat_id)
   if not history:
       await message.answer("История пуста.")
       return
   history_text = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
   await message.answer(history_text)

@dp.message(Command("products"))
async def cmd_products(message: types.Message):
   df = get_products()
   if df is None:
       await message.answer("Файл Excel не найдено")
       return
   text = "Товары в наличии:\n\n"
   for _, row in df.iterrows():
       text += f"- {row['продукт']} - {row['цена']} руб.\n"
   chat_id = message.chat.id
   history = load_history(chat_id)
   save_message(chat_id, "user", text)
   history.append({"role": "user", "content": text})
   await message.answer(text)

@dp.message(F.text)
async def filter_messages(message: Message):
   chat_id = message.chat.id
   text = message.text
   # -----------------------------
   # ОБРАБОТКА КНОПОК
   # -----------------------------
   if text == "Очистить память":
       clear_history_db(chat_id)
       await message.answer("Память очищена.")
       return
   if text == "Показать историю":
       history = load_history(chat_id)
       if not history:
           await message.answer("История пуста.")
           return
       history_text = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history])
       await message.answer(history_text)
       return
   if text == "Товары":
       df = get_products()
       if df is None:
           await message.answer("Файл не найден")
           return
       text = "Товары в наличии:\n\n"
       for _, row in df.iterrows():
           text += f"- {row['продукт']} - {row['цена']} руб.\n"
       chat_id = message.chat.id
       history = load_history(chat_id)
       save_message(chat_id, "user", text)
       history.append({"role": "user", "content": text})
       await message.answer(text)
       return
# -------------------------ВЫБОР РОЛИ-------------------------
   if text in roles:
       if text in roles:
           user_roles[chat_id] = text
           # Добавляем системное сообщение в базу
           save_message(chat_id, "system", roles[text])
           await message.answer(f"Теперь я {text}!")
           return
   # -------------------------
   # ИСТОРИЯ
   # -------------------------
   history = load_history(chat_id)
   # Если пользователь не выбрал роль, используем по умолчанию
   if chat_id not in user_roles:
       user_roles[chat_id] = "👨‍🏫 Учитель"
       if not any(msg["role"] == "system" for msg in history):
           save_message(chat_id, "system", roles[user_roles[chat_id]])
           history.append({"role": "system", "content": roles[user_roles[chat_id]]})
   # -------------------------ДОБАВЛЯЕМ СООБЩЕНИЕ ПОЛЬЗОВАТЕЛЯ-------------------------
   save_message(chat_id, "user", text)
   history.append({"role": "user", "content": text})
   # -------------------------ОТПРАВЛЯЕМ В НЕЙРОСЕТЬ-------------------------
   chat_response = client.chat.complete(
       model=model,
       messages=history
   )
   response = chat_response.choices[0].message.content
   save_message(chat_id, "assistant", response)
  # -------------------------
   # ОГРАНИЧЕНИЕ ПАМЯТИ
   # -------------------------
   # Для оптимизации можно оставить только последние 10 сообщений
   cursor.execute(
       """
       DELETE FROM messages
       WHERE id NOT IN (
           SELECT id FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT 10
       ) AND chat_id = ?
       """,
       (chat_id, chat_id)
   )
   conn.commit()
   await message.answer(response)


# -------------------------
# ЗАПУСК БОТА
# -------------------------


async def main():
   await bot(DeleteWebhook(drop_pending_updates=True))
   await dp.start_polling(bot)
if __name__ == "__main__":
   asyncio.run(main())
#aiogram
#mistral
#mistralai