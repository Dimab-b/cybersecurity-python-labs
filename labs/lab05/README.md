# Лабораторна робота №5 — Парсинг HTML та аналіз даних

**Варіант 4:** «Освітні курси: курс».
- `x` — **Тривалість, год**
- `y` — **Вартість, грн**
- правило відбору: **`y >= 5000`** (поріг `T = 5000`)

## Встановлення залежностей

З кореня репозиторію, у віртуальному середовищі (Python 3.12+):

```bash
pip install -r requirements.txt
```

Потрібні: `beautifulsoup4`, `numpy`, `pandas`, `scipy` (плюс `pytest`, `ruff`).

## Вхідні дані

`labs/lab05/data/variant_04/page_1.html` і `page_2.html` (дві сторінки по
20 карток). Розбір — лише карток `main#measurements article.measurement`.

## Запуск

```bash
python -m labs.lab05.main \
  --input-dir labs/lab05/data/variant_04 \
  --output-dir labs/lab05/results/run_01
```

Каталог результатів має бути новим або порожнім (інакше запуск
зупиняється без перезапису).

## Вихідні файли (у `--output-dir`)

| Файл | Вміст |
| --- | --- |
| `clean.csv` | очищені придатні записи (дати `YYYY-MM-DD`, пропуск `y` — порожня комірка) |
| `rejected.csv` | відхилені записи з колонкою `reason` (заголовки є навіть якщо порожньо) |
| `group_summary.csv` | зведення по групах: `rows, known_y, missing_y, mean_y, median_y, above_count` |
| `summary.json` | `variant, threshold, quality, numpy_summary, correlation` |

## Правила очищення (коротко)

1. Обов'язкові поля: `record_id` (непорожній), `observed_at` (реальна дата
   `YYYY-MM-DD`), `group` (`group-1`…`group-4`).
2. `x` і відомий `y` — скінченні невід'ємні числа (кома або крапка).
   Для `y` порожньо або `—` — дозволений пропуск; інший текст/від'ємне — відхилення.
3. Дублікати за `record_id` — лишається перша поява (`page_1` перед `page_2`).
4. Контроль: `raw = rejected + duplicates + clean`.

## Кореляція

`scipy.stats.pearsonr` для повних пар `(x, y)` загалом і по групах.
Статуси: `ok`, `insufficient_data` (< 3 пар), `constant_input` (сталий стовпець).

## Тести та стиль

```bash
python -m pytest labs/lab05/tests -q
ruff check labs/lab05
ruff format --check labs/lab05
```

## Структура

```
labs/lab05/
├── main.py        # аргументи, конвеєр, запис файлів
├── parsing.py     # HTML → первинні записи (BeautifulSoup)
├── analysis.py    # очищення, зведення, NumPy, кореляція
├── data/variant_04/{page_1.html, page_2.html}
├── results/       # створюється під час запуску
└── tests/test_pipeline.py
```
