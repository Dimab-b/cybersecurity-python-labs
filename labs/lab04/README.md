# Лабораторна робота №4 — NVD CVE API + pytest

**Варіант 4:** напрям відбору — «Відсутність потрібної взаємодії користувача».

Правило варіанта:

```
score >= 8.0  AND  cvssData.userInteraction == "NONE"  →  decision = "review"
```

Оцінка береться з **першої оцінки CVSS v3.1** (`metrics.cvssMetricV31`):
спершу елемент із `type="Primary"`, а якщо такого немає — перший елемент.

## Встановлення залежностей

З кореня репозиторію, у віртуальному середовищі (Python 3.12+):

```bash
pip install -r requirements.txt
```

## Запуск (локальний режим, без мережі)

```bash
python -m labs.lab04.main --cve CVE-2099-10001 --input labs/lab04/data/nvd_sample.json
```

Очікуваний результат для варіанта 4 у синтетичному файлі — `decision: "review"`.

## Запуск (реальний запит до NVD)

```bash
python -m labs.lab04.main --cve CVE-2021-44228
```

Ключ `NVD_API_KEY` (необов'язково) читається зі змінної середовища й
передається в заголовку `apiKey`; у URL він не потрапляє.

## Формат звіту

Завжди повертається один JSON-об'єкт із ключами:

`cve_id`, `variant`, `description`, `vuln_status`, `cvss_version`, `score`,
`score_source`, `vector`, `rule` (`threshold`/`field`/`expected`), `observed`,
`decision`.

`decision` ∈ `not_found | rejected | insufficient_data | review | other`
(перевіряються саме в такому порядку).

## Коди завершення

- `0` — звіт сформовано (зокрема `not_found` / `insufficient_data`);
- `1` — помилка отримання, читання чи перевірки даних;
- `2` — неправильні аргументи або номер варіанта.

## Тести

```bash
python -m pytest labs/lab04/tests -q
```

Тести не звертаються до мережі: `conftest.py` видаляє `NVD_API_KEY` і
блокує справжні запити Requests; у тестах клієнта `requests.get`
підмінюється через `monkeypatch`.

## Перевірка стилю

```bash
ruff check labs/lab04
ruff format --check labs/lab04
```

## Структура

```
labs/lab04/
├── main.py            # argparse, load_response(), main(argv)
├── api_client.py      # build_headers(), fetch_response()
├── analysis.py        # extract_record(), build_report(), RULES
├── data/nvd_sample.json
└── tests/             # conftest.py, тести аналізу, клієнта, CLI
```
