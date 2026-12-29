# Руководство по kwork

`kwork` — асинхронный клиент для **kwork.ru** на базе `aiohttp`.

## Установка {#установка}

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

## Быстрый старт {#быстрый-старт}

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

## API-клиент: `Kwork` / `KworkClient` {#api-клиент-kwork--kworkclient}

```python
from kwork import Kwork  # алиас на KworkClient
```

`KworkClient` объединяет:

- базовый транспорт/ретраи: `KworkAPI` (`source/kwork/api.py`)
- автосгенерированные методы из `docs/openapi.json`: `OpenAPIMethodsMixin`
- дополнительные методы, найденные в APK: `APKExtraMethodsMixin`
- web-клиент для `kwork.ru`: `api.web` + `await api.web_login(...)`
- несколько удобных высокоуровневых методов, например `get_me()`, `get_projects()` и т.д.

### Частые методы

Эти методы возвращают pydantic-модели из `kwork.schema`:

- `get_me()` -> `Actor`
- `get_user(user_id)` -> `User`
- `get_categories()` -> `list[ParentCategory]`
- `get_projects(...)` -> `list[WantWorker]`
- `get_connects()` -> `Connects`

И сырые методы, которые возвращают `dict`:

- `send_message(user_id, text)`
- `get_notifications()`
- `get_worker_orders()`, `get_payer_orders()`

Полный список см. в `source/kwork/client.py`.

### Низкоуровневые запросы

Если удобного метода нет, можно вызвать endpoint напрямую:

```python
data = await api.request("post", "projects", use_token=True, categories="11,79")
```

Запрос с body отправляет настоящее сообщение. Укажите ID получателя только после проверки текста:

```python
data = await api.request_with_body(
    "inboxCreate",
    use_token=True,
    retry=False,
    user_id=123,
    body={"text": "Привет!"},
)
```

Multipart (шаблон: замените имя метода, поля и путь на реальные):

```python
data = await api.request_multipart(
    "someUploadEndpoint",
    use_token=True,
    fields={"foo": "bar"},
    files={"file": "/path/to/file.png"},
)
```

## Проекты (биржа): получить список {#проекты-биржа-получить-список}

```python
projects = await api.get_projects(
    categories_ids=[11, 79],
    price_from=1000,
    price_to=50000,
    hiring_from=50,
    page=1,
)
print("projects:", len(projects))
```

## Отклик на проект (web-flow как в браузере) {#отклик-на-проект-web-flow-как-в-браузере}

Почему это отдельный раздел:

- “mobile API” (`api.kwork.ru`) не содержит стабильной публичной ручки “создать отклик на бирже”.
- Официальное приложение/сайт делает отклик через web-страницы `kwork.ru` (WebView + XHR).

В библиотеке это реализовано так же, как в мобильном приложении:

1. `POST /getWebAuthToken` на `api.kwork.ru` (с mobile token) возвращает одноразовую ссылку `login-by-token`
2. переход по ней выставляет web-cookie для `kwork.ru`
3. дальше выполняется browser-like цепочка запросов для `/new_offer?...` и финальный `POST /api/offer/createoffer`

[Пример отклика](https://github.com/kesha1225/kwork/blob/master/examples/web_exchange_offer.py) по умолчанию показывает текст и условия локально. Подготовьте файл `offer.txt` в UTF-8 (от 150 символов), замените ID, цену, срок и название:

```bash
uv run python examples/web_exchange_offer.py --project 123 --price 5000 --days 3 --title 'Название услуги' --description offer.txt
```

Только флаг `--send` отправляет реальный отклик и может потратить коннекты. После ошибки проверьте отклики на сайте перед повторной отправкой. Веб-метод не входит в OpenAPI и может измениться без предупреждения.

## Бот: `KworkBot` {#бот-kworkbot}

`KworkBot` наследуется от `KworkClient` и слушает события через WebSocket:
`wss://notice.kwork.ru/ws/public/{channel}`.

Следующий код отправляет настоящие ответы. Для запуска ботов из `examples/` дополнительно задайте `KWORK_AUTO_REPLY=yes`.

```python
import asyncio
import os
from kwork import KworkBot
from kwork.schema import Message


bot = KworkBot(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"])


@bot.message_handler(on_start=True)
async def welcome(message: Message) -> None:
    await message.answer_simulation("Здравствуйте!")


@bot.message_handler(text_contains="бот")
async def bot_request(message: Message) -> None:
    await message.answer_simulation("Вам нужен бот?")


@bot.message_handler()
async def fallback(message: Message) -> None:
    await message.fast_answer("Спасибо за сообщение!")


asyncio.run(bot.run())
```

## Прокси и "Подтвердите, что вы не робот" {#прокси-и-подтвердите-что-вы-не-робот}

Иногда `kwork.ru`/`api.kwork.ru` может отвечать антибот-сообщением вида:
`"Подтвердите, что вы не робот"`.

Остановите опрос и пройдите проверку на сайте Kwork.

### Как включить прокси

1. Установите дополнительную зависимость:

```bash
pip install "kwork[proxy]>=0.3.0"
```

2. Передайте прокси клиенту или боту:

```python
import os
from kwork import Kwork

api = Kwork(
    login=os.environ["KWORK_LOGIN"],
    password=os.environ["KWORK_PASSWORD"],
    proxy="socks5://127.0.0.1:1080",
)
```

## Ошибки и ретраи {#ошибки-и-ретраи}

Исключения лежат в `source/kwork/exceptions.py`:

- `KworkException` — базовая ошибка
- `KworkHTTPException` — HTTP-ошибка (полезные поля: `status`, `endpoint`, `response_text`, `response_json`)
- `KworkRetryExceeded` — закончились попытки ретрая

Ретраи настраиваются в конструкторе:

```python
import os
from kwork import Kwork

api = Kwork(
    login=os.environ["KWORK_LOGIN"],
    password=os.environ["KWORK_PASSWORD"],
    retry_max_attempts=3,
    retry_backoff_base=0.5,
    retry_backoff_max=8.0,
    retry_jitter=0.1,
    relogin_on_auth_error=True,
)
```

## Примеры {#примеры}

Папка `examples/`:

- `examples/api.py` — базовая работа с API
- `examples/dialogs.py` — сводки диалогов на первой странице
- `examples/projects_monitor.py` — мониторинг проектов
- `examples/bot.py`, `examples/auto_reply_bot.py` — боты
- `examples/web_exchange_offer.py` — web-авторизация + отклик на бирже

- [Как узнать ID рубрики и найти проекты по бюджету](projects.md)
- [Как получать новые проекты в Telegram](telegram.md)
- [Как выгрузить заказы в CSV и отслеживать отзывы](orders.md)

## Разработка {#разработка}

[Проверки и сборка документации](development.md).
