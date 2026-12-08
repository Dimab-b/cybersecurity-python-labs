"""Тести аналізу відповіді NVD та правила варіанта 4."""

from __future__ import annotations

import copy

import pytest

from labs.lab04 import analysis

CVE = "CVE-2099-10001"


def _cve(payload):
    return payload["vulnerabilities"][0]["cve"]


def _cvss(payload):
    return _cve(payload)["metrics"]["cvssMetricV31"][0]["cvssData"]


def _extract(payload):
    return analysis.extract_record(payload, CVE)


def test_extract_record_success(sample_payload):
    record = _extract(sample_payload)
    assert record["score"] == 9.8
    assert record["cvss_version"] == "3.1"
    assert record["score_source"] == "nvd@nist.gov"
    assert record["vuln_status"] == "Analyzed"
    assert record["description"] == (
        "Synthetic vulnerability for offline API testing."
    )
    assert record["cvss_data"]["userInteraction"] == "NONE"


def test_extract_record_not_found():
    assert analysis.extract_record({"vulnerabilities": []}, CVE) is None


def test_extract_record_missing_vulnerabilities():
    with pytest.raises(ValueError):
        analysis.extract_record({}, CVE)


def test_extract_record_too_many():
    payload = {"vulnerabilities": [{"cve": {"id": CVE}}, {"cve": {"id": CVE}}]}
    with pytest.raises(ValueError):
        analysis.extract_record(payload, CVE)


def test_extract_record_wrong_id(sample_payload):
    with pytest.raises(ValueError):
        analysis.extract_record(sample_payload, "CVE-2099-99999")


def test_extract_record_metrics_wrong_type(sample_payload):
    _cve(sample_payload)["metrics"] = None
    with pytest.raises(ValueError):
        _extract(sample_payload)


def test_extract_record_score_bool(sample_payload):
    _cvss(sample_payload)["baseScore"] = True
    with pytest.raises(ValueError):
        _extract(sample_payload)


def test_extract_record_score_out_of_range(sample_payload):
    _cvss(sample_payload)["baseScore"] = 11
    with pytest.raises(ValueError):
        _extract(sample_payload)


def test_extract_record_wrong_version(sample_payload):
    _cvss(sample_payload)["version"] = "3.0"
    with pytest.raises(ValueError):
        _extract(sample_payload)


def test_primary_metric_has_priority(sample_payload):
    metrics = _cve(sample_payload)["metrics"]["cvssMetricV31"]
    secondary = copy.deepcopy(metrics[0])
    secondary["type"] = "Secondary"
    secondary["source"] = "secondary@example.invalid"
    metrics[0]["type"] = "Secondary"
    metrics[0]["source"] = "other@example.invalid"
    metrics.append(secondary)
    primary = copy.deepcopy(metrics[0])
    primary["type"] = "Primary"
    primary["source"] = "primary@example.invalid"
    metrics.append(primary)
    record = _extract(sample_payload)
    assert record["score_source"] == "primary@example.invalid"


def test_no_primary_uses_first(sample_payload):
    metrics = _cve(sample_payload)["metrics"]["cvssMetricV31"]
    secondary = copy.deepcopy(metrics[0])
    secondary["source"] = "second@example.invalid"
    metrics[0]["type"] = "Secondary"
    metrics[0]["source"] = "first@example.invalid"
    secondary["type"] = "Secondary"
    metrics.append(secondary)
    record = _extract(sample_payload)
    assert record["score_source"] == "first@example.invalid"


def test_build_report_review(sample_payload):
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "review"
    assert report["observed"] == "NONE"
    assert report["rule"] == {
        "threshold": 8.0,
        "field": "userInteraction",
        "expected": "NONE",
    }


def test_build_report_threshold_equal(sample_payload):
    _cvss(sample_payload)["baseScore"] = 8.0
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "review"


def test_build_report_below_threshold(sample_payload):
    _cvss(sample_payload)["baseScore"] = 7.9
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "other"


def test_build_report_wrong_field_high_score(sample_payload):
    _cvss(sample_payload)["userInteraction"] = "REQUIRED"
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "other"
    assert report["observed"] == "REQUIRED"


def test_build_report_not_found():
    report = analysis.build_report(None, CVE, 4)
    assert report["decision"] == "not_found"
    assert report["score"] is None
    assert report["observed"] is None
    assert report["rule"]["field"] == "userInteraction"


def test_build_report_rejected(sample_payload):
    _cve(sample_payload)["vulnStatus"] = "Rejected"
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["score"] is None


def test_build_report_missing_status(sample_payload):
    del _cve(sample_payload)["vulnStatus"]
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "insufficient_data"
    assert report["vuln_status"] is None


def test_build_report_no_metrics(sample_payload):
    del _cve(sample_payload)["metrics"]
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None


def test_build_report_missing_field(sample_payload):
    del _cvss(sample_payload)["userInteraction"]
    report = analysis.build_report(_extract(sample_payload), CVE, 4)
    assert report["decision"] == "insufficient_data"
    assert report["observed"] is None


def test_build_report_invalid_field_value(sample_payload):
    _cvss(sample_payload)["userInteraction"] = None
    with pytest.raises(ValueError):
        analysis.build_report(_extract(sample_payload), CVE, 4)


def test_build_report_unknown_variant(sample_payload):
    with pytest.raises(ValueError):
        analysis.build_report(_extract(sample_payload), CVE, 99)
