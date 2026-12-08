"""Перетворення HTML-сторінки на первинні записи (Beautiful Soup)."""

from __future__ import annotations

from bs4 import BeautifulSoup

RAW_COLUMNS = (
    "source_file",
    "card_index",
    "record_id",
    "observed_at",
    "group",
    "x",
    "y",
)


class StructureError(Exception):
    """Сторінка не містить очікуваної структури."""


def _text(element) -> str:
    """Повертає текст елемента з обрізаними пробілами або порожній рядок."""
    if element is None:
        return ""
    return element.get_text(" ", strip=True)


def parse_page(html: str, source_file: str) -> list[dict]:
    """Повертає первинні записи з карток усередині main#measurements."""
    soup = BeautifulSoup(html, "html.parser")
    container = soup.select_one("main#measurements")
    if container is None:
        raise StructureError(
            f"{source_file}: не знайдено контейнер main#measurements"
        )
    cards = container.select("article.measurement")
    if not cards:
        raise StructureError(
            f"{source_file}: у контейнері немає жодної картки"
        )

    records: list[dict] = []
    for index, card in enumerate(cards, start=1):
        time_element = card.select_one("time")
        observed_at = ""
        if time_element is not None:
            observed_at = str(time_element.get("datetime", ""))
        records.append(
            {
                "source_file": source_file,
                "card_index": index,
                "record_id": (card.get("data-id") or "").strip(),
                "observed_at": observed_at.strip(),
                "group": _text(card.select_one(".group")),
                "x": _text(card.select_one(".x")),
                "y": _text(card.select_one(".y")),
            }
        )
    return records
