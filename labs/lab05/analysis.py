"""Очищення даних, групові зведення, статистики й кореляція."""

from __future__ import annotations

import datetime as dt
import math
import re
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import pearsonr

from labs.lab05.parsing import RAW_COLUMNS

GROUP_VALUES = ("group-1", "group-2", "group-3", "group-4")
MISSING_Y = {"", "—"}
CLEAN_COLUMNS = list(RAW_COLUMNS)
REJECTED_COLUMNS = [*RAW_COLUMNS, "reason"]
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]
_DATE_PATTERN = re.compile(r"\d{4}-\d{2}-\d{2}")


class ComputationError(Exception):
    """Обчислення дали невизначений або нескінченний результат."""


def _parse_number(text: str) -> float:
    """Перетворює текст на скінченне невід'ємне число."""
    value = float(text.strip().replace(",", "."))
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"неприпустиме число: {text!r}")
    return value


def _is_valid_date(text: str) -> bool:
    """Перевіряє реальну календарну дату у форматі YYYY-MM-DD."""
    text = text.strip()
    if _DATE_PATTERN.fullmatch(text) is None:
        return False
    try:
        dt.datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return False
    return True


def _validate_row(row: dict) -> tuple[dict | None, str | None]:
    """Перевіряє один рядок; повертає (очищений рядок, причина) або None."""
    record_id = str(row["record_id"]).strip()
    observed_at = str(row["observed_at"]).strip()
    group = str(row["group"]).strip()
    x_text = str(row["x"]).strip()
    y_text = str(row["y"]).strip()

    if not record_id:
        return None, "порожній record_id"
    if not _is_valid_date(observed_at):
        return None, "некоректна дата observed_at"
    if group not in GROUP_VALUES:
        return None, "недопустиме значення group"

    try:
        x_value = _parse_number(x_text)
    except ValueError:
        return None, "некоректний x"

    if y_text in MISSING_Y:
        y_value = float("nan")
    else:
        try:
            y_value = _parse_number(y_text)
        except ValueError:
            return None, "некоректний y"

    return (
        {
            "source_file": row["source_file"],
            "card_index": int(row["card_index"]),
            "record_id": record_id,
            "observed_at": observed_at,
            "group": group,
            "x": x_value,
            "y": y_value,
        },
        None,
    )


def validate_and_clean(
    raw: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Застосовує правила очищення; повертає чисті, відхилені й якість."""
    clean_rows: list[dict] = []
    rejected_rows: list[dict] = []
    for _, row in raw.iterrows():
        cleaned, reason = _validate_row(row.to_dict())
        if reason is not None:
            rejected = row.to_dict()
            rejected["reason"] = reason
            rejected_rows.append(rejected)
        else:
            clean_rows.append(cleaned)

    clean = pd.DataFrame(clean_rows, columns=CLEAN_COLUMNS)
    rejected = pd.DataFrame(rejected_rows, columns=REJECTED_COLUMNS)

    before = len(clean)
    clean = clean.drop_duplicates(
        subset="record_id", keep="first"
    ).reset_index(drop=True)
    duplicate_count = before - len(clean)

    clean["x"] = clean["x"].astype(float)
    clean["y"] = clean["y"].astype(float)
    clean["observed_at"] = pd.to_datetime(
        clean["observed_at"], format="%Y-%m-%d"
    )

    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": duplicate_count,
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    if (
        quality["raw_count"]
        != quality["rejected_count"]
        + quality["duplicate_count"]
        + quality["clean_count"]
    ):
        raise ComputationError("порушено баланс кількості рядків")
    return clean, rejected, quality


def group_summary(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Будує зведення по групах, відсортоване за назвою групи."""
    rows: list[dict[str, Any]] = []
    for group in sorted(clean["group"].unique()):
        frame = clean[clean["group"] == group]
        known = frame["y"].dropna()
        if known.empty:
            mean_y = float("nan")
            median_y = float("nan")
        else:
            mean_y = float(known.mean())
            median_y = float(known.median())
        rows.append(
            {
                "group": group,
                "rows": int(len(frame)),
                "known_y": int(known.shape[0]),
                "missing_y": int(frame["y"].isna().sum()),
                "mean_y": mean_y,
                "median_y": median_y,
                "above_count": int((known >= threshold).sum()),
            }
        )
    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


def numpy_summary(clean: pd.DataFrame) -> dict[str, float | None]:
    """Обчислює середнє та стандартне відхилення (ddof=0) для y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    if not np.all(np.isfinite(values)):
        raise ComputationError("y містить нечислові значення")
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise ComputationError("не вдалося обчислити характеристики y")
    return {"mean_y": mean, "std_y": std}


def _correlation_for(
    frame: pd.DataFrame,
) -> dict[str, Any]:
    """Обчислює кореляцію Пірсона для повних пар (x, y)."""
    pairs = frame[["x", "y"]].dropna()
    count = int(len(pairs))
    if count < 3:
        return {"pairs": count, "r": None, "status": "insufficient_data"}
    x_values = pairs["x"].to_numpy(dtype=float)
    y_values = pairs["y"].to_numpy(dtype=float)
    if np.all(x_values == x_values[0]) or np.all(y_values == y_values[0]):
        return {"pairs": count, "r": None, "status": "constant_input"}
    result = pearsonr(x_values, y_values)
    coefficient = float(result.statistic)
    if not math.isfinite(coefficient):
        raise ComputationError("кореляція невизначена")
    return {"pairs": count, "r": coefficient, "status": "ok"}


def correlation_summary(clean: pd.DataFrame) -> dict[str, Any]:
    """Рахує кореляцію загалом і окремо для кожної групи."""
    by_group = {
        group: _correlation_for(clean[clean["group"] == group])
        for group in sorted(clean["group"].unique())
    }
    return {"overall": _correlation_for(clean), "by_group": by_group}
