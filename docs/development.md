# Разработка

## Локальные проверки

```bash
uv sync --locked --group dev --group docs
uv run ruff check .
uv run basedpyright
uv run basedpyright examples
uv run pytest
```

## Документация (MkDocs)

Документация лежит в `docs/` и собирается в статический сайт через MkDocs.

Локальный предпросмотр:

```bash
uv run --group docs mkdocs serve
```

Сборка:

```bash
uv run --group docs mkdocs build --strict
```

## Выпуск на PyPI

Обновите `version` в `pyproject.toml`, выполните `uv lock` и добавьте заголовок `## X.Y.Z` в `CHANGELOG.md`. После проверок поставьте тег `vX.Y.Z` на проверенный коммит `master`. При отправке тега workflow Publish сверяет версию, запускает тесты, собирает wheel и sdist, проверяет импорт из wheel и публикует пакет с секретом `PYPI_API_TOKEN`. Для повторного запуска выберите тот же тег, не ветку. Опубликованные файлы нельзя заменить.
