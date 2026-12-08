"""HTTP-клієнт NVD CVE API 2.0."""

from __future__ import annotations

import os

import requests

API_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
TIMEOUT = (3.05, 10)


class ApiError(Exception):
    """Помилка отримання даних від NVD."""


def build_headers() -> dict[str, str]:
    """Формує заголовки; додає apiKey лише за наявності ключа."""
    headers = {"Accept": "application/json"}
    key = os.getenv("NVD_API_KEY")
    if key is not None:
        key = key.strip()
        if key:
            headers["apiKey"] = key
    return headers


def fetch_response(cve_id: str) -> dict:
    """Виконує один GET-запит до NVD і повертає декодований JSON."""
    try:
        response = requests.get(
            API_URL,
            params={"cveId": cve_id},
            headers=build_headers(),
            timeout=TIMEOUT,
            allow_redirects=False,
        )
        response.raise_for_status()
    except requests.exceptions.HTTPError as error:
        status = getattr(error.response, "status_code", None)
        raise ApiError(f"NVD повернув HTTP-помилку (код {status})") from None
    except requests.exceptions.Timeout:
        raise ApiError("Перевищено час очікування відповіді NVD") from None
    except requests.exceptions.RequestException:
        raise ApiError("Помилка з'єднання з NVD") from None

    if response.status_code != 200:
        raise ApiError(f"Неочікуваний статус NVD: {response.status_code}")

    try:
        return response.json()
    except ValueError:
        raise ApiError("NVD повернув некоректний JSON") from None
