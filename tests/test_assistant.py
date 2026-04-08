# Импортируем sqlite для теста с временной базой данных.
import sqlite3
# Импортируем Mock для проверки вызовов зависимостей.
from unittest.mock import Mock

# Импортируем pytest для маркеров и параметризации.
import pytest

from app.assistant import (
    ASK_HINT_TEXT,
    HELP_TEMPLATE,
    START_TEXT,
    STATUS_HINT_TEXT,
    UNKNOWN_TEXT,
    # Импортируем функцию реального вызова OpenRouter.
    ask_openrouter,
    # Импортируем функцию сборки промпта для LLM.
    build_ask_prompt,
    # Импортируем функцию возврата help-текста.
    build_help_text,
    # Импортируем функцию форматирования статуса заказа.
    build_status_text,
    # Импортируем функцию чтения статуса из БД.
    get_order_status_from_db,
    # Импортируем функцию парсинга команды.
    parse_command,
    # Импортируем функцию обработки пользовательского текста.
    process_user_text,
    # Импортируем функцию валидации структуры БД.
    validate_orders_db,
)


# Помечаем тест как unit.
@pytest.mark.unit
# Запускаем тест с набором входных данных.
@pytest.mark.parametrize(
    # Описываем имена параметров для параметризации.
    ("message_text", "expected_command", "expected_argument"),
    # Передаем набор кейсов для проверки.
    [
        # Кейс с командой /start без аргумента.
        ("/start", "/start", ""),
        # Кейс с командой /help и хвостовыми пробелами.
        ("/help   ", "/help", ""),
        # Кейс с корректной командой /status и id заказа.
        ("/status A-1001", "/status", "A-1001"),
        # Кейс с командой /ask и текстом вопроса.
        ("/ask Где мой заказ?", "/ask", "Где мой заказ?"),
        # Кейс с лишними пробелами до и после аргумента.
        ("   /status   42   ", "/status", "42"),
        # Кейс с пустой строкой.
        ("", "", ""),
    ],
)
# Определяем тест функции parse_command.
def test_parse_command_values(
    # Принимаем входной текст сообщения.
    message_text: str,
    # Принимаем ожидаемую команду.
    expected_command: str,
    # Принимаем ожидаемый аргумент команды.
    expected_argument: str,
# Указываем, что функция ничего не возвращает.
) -> None:
    # Сверяем результат парсинга с ожидаемыми значениями.
    assert parse_command(message_text) == (expected_command, expected_argument)


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест поведения команды /start.
def test_process_user_text_start() -> None:
    # Создаем мок сервиса статусов заказов.
    get_order_status = Mock()
    # Создаем мок LLM-клиента.
    ask_llm = Mock()

    # Вызываем обработчик текста с командой /start.
    response = process_user_text("/start", get_order_status, ask_llm)

    # Проверяем, что сервис заказов не вызывался.
    get_order_status.assert_not_called()
    # Проверяем, что LLM не вызывался.
    ask_llm.assert_not_called()
    # Проверяем, что вернулся правильный текст приветствия.
    assert response == START_TEXT


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест команды /status с переданным id заказа.
def test_process_user_text_status_returns_order_status(order_id: str, order_status: str) -> None:
    # Создаем мок сервиса статусов с заранее известным ответом.
    get_order_status = Mock(return_value=order_status)
    # Создаем мок LLM-клиента.
    ask_llm = Mock()

    # Вызываем обработчик текста с командой /status.
    response = process_user_text(f"/status {order_id}", get_order_status, ask_llm)

    # Проверяем, что сервис заказов вызван ровно один раз с нужным id.
    get_order_status.assert_called_once_with(order_id)
    # Проверяем, что LLM не вызывался.
    ask_llm.assert_not_called()
    # Проверяем корректность итогового текста ответа.
    assert response == f"Заказ {order_id}: {order_status}"


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест команды /status без id заказа.
def test_process_user_text_status_without_order_id() -> None:
    # Создаем мок сервиса статусов.
    get_order_status = Mock()
    # Создаем мок LLM-клиента.
    ask_llm = Mock()

    # Вызываем обработчик текста только с командой /status.
    response = process_user_text("/status", get_order_status, ask_llm)

    # Проверяем, что сервис заказов не вызывался.
    get_order_status.assert_not_called()
    # Проверяем, что LLM не вызывался.
    ask_llm.assert_not_called()
    # Проверяем, что возвращается подсказка по формату команды.
    assert response == STATUS_HINT_TEXT


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест для неизвестной команды.
def test_unknown_command_returns_help_hint() -> None:
    # Создаем мок сервиса статусов.
    get_order_status = Mock()
    # Создаем мок LLM-клиента.
    ask_llm = Mock()

    # Вызываем обработчик с неизвестной командой.
    response = process_user_text("/something", get_order_status, ask_llm)

    # Проверяем, что сервис заказов не вызывался.
    get_order_status.assert_not_called()
    # Проверяем, что LLM не вызывался.
    ask_llm.assert_not_called()
    # Проверяем, что пользователь получает подсказку на /help.
    assert response == UNKNOWN_TEXT


# Помечаем тест как регрессионный.
@pytest.mark.regression
# Определяем тест-слепок help-шаблона.
def test_help_template_regression_snapshot() -> None:
    # Проверяем неизменность константы HELP_TEMPLATE.
    assert HELP_TEMPLATE == (
        # Первая строка help-сообщения.
        "Доступные команды:\n"
        # Описание команды /start.
        "/start - регистрация пользователя\n"
        # Описание команды /help.
        "/help - список команд\n"
        # Описание команды /status.
        "/status <order_id> - статус заказа\n"
        # Описание команды /ask.
        "/ask <вопрос> - вопрос к ИИ\n"
    )

    # Проверяем, что build_help_text возвращает тот же шаблон.
    assert build_help_text() == HELP_TEMPLATE


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест функции форматирования статуса заказа.
def test_build_status_text(order_id: str, order_status: str) -> None:
    # Проверяем формат ответа для заказа A-1001 со статусом "Отправлен".
    assert build_status_text(order_id, order_status) == "Заказ A-1001: Отправлен"


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест использования LLM при команде /ask.
def test_process_user_text_ask_uses_llm(mock_openai) -> None:
    # Настраиваем ответ pytest-mockllm для OpenAI-совместимого клиента.
    mock_openai.add_response("Ваш заказ уже в пути.")
    # Создаем мок сервиса статусов.
    get_order_status = Mock()

    # Создаем функцию, которая вызывает реальный OpenRouter-клиент через OpenAI SDK.
    def ask_llm(question):
        # Передаем фиктивный ключ, потому что сетевой вызов будет перехвачен mock_openai.
        return ask_openrouter(user_question=question, api_key="fake-key", model="gpt-4o")

    # Вызываем обработчик с командой /ask и вопросом.
    response = process_user_text("/ask Где мой заказ?", get_order_status, ask_llm)

    # Проверяем, что сервис заказов не использовался.
    get_order_status.assert_not_called()
    # Проверяем, что LLM-вызов действительно произошел через pytest-mockllm.
    assert mock_openai.call_count == 1
    # Проверяем, что в вызове использовалась ожидаемая модель.
    assert mock_openai.last_call["model"] == "gpt-4o"
    # Проверяем, что в ответ возвращается результат LLM.
    assert response == "Ваш заказ уже в пути."


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест команды /ask без текста вопроса.
def test_process_user_text_ask_without_text() -> None:
    # Создаем мок сервиса статусов.
    get_order_status = Mock()
    # Создаем мок LLM-клиента.
    ask_llm = Mock()

    # Вызываем обработчик только с /ask.
    response = process_user_text("/ask", get_order_status, ask_llm)

    # Проверяем, что сервис заказов не использовался.
    get_order_status.assert_not_called()
    # Проверяем, что LLM не вызывался.
    ask_llm.assert_not_called()
    # Проверяем возврат текстовой подсказки по команде /ask.
    assert response == ASK_HINT_TEXT


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест нормализации пробелов в промпте для LLM.
def test_build_ask_prompt_strips_whitespace() -> None:
    # Проверяем, что хвост промпта содержит вопрос без лишних пробелов.
    assert build_ask_prompt("   Нужна помощь по оплате   ").endswith(
        # Ожидаемый нормализованный хвост строки.
        "Вопрос клиента: Нужна помощь по оплате"
    )


# Помечаем тест как unit.
@pytest.mark.unit
# Определяем тест валидации БД и чтения статуса заказа.
def test_validate_orders_db_and_read_status(tmp_path) -> None:
    # Формируем путь к временной базе данных.
    db_path = tmp_path / "orders.db"
    # Открываем соединение с временной SQLite БД.
    with sqlite3.connect(db_path) as conn:
        # Создаем таблицу orders.
        conn.execute(
            # SQL-схема таблицы заказов.
            """
            CREATE TABLE orders (
                order_id TEXT PRIMARY KEY,
                status TEXT NOT NULL
            )
            """
        )
        # Заполняем таблицу 10 демонстрационными заказами.
        conn.executemany(
            # SQL для пакетной вставки данных.
            "INSERT INTO orders(order_id, status) VALUES (?, ?)",
            # Набор строк для вставки.
            [
                ("A-1001", "Создан"),
                ("A-1002", "Оплачен"),
                ("A-1003", "Передан в сборку"),
                ("A-1004", "Собран"),
                ("A-1005", "Передан в доставку"),
                ("A-1006", "В пути"),
                ("A-1007", "Ожидает в пункте выдачи"),
                ("A-1008", "Доставлен"),
                ("A-1009", "Отменен"),
                ("A-1010", "Возврат оформлен"),
            ],
        )
        # Фиксируем изменения в БД.
        conn.commit()

    # Проверяем, что структура БД валидна.
    validate_orders_db(str(db_path))
    # Повторно подключаемся для подсчета числа строк.
    with sqlite3.connect(db_path) as conn:
        # Получаем количество записей в таблице orders.
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]

    # Запрашиваем статус существующего заказа.
    existing = get_order_status_from_db("A-1001", str(db_path))
    # Запрашиваем статус несуществующего заказа.
    missing = get_order_status_from_db("A-9999", str(db_path))

    # Проверяем, что в таблице ровно 10 строк.
    assert count == 10
    # Проверяем статус для существующего заказа.
    assert existing == "Создан"
    # Проверяем значение для отсутствующего заказа.
    assert missing == "Не найден"
