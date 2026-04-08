import pytest


@pytest.fixture
def chat_id() -> int:
    return 777000


@pytest.fixture
def order_id() -> str:
    return "A-1001"


@pytest.fixture
def order_status() -> str:
    return "Отправлен"
