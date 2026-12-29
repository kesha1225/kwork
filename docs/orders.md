---
title: Заказы Kwork в CSV, сообщения и отзывы через Python API
description: Выгрузите заказы исполнителя Kwork в CSV, проверьте непрочитанные сообщения и настройте мониторинг отзывов с сохранением состояния в SQLite.
---
# Как выгрузить заказы Kwork в CSV

Настройте [доступ к Kwork](getting-started.md). Из корня репозитория запустите [export_orders.py](https://github.com/kesha1225/kwork/blob/master/examples/export_orders.py):

```bash
uv run python examples/export_orders.py > orders.csv
```

Выберите новое имя файла: `>` перезапишет существующий файл. Результат — первая страница заказов исполнителя с колонками `id,status,price,unread_tracks`. Пустое поле означает, что значение не получено. Цена заказа не подтверждает выплату. Храните CSV вне общедоступных каталогов.

## Где смотреть непрочитанные сообщения

Внутри `async with Kwork(...) as api`:

```python
page = await api.get_monitor_page(page=1)
for order in page.orders:
    if order.unread_tracks:
        print("Заказ", order.id, order.unread_tracks)
for dialog in page.dialogs:
    if dialog.unread_count or dialog.unread:
        print("Личный диалог", dialog.user_id)
```

Это разные ленты. Чтобы получить следующую страницу, вызовите `get_monitor_page(page=2)`. Пустая страница заказов не означает, что закончились диалоги.

## Как отслеживать отзывы и записи заказа

```python
from kwork import KworkMonitor

monitor = KworkMonitor(api, feedback=True, state_path="seller.sqlite3")
async for event in monitor:
    if event.type.startswith(("review.", "rating.", "order.track")):
        print(event.type, event.subject_id)
```

Первый снимок не вызывает событий. SQLite хранит в том числе тексты сообщений и отзывов: используйте закрытый каталог и отдельный файл для каждого аккаунта и режима. [Ограничения опроса и доставки](api.md).
