"""CLI лабораторної роботи №5: HTML → очищення → аналіз → звіт."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05 import analysis, parsing
from shared.student import VARIANT_NUMBER

VARIANT_SETTINGS = {
    4: {
        "area": "Освітні курси",
        "x": "Тривалість, год",
        "y": "Вартість, грн",
        "threshold": 5000,
    },
}
PAGE_FILES = ("page_1.html", "page_2.html")


class RunError(Exception):
    """Помилка виконання (файли, структура, запис тощо)."""


def _load_records(input_dir: Path) -> list[dict]:
    """Читає page_1.html і page_2.html у визначеному порядку."""
    records: list[dict] = []
    for name in PAGE_FILES:
        path = input_dir / name
        try:
            html = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise RunError(f"Не знайдено файл: {path}") from None
        except UnicodeDecodeError:
            raise RunError(f"Файл не у кодуванні UTF-8: {path}") from None
        except OSError as error:
            raise RunError(f"Не вдалося прочитати {path}: {error}") from None
        try:
            records.extend(parsing.parse_page(html, name))
        except parsing.StructureError as error:
            raise RunError(str(error)) from None
    return records


def run(args: argparse.Namespace) -> int:
    """Виконує повний конвеєр обробки та записує чотири файли."""
    settings = VARIANT_SETTINGS.get(VARIANT_NUMBER)
    if settings is None:
        print(
            f"Помилка: варіант {VARIANT_NUMBER} не підтримується",
            file=sys.stderr,
        )
        return 2

    output_dir = Path(args.output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        print(
            f"Помилка: каталог результатів не порожній: {output_dir}",
            file=sys.stderr,
        )
        return 1

    try:
        records = _load_records(Path(args.input_dir))
        raw = pd.DataFrame(records, columns=list(parsing.RAW_COLUMNS))
        clean, rejected, quality = analysis.validate_and_clean(raw)
        if clean.empty:
            raise RunError("після очищення не залишилось придатних рядків")
        summary = analysis.group_summary(clean, settings["threshold"])
        numpy_stats = analysis.numpy_summary(clean)
        correlation = analysis.correlation_summary(clean)
    except (RunError, analysis.ComputationError) as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return 1

    report = {
        "variant": VARIANT_NUMBER,
        "threshold": settings["threshold"],
        "quality": quality,
        "numpy_summary": numpy_stats,
        "correlation": correlation,
    }

    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        clean.to_csv(
            output_dir / "clean.csv",
            index=False,
            encoding="utf-8",
            date_format="%Y-%m-%d",
        )
        rejected.to_csv(
            output_dir / "rejected.csv", index=False, encoding="utf-8"
        )
        summary.to_csv(
            output_dir / "group_summary.csv",
            index=False,
            encoding="utf-8",
        )
        (output_dir / "summary.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
    except (OSError, ValueError) as error:
        print(
            f"Помилка запису: результат неповний ({error})",
            file=sys.stderr,
        )
        return 1

    print(f"Готово. Результати збережено у {output_dir}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Аналіз HTML-даних (варіант 4: освітні курси)."
    )
    parser.add_argument(
        "--input-dir", required=True, help="Каталог із page_1/page_2."
    )
    parser.add_argument(
        "--output-dir", required=True, help="Каталог для результатів."
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Розбирає аргументи та запускає обробку."""
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
