---
title: Как узнать ID категории Kwork и найти проекты на Python
description: Получите список рубрик Kwork через get_categories(), выберите подкатегории и отфильтруйте проекты биржи по бюджету и поисковой строке.
---
# Как узнать ID категории Kwork и найти проекты

Выполните [быстрый старт](getting-started.md). Внутри `async with Kwork(...) as api` запросите дерево рубрик. ID родительских категорий и подкатегорий выводятся отдельно:

```python
for parent in await api.get_categories():
    print(parent.id, parent.name)
    for sub in parent.subcategories or []:
        print('  ', sub.id, sub.name)
```

[Готовый скрипт](https://github.com/kesha1225/kwork/blob/master/examples/categories.py) выводит дерево и ищет проекты в первых трёх подкатегориях разработки.

## Поиск по бюджету и ключевому слову

```python
projects = await api.get_projects(
    categories_ids=["all"], query="Python", price_from=5000, page=1,
)
for project in projects:
    print(project.id, project.title, project.price, project.offers)
```

- `["all"]` — все рубрики. Передавайте список, не строку `"all"`.
- `[11, 79]` — пример списка ID. Подставьте значения из дерева.
- `[]` — избранные рубрики.

Для следующей страницы увеличьте `page`. Выдача меняется между запросами: при объединении страниц сверяйте `project.id`. Число предложений в `project.offers` может отсутствовать — это не ноль.

[Получать уведомления о новых проектах в Telegram](telegram.md)
