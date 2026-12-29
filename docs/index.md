# Kwork API для Python

Неофициальный асинхронный клиент для **Kwork** на Python 3.12 и новее. Позволяет искать проекты, отправлять отклики и получать сообщения.

- [Как узнать ID рубрики и найти проекты по бюджету](projects.md)
- [Как получать новые проекты в Telegram](telegram.md)
- [Как выгрузить заказы в CSV и отслеживать отзывы](orders.md)

## Установка

```bash
pip install "kwork>=0.3.0"
```

## Возможности

- Запросы к `api.kwork.ru` через клиент `Kwork`
- Авторизация на `kwork.ru` через `/getWebAuthToken` для работы с веб-версией
- WebSocket-события и боты (`KworkBot`)
- `await api.get_monitor_page()` — проекты, коннекты, диалоги, заказы и отклики исполнителя
- Типизированные модели (`pydantic`)

## Быстрый старт

Задайте `KWORK_LOGIN` и `KWORK_PASSWORD` в окружении процесса. Не храните пароль в коде или истории команд. Для мониторинга нужен `kwork` версии 0.3.0 или новее.

Пример выводит имя пользователя, доступный баланс и валюту.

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

## Что дальше

- [Быстрый старт](getting-started.md): установка, логин, типовые операции
- [Руководство](guide.md): поиск проектов, отклики, боты и прокси
- [API-справка](api.md): автогенерируемая справка по публичным объектам
- [Разработка](development.md): локальные проверки и принципы

## События продавца

`KworkMonitor` сравнивает первые страницы лент и выдаёт изменения через асинхронный итератор. Работает независимо от `KworkBot` и не требует WebSocket.
