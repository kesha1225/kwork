# Kwork API для Python

[![CI](https://github.com/kesha1225/kwork/actions/workflows/ci.yml/badge.svg)](https://github.com/kesha1225/kwork/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/kwork.svg)](https://pypi.org/project/kwork/)
[![Python](https://img.shields.io/pypi/pyversions/kwork.svg)](https://pypi.org/project/kwork/)
[![License](https://img.shields.io/pypi/l/kwork.svg)](https://github.com/kesha1225/kwork/blob/master/LICENSE)
[![Typing](https://img.shields.io/badge/typing-py.typed-informational.svg)](https://peps.python.org/pep-0561/)

Ищите проекты [Kwork](https://kwork.ru/) по бюджету, отслеживайте заказы, диалоги и отзывы. Асинхронный клиент для Python 3.12+ с типами Pydantic, WebSocket-ботом и мониторингом через SQLite.

Unofficial async Python SDK for Kwork: project search, order tracking, messages and review notifications.

- [Как узнать ID рубрики и найти проекты по бюджету](https://kesha1225.github.io/kwork/projects/)
- [Как получать новые проекты в Telegram](https://kesha1225.github.io/kwork/telegram/)
- [Как выгрузить заказы в CSV и отслеживать отзывы](https://kesha1225.github.io/kwork/orders/)

## Доверие и ограничения

- Проект **не является официальным** SDK kwork.ru и не аффилирован с площадкой.
- Часть функций работает через **web-endpoint** `kwork.ru` (а не OpenAPI `api.kwork.ru`) и может ломаться без предупреждения.

## Установка

```bash
uv add "kwork>=0.3.0"
```

или последняя версия:

```bash
uv add git+https://github.com/kesha1225/kwork
```

Альтернатива (pip):

```bash
pip install "kwork>=0.3.0"
```

Если нужен socks5-прокси:

```bash
pip install "kwork[proxy]>=0.3.0"
```

## Быстрый старт

Задайте `KWORK_LOGIN` и `KWORK_PASSWORD` в окружении процесса. Не храните пароль в коде или истории команд. Для мониторинга нужен `kwork` версии 0.3.0 или новее.

```python
import asyncio
import os
from kwork import Kwork

async def main() -> None:
    async with Kwork(
        login=os.environ["KWORK_LOGIN"],
        password=os.environ["KWORK_PASSWORD"],
        timeout=30.0,
        retry_max_attempts=3,
    ) as api:
        me = await api.get_me()
        print(f"{me.username} | {me.free_amount} {me.currency}")

asyncio.run(main())
```

Ещё примеры см. в [examples/](https://github.com/kesha1225/kwork/tree/master/examples) и в [гайде](https://kesha1225.github.io/kwork/guide/).

## Снимок аккаунта исполнителя

Внутри `async with Kwork(...) as api`:

```python
page = await api.get_monitor_page(page=1)
print(page.connects.active_connects)
for order in page.orders:
    print(order.id, order.status, order.unread_tracks)
```

Метод читает одну страницу проектов, диалогов, заказов и откликов четырьмя запросами. Списки могут обновиться между запросами. Переписка не открывается.

## Документация

- [Главная](https://kesha1225.github.io/kwork/)
- [Быстрый старт](https://kesha1225.github.io/kwork/getting-started/)
- [Гайд (подробно)](https://kesha1225.github.io/kwork/guide/)
- [API-справка](https://kesha1225.github.io/kwork/api/)
- [Разработка](https://kesha1225.github.io/kwork/development/)


## События продавца

```python
from kwork import KworkMonitor

async def watch(api):
    async for event in KworkMonitor(api, interval=180):
        print(event.type, event.subject_id)
```

Передайте открытый клиент. Первый опрос запоминает состояние без событий. Для разовой проверки используйте `await monitor.poll()` на том же экземпляре монитора.

## Contributors

- [@iamlostshe](https://github.com/iamlostshe)
