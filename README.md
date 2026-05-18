# FastLua

```bash
docker compose up --build -d
```

## API & Логи

После запуска Swagger доступен по адресу: [http://localhost:8000/docs](http://localhost:8000/docs)

Для мониторинга работы агентов:

```bash
docker compose logs agents -f
```

## Выбор модели

По умолчанию используется `gemma4:e4b`.
Если памяти не хватает - `gemma4:e2b`.

## Evaluations

Для запуска автоматизированных тестов и оценки качества кода в [src/evals/datasets.py](src/evals/datasets.py):

1. Укажите `GOOGLE_API_KEY` в `.env` (или поменяйте провайдера в [src/evals/datasets.py](src/evals/datasets.py)).
2. Запустите:

```bash
python -m src.evals.datasets
```

## Observability

Интеграция с [Pydantic Logfire](https://pydantic.dev/logfire) для трейсинга агентов.

1. Добавьте `LOGFIRE_TOKEN` в `.env`.
2. Подробные отчеты появятся в консоли Logfire.

## Структура проекта

- [src/api](src/api): FastAPI эндпоинты.
- [src/workflow](src/workflow): Агентские графы и логика итераций.
- [src/capabilities](src/capabilities): Статический анализ и RAG.
- [src/evals](src/evals): Датасеты и логика оценки.

---
