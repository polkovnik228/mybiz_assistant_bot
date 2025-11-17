import os
import time
import logging
from dotenv import load_dotenv
import telebot
from openai import OpenAI

# -------------------- Настройка --------------------
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("MODEL", "gpt-4o-mini")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "1500"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))

if not TELEGRAM_TOKEN or not OPENAI_API_KEY:
    raise SystemExit("Ошибка: TELEGRAM_TOKEN или OPENAI_API_KEY не установлены в .env")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

bot = telebot.TeleBot(TELEGRAM_TOKEN)
try:
    client = OpenAI(api_key=OPENAI_API_KEY)
except TypeError as e:
    logging.exception("Ошибка при инициализации OpenAI клиента")
    raise SystemExit(
        "Ошибка инициализации OpenAI клиента. Скорее всего конфликт зависимостей (httpx).\n"
        "Выполните: python3 -m pip install --upgrade openai httpx\n"
        "Если ошибка сохраняется: python3 -m pip install --force-reinstall 'openai>=1.12.0' 'httpx>=0.27.0'"
    )

conversations = {}

SYSTEM_PROMPT = (
    "Ты — помощник для владельцев малого бизнеса. "
    "Отвечай по делу, давай практические советы. "
    "По юридическим/финансовым вопросам добавляй: 'это общая информация; проконсультируйтесь с профессионалом'."
)


def split_text(text, chunk_size=4000):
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

# -------------------- Команды --------------------
@bot.message_handler(commands=["start"])
def start_handler(message):
    chat_id = message.chat.id
    conversations.pop(chat_id, None)
    bot.send_message(chat_id, "Привет! Я твой бизнес-ассистент. Задай вопрос.")


@bot.message_handler(commands=["clear"])
def clear_handler(message):
    chat_id = message.chat.id
    conversations.pop(chat_id, None)
    bot.send_message(chat_id, "История диалога очищена.")


@bot.message_handler(commands=["examples"])
def examples_handler(message):
    examples_text = (
        "Вот примеры вопросов, которые ты можешь задать:\n\n"
        "💼 *Бизнес-задачи*\n"
        "• Как улучшить продажи маленького магазина?\n"
        "• Какие маркетинговые каналы лучше использовать для малого бизнеса?\n\n"
        "📈 *Маркетинг*\n"
        "• Как продвигать продукт без большого бюджета?\n"
        "• Как определить свою целевую аудиторию?\n\n"
        "💰 *Финансы*\n"
        "• Как рассчитать стоимость услуги?\n"
        "• Как оптимизировать расходы компании? (это общая информация; проконсультируйтесь с профессионалом)\n\n"
        "👥 *Команда*\n"
        "• Как мотивировать сотрудников?\n"
        "• Как распределять обязанности в маленькой команде?\n\n"
        "⚙️ *Тестовые запросы для проверки бота*\n"
        "• Напиши краткую стратегию запуска продукта за 30 дней\n"
        "• Составь список из 5 идей для SMM с бюджетом 100$ в месяц\n\n"
        "Задай любой из этих вопросов или напиши свой!"
    )

    for chunk in split_text(examples_text):
        bot.send_message(message.chat.id, chunk, parse_mode="Markdown")

# -------------------- Новые команды --------------------
def create_business_command_handler(command_name, prompt_intro):
    @bot.message_handler(commands=[command_name])
    def handler(message):
        chat_id = message.chat.id
        session = get_session(chat_id)
        user_prompt = f"{prompt_intro}"
        session.append({"role": "user", "content": user_prompt})
        bot.send_chat_action(chat_id, "typing")
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=session,
                max_tokens=MAX_TOKENS,
                temperature=TEMPERATURE
            )
            answer = resp.choices[0].message.content.strip()
            session.append({"role": "assistant", "content": answer})
            for chunk in split_text(answer):
                bot.send_message(chat_id, chunk)
        except Exception as e:
            logging.exception(f"Ошибка OpenAI API при команде /{command_name}")
            bot.send_message(chat_id, f"Произошла ошибка: {e}")

# Добавляем команды
create_business_command_handler("plan", "Составь пошаговый план запуска нового продукта или проекта.")
create_business_command_handler("ideas", "Сгенерируй несколько идей для малого бизнеса или продукта.")
create_business_command_handler("strategy", "Разработай краткую стратегию развития малого бизнеса на 30-90 дней.")
create_business_command_handler("cashflow", "Объясни, как рассчитать и оптимизировать денежный поток (cash flow) для малого бизнеса.")
create_business_command_handler("smm", "Предложи идеи для продвижения в социальных сетях (SMM) для малого бизнеса.")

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
        resp = client.chat.completions.create(
            model=MODEL,
            messages=session,
            max_tokens=MAX_TOKENS,
            temperature=TEMPERATURE
        )

        answer = resp.choices[0].message.content.strip() if resp.choices else None
        if answer:
            session.append({"role": "assistant", "content": answer})
            for chunk in split_text(answer):
                bot.send_message(chat_id, chunk)
        else:
            bot.send_message(chat_id, "Произошла ошибка: пустой ответ от API")

    except Exception as e:
        logging.exception("Ошибка OpenAI API")
        bot.send_message(chat_id, f"Произошла ошибка: {e}")

# -------------------- Установка команд в меню --------------------
def ensure_commands():
    try:
        bot.set_my_commands([
            ("start", "Начать работу"),
            ("clear", "Очистить историю"),
            ("examples", "Примеры вопросов"),
            ("plan", "План запуска проекта"),
            ("ideas", "Идеи для бизнеса"),
            ("strategy", "Стратегия развития"),
            ("cashflow", "Денежный поток"),
            ("smm", "SMM идеи")
        ])
    except Exception:
        logging.exception("Не удалось установить команды бота")

# -------------------- Запуск --------------------
if __name__ == "__main__":
    logging.info("Бот запущен")
    ensure_commands()
    try:
        while True:
            try:
                bot.polling(none_stop=True)
            except Exception:
                logging.exception("Polling crashed, перезапуск через 5 секунд")
                time.sleep(5)
    except KeyboardInterrupt:
        logging.info("Остановка бота по Ctrl+C")
