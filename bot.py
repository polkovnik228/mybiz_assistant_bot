import os
import time
import logging
import telebot
import openai
from dotenv import load_dotenv

# -------------------- Настройка --------------------
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("MODEL", "gpt-4o-mini")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "300"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))

if not TELEGRAM_TOKEN or not OPENAI_API_KEY:
    raise SystemExit("Ошибка: TELEGRAM_TOKEN или OPENAI_API_KEY не установлены в .env")

# Логирование
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

bot = telebot.TeleBot(TELEGRAM_TOKEN)
openai.api_key = OPENAI_API_KEY

# Память диалога
conversations = {}
SYSTEM_PROMPT = (
    "Ты — помощник для владельцев малого бизнеса. "
    "Отвечай по делу, давай практические советы. "
    "По юридическим/финансовым вопросам добавляй: 'это общая информация; проконсультируйтесь с профессионалом'."
)


def split_text(text, chunk_size=4000):
    """Разбиваем длинный текст на части для Telegram"""
    chunks = []
    while len(text) > chunk_size:
        idx = text.rfind("\n", 0, chunk_size)
        if idx == -1:
            idx = chunk_size
        chunks.append(text[:idx])
        text = text[idx:].lstrip()
    if text:
        chunks.append(text)
    return chunks


def get_session(chat_id):
    if chat_id not in conversations:
        conversations[chat_id] = [{"role": "system", "content": SYSTEM_PROMPT}]
    return conversations[chat_id]


# -------------------- Команды бота --------------------
@bot.message_handler(commands=["start"])
def start_handler(message):
    chat_id = message.chat.id
    conversations.pop(chat_id, None)
    bot.send_message(chat_id, "Привет! Я твой бизнес-ассистент. Задай мне вопрос.")


@bot.message_handler(commands=["clear"])
def clear_handler(message):
    chat_id = message.chat.id
    conversations.pop(chat_id, None)
    bot.send_message(chat_id, "История очищена.")


# -------------------- Обработка сообщений --------------------
@bot.message_handler(func=lambda m: True, content_types=["text"])
def handle_message(message):
    chat_id = message.chat.id
    user_text = message.text.strip()
    logging.info(f"Сообщение от {chat_id}: {user_text}")

    session = get_session(chat_id)
    session.append({"role": "user", "content": user_text})

    bot.send_chat_action(chat_id, "typing")

    try:
        resp = openai.ChatCompletion.create(
            model=MODEL,
            messages=session,
            max_tokens=MAX_TOKENS,
            temperature=TEMPERATURE
        )
        answer = resp['choices'][0]['message']['content'].strip()
        session.append({"role": "assistant", "content": answer})

        for chunk in split_text(answer):
            bot.send_message(chat_id, chunk)

    except Exception as e:
        logging.exception("Ошибка OpenAI API")
        bot.send_message(chat_id, f"Произошла ошибка: {e}")


# -------------------- Запуск бота --------------------
if __name__ == "__main__":
    logging.info("Бот запущен")
    while True:
        try:
            bot.polling(none_stop=True)
        except Exception as e:
            logging.exception("Polling crashed, перезапуск через 5 секунд")
            time.sleep(5)
