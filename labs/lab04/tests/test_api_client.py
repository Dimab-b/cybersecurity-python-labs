"""Тести HTTP-клієнта NVD із підміною requests.get."""

from __future__ import annotations

from unittest.mock import Mock

import pytest
import requests

from labs.lab04 import api_client

CVE = "CVE-2099-10001"


def test_headers_without_key():
    assert api_client.build_headers() == {"Accept": "application/json"}


def test_headers_with_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "  secret-key  ")
    assert api_client.build_headers()["apiKey"] == "secret-key"


def test_headers_blank_key(monkeypatch):
    monkeypatch.setenv("NVD_API_KEY", "   ")
    assert "apiKey" not in api_client.build_headers()


def test_fetch_uses_expected_request(monkeypatch):
    payload = {"startIndex": 0, "totalResults": 0, "vulnerabilities": []}
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.return_value = payload
    fake_get = Mock(return_value=response)
    monkeypatch.setattr(api_client.requests, "get", fake_get)

    assert api_client.fetch_response(CVE) == payload
    fake_get.assert_called_once_with(
        api_client.API_URL,
        params={"cveId": CVE},
        headers={"Accept": "application/json"},
        timeout=(3.05, 10),
        allow_redirects=False,
    )
    response.raise_for_status.assert_called_once_with()


def test_fetch_http_error(monkeypatch):
    response = Mock(spec=requests.Response)
    response.status_code = 404
    response.raise_for_status.side_effect = requests.exceptions.HTTPError(
        response=response
    )
    monkeypatch.setattr(
        api_client.requests, "get", Mock(return_value=response)
    )
    with pytest.raises(api_client.ApiError) as excinfo:
        api_client.fetch_response(CVE)
    assert "404" in str(excinfo.value)


def test_fetch_timeout(monkeypatch):
    monkeypatch.setattr(
        api_client.requests,
        "get",
        Mock(side_effect=requests.exceptions.Timeout),
    )
    with pytest.raises(api_client.ApiError):
        api_client.fetch_response(CVE)


def test_fetch_invalid_json(monkeypatch):
    response = Mock(spec=requests.Response)
    response.status_code = 200
    response.json.side_effect = requests.exceptions.JSONDecodeError(
        "Invalid JSON", "{", 1
    )
    monkeypatch.setattr(
        api_client.requests, "get", Mock(return_value=response)
    )
    with pytest.raises(api_client.ApiError):
        api_client.fetch_response(CVE)
