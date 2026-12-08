"""Тести командного інтерфейсу лабораторної роботи №4."""

from __future__ import annotations

import json

import pytest

from labs.lab04 import main as main_module

CVE = "CVE-2099-10001"


def test_local_run_review(capsys, sample_path):
    code = main_module.main(["--cve", CVE, "--input", str(sample_path)])
    captured = capsys.readouterr()
    assert code == 0
    report = json.loads(captured.out)
    assert report["decision"] == "review"
    assert report["observed"] == "NONE"
    assert report["rule"] == {
        "threshold": 8.0,
        "field": "userInteraction",
        "expected": "NONE",
    }


def test_missing_cve_argument():
    with pytest.raises(SystemExit) as excinfo:
        main_module.main([])
    assert excinfo.value.code == 2


def test_invalid_cve_format(capsys, sample_path):
    code = main_module.main(
        ["--cve", "cve-2099-10001", "--input", str(sample_path)]
    )
    assert code == 2
    assert "CVE" in capsys.readouterr().err


def test_invalid_variant(monkeypatch, capsys, sample_path):
    monkeypatch.setattr(main_module, "VARIANT_NUMBER", 99)
    code = main_module.main(["--cve", CVE, "--input", str(sample_path)])
    assert code == 2
    assert capsys.readouterr().err


def test_missing_file(capsys):
    code = main_module.main(["--cve", CVE, "--input", "no_such_file.json"])
    assert code == 1
    assert "Помилка" in capsys.readouterr().err


def test_invalid_json_file(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    code = main_module.main(["--cve", CVE, "--input", str(bad)])
    assert code == 1
    assert "JSON" in capsys.readouterr().err


def test_network_error(monkeypatch, capsys):
    def boom(cve_id):
        raise main_module.api_client.ApiError("downtime")

    monkeypatch.setattr(main_module.api_client, "fetch_response", boom)
    code = main_module.main(["--cve", CVE])
    assert code == 1
    assert "downtime" in capsys.readouterr().err
