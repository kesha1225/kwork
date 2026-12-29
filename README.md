# kwork

[![CI](https://github.com/kesha1225/kwork/actions/workflows/ci.yml/badge.svg)](https://github.com/kesha1225/kwork/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/kwork.svg)](https://pypi.org/project/kwork/)
[![Python](https://img.shields.io/pypi/pyversions/kwork.svg)](https://pypi.org/project/kwork/)
[![License](https://img.shields.io/pypi/l/kwork.svg)](https://github.com/kesha1225/kwork/blob/master/LICENSE)
[![Typing](https://img.shields.io/badge/typing-py.typed-informational.svg)](https://peps.python.org/pep-0561/)

Асинхронная, типизированная Python-библиотека для работы с [kwork.ru](https://kwork.ru/) (aiohttp + Pydantic).

## Доверие и ограничения

- Проект **не является официальным** SDK kwork.ru и не аффилирован с площадкой.
- Часть функций работает через **web-endpoint** `kwork.ru` (а не OpenAPI `api.kwork.ru`) и может ломаться без предупреждения.

## Установка

```bash
uv add kwork
```

или последняя версия:

```bash
uv add git+https://github.com/kesha1225/kwork
```

Альтернатива (pip):

```bash
pip install kwork
```

Если нужен socks5-прокси:

```bash
pip install "kwork[proxy]"
```

## Быстрый старт

```python
import asyncio
from kwork import Kwork

async def main() -> None:
    async with Kwork(
        login="login",
        password="password",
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


## Contributors

- [@iamlostshe](https://github.com/iamlostshe)

## События продавца

```python
from kwork import KworkMonitor

async def watch(api):
    async for event in KworkMonitor(api, interval=180):
        print(event.type, event.subject_id)
```

Передайте открытый клиент. Первый опрос запоминает состояние без событий. Для разовой проверки используйте `await monitor.poll()` на том же экземпляре монитора.
