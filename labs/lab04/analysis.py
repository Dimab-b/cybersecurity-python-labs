"""Перевірка відповіді NVD та застосування правила варіанта.

Внутрішній запис, який повертає extract_record(), — це словник із ключами:
    description: str | None      — перший непорожній англійський опис;
    vuln_status: str | None      — статус NVD;
    cvss_version: str | None     — версія вибраної оцінки v3.1;
    score: float | None          — baseScore вибраної оцінки;
    score_source: str | None     — джерело вибраної оцінки;
    vector: str | None           — vectorString вибраної оцінки;
    cvss_data: dict | None       — вибраний об'єкт cvssData для правила.
Обидві функції не виконують вводу-виводу і не змінюють передані дані.
"""

from __future__ import annotations

import math
from typing import Any

_MISSING = object()

RULES: dict[int, dict[str, Any]] = {
    1: {"threshold": 7.0, "field": "attackVector", "expected": "NETWORK"},
    2: {"threshold": 8.0, "field": "attackComplexity", "expected": "LOW"},
    3: {"threshold": 7.0, "field": "privilegesRequired", "expected": "NONE"},
    4: {"threshold": 8.0, "field": "userInteraction", "expected": "NONE"},
    5: {
        "threshold": 7.0,
        "field": "confidentialityImpact",
        "expected": "HIGH",
    },
    6: {"threshold": 7.0, "field": "integrityImpact", "expected": "HIGH"},
    7: {"threshold": 7.0, "field": "availabilityImpact", "expected": "HIGH"},
    8: {"threshold": 9.0, "field": "scope", "expected": "CHANGED"},
    9: {"threshold": 5.0, "field": "attackVector", "expected": "LOCAL"},
    10: {
        "threshold": 6.0,
        "field": "privilegesRequired",
        "expected": "LOW",
    },
    11: {"threshold": 6.0, "field": "userInteraction", "expected": "REQUIRED"},
    12: {
        "threshold": 6.0,
        "field": "confidentialityImpact",
        "expected": "LOW",
    },
    13: {"threshold": 6.0, "field": "integrityImpact", "expected": "LOW"},
    14: {"threshold": 6.0, "field": "availabilityImpact", "expected": "LOW"},
    15: {"threshold": 8.0, "field": "attackComplexity", "expected": "HIGH"},
}

FIELD_ALLOWED: dict[str, set[str]] = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": {"NONE", "LOW", "HIGH"},
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": {"NONE", "LOW", "HIGH"},
    "integrityImpact": {"NONE", "LOW", "HIGH"},
    "availabilityImpact": {"NONE", "LOW", "HIGH"},
}


def _optional_str(container: dict, key: str) -> str | None:
    """Повертає рядок за ключем або None; порожній/не-рядок — помилка."""
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Поле {key!r} має бути непорожнім рядком")
    return value


def _get_section(container: dict, key: str, expected: type) -> Any:
    """Повертає секцію очікуваного типу, _MISSING або піднімає ValueError."""
    if key not in container:
        return _MISSING
    value = container[key]
    if not isinstance(value, expected):
        raise ValueError(f"Поле {key!r} має очікуваний тип")
    return value


def _validate_score(value: Any) -> int | float:
    """Перевіряє, що оцінка — скінченне число 0–10 (не bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("baseScore має бути числом")
    if not math.isfinite(value):
        raise ValueError("baseScore має бути скінченним числом")
    if value < 0 or value > 10:
        raise ValueError("baseScore має бути в межах від 0 до 10")
    return value


def _extract_description(cve: dict) -> str | None:
    """Вибирає перший непорожній англійський опис або None."""
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        raise ValueError("Поле 'descriptions' має бути списком")
    for entry in descriptions:
        if not isinstance(entry, dict):
            raise ValueError("Елемент 'descriptions' має бути об'єктом")
        lang = entry.get("lang")
        value = entry.get("value")
        if not isinstance(lang, str) or not isinstance(value, str):
            raise ValueError("Опис має містити рядки 'lang' і 'value'")
    for entry in descriptions:
        if entry.get("lang") == "en" and entry.get("value"):
            return entry["value"]
    return None


def extract_record(payload: Any, cve_id: str) -> dict | None:
    """Перевіряє відповідь NVD; повертає внутрішній запис або None."""
    if not isinstance(payload, dict):
        raise ValueError("Відповідь NVD має бути JSON-об'єктом")
    vulnerabilities = payload.get("vulnerabilities")
    if not isinstance(vulnerabilities, list):
        raise ValueError("Поле 'vulnerabilities' має бути списком")
    if len(vulnerabilities) > 1:
        raise ValueError("Очікується не більше одного запису CVE")
    if not vulnerabilities:
        return None

    item = vulnerabilities[0]
    if not isinstance(item, dict):
        raise ValueError("Елемент 'vulnerabilities' має бути об'єктом")
    cve = item.get("cve")
    if not isinstance(cve, dict):
        raise ValueError("Елемент 'vulnerabilities' має містити 'cve'")
    if cve.get("id") != cve_id:
        raise ValueError("Ідентифікатор CVE у відповіді не збігається")

    status = _optional_str(cve, "vulnStatus")
    record: dict[str, Any] = {
        "description": _extract_description(cve),
        "vuln_status": status,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "cvss_data": None,
    }

    if status is None or status == "Rejected":
        return record

    metrics = _get_section(cve, "metrics", dict)
    if metrics is _MISSING:
        return record
    v31 = _get_section(metrics, "cvssMetricV31", list)
    if v31 is _MISSING or not v31:
        return record
    for element in v31:
        if not isinstance(element, dict):
            raise ValueError("Елемент 'cvssMetricV31' має бути об'єктом")
    selected = next(
        (element for element in v31 if element.get("type") == "Primary"),
        v31[0],
    )

    cvss_data = selected.get("cvssData")
    if not isinstance(cvss_data, dict):
        raise ValueError("Поле 'cvssData' має бути об'єктом")
    score = _validate_score(cvss_data.get("baseScore"))
    version = _optional_str(cvss_data, "version")
    if version is not None and version != "3.1":
        raise ValueError("Версія CVSS має дорівнювати '3.1'")

    record["cvss_version"] = version
    record["score"] = score
    record["vector"] = _optional_str(cvss_data, "vectorString")
    record["score_source"] = _optional_str(selected, "source")
    record["cvss_data"] = cvss_data
    return record


def build_report(
    record: dict | None, cve_id: str, variant: int
) -> dict[str, Any]:
    """Застосовує правило варіанта та повертає словник звіту."""
    rule = RULES.get(variant)
    if rule is None:
        raise ValueError(f"Невідомий номер варіанта: {variant!r}")

    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": dict(rule),
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    status = record["vuln_status"]
    if status == "Rejected":
        report["decision"] = "rejected"
        return report
    if status is None:
        report["decision"] = "insufficient_data"
        return report

    report["cvss_version"] = record["cvss_version"]
    report["score"] = record["score"]
    report["score_source"] = record["score_source"]
    report["vector"] = record["vector"]
    cvss_data = record["cvss_data"]
    if cvss_data is None:
        report["decision"] = "insufficient_data"
        return report

    field = rule["field"]
    if field not in cvss_data:
        report["decision"] = "insufficient_data"
        return report
    observed = cvss_data[field]
    allowed = FIELD_ALLOWED[field]
    if not isinstance(observed, str) or observed not in allowed:
        raise ValueError(f"Некоректне значення поля {field}: {observed!r}")
    report["observed"] = observed

    if report["score"] >= rule["threshold"] and observed == rule["expected"]:
        report["decision"] = "review"
    else:
        report["decision"] = "other"
    return report
