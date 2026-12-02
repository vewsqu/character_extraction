# Б3. Извлечение персонажей и их упоминаний (baseline: spaCy)

Порядок запуска — см. PRACTICE.md. Структура:
- `sources.csv` — список источников + проверка правовых оснований (`src/collect.py`)
- `data/raw/` — сырые тексты (в git не кладём)
- `data/annotation/` — РАЗМЕТКА прямо в тексте `{N|упоминание}` (источник правды)
- `data/texts/`, `data/gold/` — собираются из annotation автоматически
- `data/predicted/` — результаты baseline
- `reports/` — отчёты о данных, сплите, просмотре глазами
- `experiments/log.csv` — журнал запусков
- `docs/annotation_rules.md` — правила разметки и спорные случаи

## API (передача в веб-часть)
- Контракт: `docs/api_contract.md`
- Запуск заглушки: `python -m api.run --stub`, настоящей модели: `python -m api.run` (http://127.0.0.1:8000/docs)
- Проверка контракта: `python -m tests.test_service` (добавьте `--real` для настоящей модели)
- Замер времени: `python -m api.benchmark`
- Версии библиотек зафиксируйте: `pip freeze > requirements-lock.txt`
