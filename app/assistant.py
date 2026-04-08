import os
import asyncio
import sqlite3


HELP_TEMPLATE = (
    "Доступные команды:\n"
    "/start - регистрация пользователя\n"
    "/help - список команд\n"
    "/status <order_id> - статус заказа\n"
    "/ask <вопрос> - вопрос к ИИ\n"
)
START_TEXT = "Привет! Я бот поддержки заказов."
UNKNOWN_TEXT = "Неизвестная команда. Напиши /help"
ASK_HINT_TEXT = "Задай вопрос: /ask <текст вопроса>"
STATUS_HINT_TEXT = "Укажи номер заказа: /status <order_id>"
DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "orders.db")

def load_env_file(env_path=".env"):
    if not os.path.exists(env_path):
        return

    with open(env_path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def validate_orders_db(db_path):
    if not os.path.exists(db_path):
        raise ValueError(f"Orders DB file not found: {db_path}")

    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='orders'"
        ).fetchone()
    if not row:
        raise ValueError("Orders DB is invalid: table 'orders' not found")


def get_order_status_from_db(order_id, db_path):
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT status FROM orders WHERE order_id = ?",
            (order_id,),
        ).fetchone()
    if not row:
        return "Не найден"
    return row[0]


def parse_command(text):
    cleaned = (text or "").strip()
    if not cleaned:
        return "", ""

    parts = cleaned.split(maxsplit=1)
    command = parts[0].lower()
    argument = parts[1].strip() if len(parts) > 1 else ""
    return command, argument


def build_help_text():
    return HELP_TEMPLATE


def build_status_text(order_id, status):
    return f"Заказ {order_id}: {status}"


def build_ask_prompt(user_question):
    return (
        "Ты оператор поддержки интернет-магазина.\n"
        "Отвечай кратко и по делу, на русском языке.\n"
        f"Вопрос клиента: {user_question.strip()}"
    )


def ask_openrouter(
    user_question,
    api_key,
    model="z-ai/glm-5",
    site_url="https://example.local",
    app_name="test-mocks-bot",
):
    from openai import OpenAI

    prompt = build_ask_prompt(user_question)
    client = OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1",
    )
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        extra_headers={
            "HTTP-Referer": site_url,
            "X-Title": app_name,
        },
    )

    if not response.choices:
        raise ValueError("OpenRouter returned empty choices list")

    content = response.choices[0].message.content
    if not isinstance(content, str) or not content.strip():
        raise ValueError("OpenRouter returned empty content")
    return content.strip()


def process_user_text(text, get_order_status, ask_llm):
    command, argument = parse_command(text)

    if command == "/start":
        return START_TEXT
    elif command == "/help":
        return build_help_text()
    elif command == "/status":
        if not argument:
            return STATUS_HINT_TEXT
        status = get_order_status(argument)
        return build_status_text(argument, status)
    elif command == "/ask":
        if not argument:
            return ASK_HINT_TEXT
        return ask_llm(argument)

    return UNKNOWN_TEXT


def build_router(get_order_status, ask_llm):
    from aiogram import Router
    from aiogram.types import Message

    router = Router()

    @router.message()
    async def handle_all_messages(message: Message):
        answer = await asyncio.to_thread(
            process_user_text,
            message.text or "",
            get_order_status,
            ask_llm,
        )
        await message.answer(answer)

    return router


async def run_bot():
    from aiogram import Bot, Dispatcher

    load_env_file(".env")

    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    openrouter_model = os.getenv("OPENROUTER_MODEL", "z-ai/glm-5").strip()
    app_url = os.getenv("OPENROUTER_SITE_URL", "https://example.local").strip()
    app_name = os.getenv("APP_NAME", "test-mocks-bot").strip()
    db_path = os.getenv("ORDERS_DB_PATH", DEFAULT_DB_PATH).strip()
    if not telegram_token:
        raise ValueError("TELEGRAM_BOT_TOKEN is not set")
    if not openrouter_key:
        raise ValueError("OPENROUTER_API_KEY is not set")

    validate_orders_db(db_path)

    def get_order_status(order_id):
        return get_order_status_from_db(order_id, db_path)

    def ask_llm(user_question):
        return ask_openrouter(
            user_question=user_question,
            api_key=openrouter_key,
            model=openrouter_model,
            site_url=app_url,
            app_name=app_name,
        )

    bot = Bot(token=telegram_token)
    dp = Dispatcher()
    dp.include_router(build_router(get_order_status, ask_llm))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(run_bot())
