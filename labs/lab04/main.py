"""CLI лабораторної роботи №4: звіт про вразливість NVD за CVE."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from labs.lab04 import analysis, api_client
from shared.student import VARIANT_NUMBER

CVE_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


class InputError(Exception):
    """Помилка читання локального файлу відповіді NVD."""


def _valid_variant(variant: object) -> bool:
    """Перевіряє, що номер варіанта — ціле число 1–15 (не bool)."""
    return (
        isinstance(variant, int)
        and not isinstance(variant, bool)
        and 1 <= variant <= 15
    )


def load_response(path: str) -> object:
    """Читає та декодує локальний JSON-файл відповіді NVD."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as error:
        raise InputError(
            f"Не вдалося прочитати файл {path}: {error}"
        ) from None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise InputError(f"Файл {path} не є коректним JSON") from None


def build_parser() -> argparse.ArgumentParser:
    """Створює парсер аргументів командного рядка."""
    parser = argparse.ArgumentParser(
        description="Звіт про вразливість NVD за ідентифікатором CVE."
    )
    parser.add_argument(
        "--cve",
        required=True,
        help="Ідентифікатор CVE у форматі CVE-RRRR-NNNN.",
    )
    parser.add_argument(
        "--input",
        default=None,
        help="Шлях до локального JSON-файлу відповіді NVD (без мережі).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Обробляє аргументи, отримує дані та друкує JSON-звіт."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if not _valid_variant(VARIANT_NUMBER):
        print("Помилка: некоректний номер варіанта", file=sys.stderr)
        return 2
    if CVE_PATTERN.fullmatch(args.cve) is None:
        print(
            "Помилка: некоректний формат ідентифікатора CVE", file=sys.stderr
        )
        return 2

    try:
        if args.input is not None:
            payload = load_response(args.input)
        else:
            payload = api_client.fetch_response(args.cve)
    except (InputError, api_client.ApiError) as error:
        print(f"Помилка: {error}", file=sys.stderr)
        return 1

    try:
        record = analysis.extract_record(payload, args.cve)
        report = analysis.build_report(record, args.cve, VARIANT_NUMBER)
    except ValueError as error:
        print(f"Помилка даних: {error}", file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
