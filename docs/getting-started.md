# Быстрый старт

## Установка

Рекомендуемый способ (через `uv`):

```bash
uv add "kwork>=0.3.0"
```

Альтернатива (pip):

```bash
pip install "kwork>=0.3.0"
```

Если нужен socks5-прокси:

```bash
pip install "kwork[proxy]>=0.3.0"
```

Задайте `KWORK_LOGIN` и `KWORK_PASSWORD` в окружении процесса. Не храните пароль в коде или истории команд. Для мониторинга нужен `kwork` версии 0.3.0 или новее.

Если `KworkMonitor` не импортируется, проверьте версию в том же окружении: `python -m pip show kwork`. Обновите пакет командой `python -m pip install -U kwork`.

Для запуска файлов из `examples/` нужен [репозиторий](https://github.com/kesha1225/kwork), а не только пакет из PyPI:

```bash
git clone https://github.com/kesha1225/kwork.git
cd kwork
uv run python examples/categories.py
```

## Подключение и контекстный менеджер

Клиент держит сессию и авторизацию, поэтому удобнее работать через `async with`:

```python
import asyncio
import os
from kwork import Kwork


async def main() -> None:
    async with Kwork(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"]) as api:
        me = await api.get_me()
        print(me.username)


asyncio.run(main())
```

## Таймауты и ретраи

В конструкторе можно настроить таймауты и повторные попытки (429/5xx и сетевые ошибки):

```python
import os
from kwork import Kwork

api = Kwork(
    login=os.environ["KWORK_LOGIN"],
    password=os.environ["KWORK_PASSWORD"],
    timeout=30.0,
    retry_max_attempts=3,
    retry_backoff_base=0.5,
    retry_backoff_max=8.0,
    retry_jitter=0.1,
    relogin_on_auth_error=True,
)
```

## Частые операции

Фрагменты ниже выполняйте внутри `async with Kwork(...) as api`.

- [Как узнать ID рубрики и найти проекты по бюджету](projects.md)
- [Как получать новые проекты в Telegram](telegram.md)
- [Как выгрузить заказы в CSV и отслеживать отзывы](orders.md)


### Получить собственный профиль

```python
me = await api.get_me()
```

### Список проектов (биржа)

```python
projects = await api.get_projects(
    categories_ids=[11, 79],
    price_from=1000,
    price_to=50000,
    hiring_from=50,
    page=1,
)
```

### Web-login (куки для `kwork.ru`)

```python
await api.web_login(url_to_redirect="/exchange")
```

Дальше можно выполнять web-действия через `api.web`, например отклик на проект. Детали: [гайд](guide.md).
