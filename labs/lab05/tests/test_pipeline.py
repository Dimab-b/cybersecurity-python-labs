"""Тести парсингу, очищення та аналізу даних лабораторної №5."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd
import pytest

from labs.lab05 import analysis, parsing

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "variant_04"


def _row(**overrides):
    base = {
        "source_file": "page_1.html",
        "card_index": 1,
        "record_id": "V04-001",
        "observed_at": "2026-10-19",
        "group": "group-1",
        "x": "0",
        "y": "250,00",
    }
    base.update(overrides)
    return base


def _raw(rows):
    return pd.DataFrame(rows, columns=list(parsing.RAW_COLUMNS))


def test_parse_includes_only_cards_in_container():
    html = """
    <html><body>
      <aside><span class="y">999999</span>Це не запис.</aside>
      <article class="measurement" data-id="OUTSIDE">
        <span class="group">group-1</span>
      </article>
      <main id="measurements">
        <article class="measurement featured" data-id="IN-1">
          <h2>Спостереження <span>1</span></h2>
          <time datetime="2026-10-19">Дата</time>
          <span class="group"> group-1 </span>
          <span class="x"> 1 </span>
          <span class="y"> 250,00 </span>
        </article>
      </main>
    </body></html>
    """
    records = parsing.parse_page(html, "page_1.html")
    assert len(records) == 1
    record = records[0]
    assert record["record_id"] == "IN-1"
    assert record["source_file"] == "page_1.html"
    assert record["card_index"] == 1
    assert record["group"] == "group-1"
    assert record["x"] == "1"
    assert record["y"] == "250,00"


def test_parse_requires_container():
    with pytest.raises(parsing.StructureError):
        parsing.parse_page("<html><body></body></html>", "page_1.html")


def test_parse_requires_cards():
    with pytest.raises(parsing.StructureError):
        parsing.parse_page('<main id="measurements"></main>', "page_1.html")


def test_clean_decimal_comma_and_missing_y():
    raw = _raw(
        [
            _row(record_id="A", x="1,5", y="2,5"),
            _row(record_id="B", x="2", y="—"),
            _row(record_id="C", x="3", y="  "),
        ]
    )
    clean, rejected, quality = analysis.validate_and_clean(raw)
    assert len(clean) == 3
    assert rejected.empty
    assert clean.loc[clean["record_id"] == "A", "x"].iloc[0] == (
        pytest.approx(1.5)
    )
    assert clean.loc[clean["record_id"] == "A", "y"].iloc[0] == (
        pytest.approx(2.5)
    )
    assert math.isnan(clean.loc[clean["record_id"] == "B", "y"].iloc[0])
    assert quality["missing_y_count"] == 2


def test_reject_invalid_rows():
    raw = _raw(
        [
            _row(record_id="A", y="помилка"),
            _row(record_id="B", x="-1"),
            _row(record_id="C", observed_at="2026-02-30"),
            _row(record_id=""),
            _row(record_id="D", group="group-9"),
        ]
    )
    clean, rejected, quality = analysis.validate_and_clean(raw)
    assert clean.empty
    assert len(rejected) == 5
    assert quality["rejected_count"] == 5
    assert (rejected["reason"] != "").all()


def test_duplicates_keep_first():
    raw = _raw(
        [
            _row(record_id="X", source_file="page_1.html", card_index=1),
            _row(record_id="X", source_file="page_2.html", card_index=9),
        ]
    )
    clean, _rejected, quality = analysis.validate_and_clean(raw)
    assert len(clean) == 1
    assert clean.iloc[0]["source_file"] == "page_1.html"
    assert quality["duplicate_count"] == 1


def test_control_example_from_spec():
    clean = pd.DataFrame(
        {
            "group": ["group-1", "group-1", "group-1"],
            "x": [1.0, 2.0, 3.0],
            "y": [10.0, float("nan"), 30.0],
        }
    )
    summary = analysis.group_summary(clean, 30)
    row = summary.iloc[0]
    assert row["rows"] == 3
    assert row["known_y"] == 2
    assert row["missing_y"] == 1
    assert row["mean_y"] == pytest.approx(20.0)
    assert row["median_y"] == pytest.approx(20.0)
    assert row["above_count"] == 1

    stats = analysis.numpy_summary(clean)
    assert stats["mean_y"] == pytest.approx(20.0)
    assert stats["std_y"] == pytest.approx(10.0)

    correlation = analysis.correlation_summary(clean)
    assert correlation["overall"]["pairs"] == 2
    assert correlation["overall"]["status"] == "insufficient_data"
    assert correlation["overall"]["r"] is None


def test_correlation_negative_one():
    clean = pd.DataFrame(
        {
            "group": ["group-1", "group-1", "group-1"],
            "x": [1.0, 2.0, 3.0],
            "y": [3.0, 2.0, 1.0],
        }
    )
    correlation = analysis.correlation_summary(clean)
    assert correlation["overall"]["status"] == "ok"
    assert correlation["overall"]["pairs"] == 3
    assert correlation["overall"]["r"] == pytest.approx(-1.0)


def test_constant_input_detected():
    clean = pd.DataFrame(
        {
            "group": ["group-4", "group-4", "group-4"],
            "x": [100.0, 100.0, 100.0],
            "y": [1.0, 2.0, 3.0],
        }
    )
    correlation = analysis.correlation_summary(clean)
    group_four = correlation["by_group"]["group-4"]
    assert group_four["status"] == "constant_input"
    assert group_four["r"] is None


def test_full_variant_dataset():
    records = []
    for name in ("page_1.html", "page_2.html"):
        html = (DATA_DIR / name).read_text(encoding="utf-8")
        records.extend(parsing.parse_page(html, name))
    raw = pd.DataFrame(records, columns=list(parsing.RAW_COLUMNS))
    clean, _rejected, quality = analysis.validate_and_clean(raw)

    assert quality["raw_count"] == 40
    assert quality["rejected_count"] == 4
    assert quality["duplicate_count"] == 2
    assert quality["clean_count"] == 34
    assert quality["missing_y_count"] == 2

    summary = analysis.group_summary(clean, 5000)
    sizes = dict(zip(summary["group"], summary["rows"]))
    assert sizes == {
        "group-1": 9,
        "group-2": 9,
        "group-3": 8,
        "group-4": 8,
    }
    assert set(summary["known_y"]) == {8}

    correlation = analysis.correlation_summary(clean)
    assert correlation["overall"]["pairs"] == 32
    assert correlation["by_group"]["group-4"]["status"] == "constant_input"
