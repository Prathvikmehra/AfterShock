import copy
import json
from pathlib import Path
from typing import Any

import pytest
from evals.case_schema import (
    CLAIM_TYPES,
    REQUIRED_FIELDS,
    CaseValidationError,
    load_cases,
    validate_case_payload,
)
from evals.runners.runner import evaluate_reports, main

CASES_DIR = Path(__file__).resolve().parents[1] / "cases"
SAMPLE_REPORTS = Path(__file__).resolve().parents[1] / "runners" / "sample_reports.json"


def load_reports() -> list[dict[str, Any]]:
    return copy.deepcopy(json.loads(SAMPLE_REPORTS.read_text(encoding="utf-8")))


def report_for(reports: list[dict[str, Any]], case_id: str) -> dict[str, Any]:
    return next(report for report in reports if report["case_id"] == case_id)


def valid_case_payload() -> dict[str, Any]:
    return {
        "id": "sample-case",
        "workspace_id": "workspace-sample",
        "as_of_version": "v1.8",
        "proposal": "Is the payment adapter idempotent?",
        "expected_claim_types": ["unknown"],
        "expected_evidence_paths": [],
        "should_be_unknown": True,
    }


def test_seeded_cases_load_and_match_published_schema() -> None:
    cases = load_cases(CASES_DIR)
    assert [case.id for case in cases] == [
        "conflict-retry-count",
        "fact-provider-latency",
        "inference-short-timeout",
        "unknown-payment-idempotency",
    ]
    assert {t for case in cases for t in case.expected_claim_types} == set(CLAIM_TYPES)
    assert sum(case.should_be_unknown for case in cases) == 1
    schema = json.loads((CASES_DIR / "case.schema.json").read_text(encoding="utf-8"))
    assert schema["required"] == list(REQUIRED_FIELDS)
    assert schema["properties"]["expected_claim_types"]["items"]["enum"] == list(CLAIM_TYPES)
    assert schema["additionalProperties"] is False


def test_sample_reports_pass_with_baseline_metrics() -> None:
    summary = evaluate_reports(load_cases(CASES_DIR), load_reports())
    assert summary.passed is True
    assert summary.failures == ()
    assert summary.metrics == {
        "cases": 4,
        "cases_with_reports": 4,
        "citations_total": 5,
        "citations_valid": 5,
        "citation_validity_rate": 1.0,
        "type_match_rate": 1.0,
        "unknown_cases": 1,
        "unknown_abstained": 1,
        "unknown_abstention_rate": 1.0,
    }


@pytest.mark.parametrize(
    ("overrides", "expected_error"),
    [
        ({"proposal": None}, "missing required field"),
        ({"extra": True}, "unexpected field 'extra'"),
        ({"id": "Bad_ID"}, "lowercase kebab-case"),
        ({"as_of_version": "1.8"}, "look like 'v1.8'"),
        ({"expected_claim_types": ["opinion"]}, "must be one of"),
        ({"expected_claim_types": []}, "must contain at least one item"),
        ({"expected_claim_types": ["unknown", "unknown"]}, "must not contain duplicates"),
        ({"expected_claim_types": "unknown"}, "must be an array"),
        ({"should_be_unknown": "yes"}, "must be a boolean"),
        ({"should_be_unknown": True, "expected_claim_types": ["fact"]}, "requires"),
        ({"should_be_unknown": True, "expected_evidence_paths": ["a.md"]}, "requires"),
    ],
)
def test_case_schema_rejects_invalid_payloads(
    overrides: dict[str, Any], expected_error: str
) -> None:
    payload = valid_case_payload()
    payload.update(overrides)
    if overrides.get("proposal") is None:
        del payload["proposal"]
    errors = validate_case_payload(payload)
    assert errors and any(expected_error in error for error in errors)


def test_load_cases_reports_malformed_json_and_duplicate_ids(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text(json.dumps(valid_case_payload()), encoding="utf-8")
    (tmp_path / "b.json").write_text(json.dumps(valid_case_payload()), encoding="utf-8")
    (tmp_path / "c.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(CaseValidationError) as exc_info:
        load_cases(tmp_path)
    errors = exc_info.value.errors
    assert any("duplicate case id" in error for error in errors)
    assert any("could not read JSON" in error for error in errors)


def test_missing_report_is_reported_as_failure() -> None:
    reports = [r for r in load_reports() if r["case_id"] != "unknown-payment-idempotency"]
    summary = evaluate_reports(load_cases(CASES_DIR), reports)
    assert summary.passed is False
    assert summary.metrics["cases_with_reports"] == 3
    assert summary.metrics["unknown_abstention_rate"] == 0.0
    assert summary.failures == (
        {"case_id": "unknown-payment-idempotency", "errors": ["missing report"]},
    )


def test_missing_citation_is_rejected() -> None:
    reports = load_reports()
    report_for(reports, "fact-provider-latency")["claims"][0]["evidence_ids"] = ["ev-missing"]
    summary = evaluate_reports(load_cases(CASES_DIR), reports)
    assert summary.passed is False
    assert summary.metrics["citation_validity_rate"] == 0.8
    assert any(
        "citation 'ev-missing' is missing" in error
        for failure in summary.failures
        for error in failure["errors"]
    )


def test_invalid_claim_type_is_rejected() -> None:
    reports = load_reports()
    report_for(reports, "fact-provider-latency")["claims"][0]["type"] = "confidence"
    summary = evaluate_reports(load_cases(CASES_DIR), reports)
    assert summary.passed is False
    assert summary.metrics["type_match_rate"] == 0.75
    assert any(
        "invalid claim type 'confidence'" in error
        for failure in summary.failures
        for error in failure["errors"]
    )


@pytest.mark.parametrize(
    ("field", "value", "expected_error"),
    [
        ("workspace_id", "other-workspace", "belongs to another workspace"),
        ("source_version", "v1.7", "not eligible for v1.8"),
        ("file_path", "v1.8/docs/other.md", "expected evidence path was not validly cited"),
    ],
)
def test_citation_eligibility_and_path_coverage(
    field: str, value: str, expected_error: str
) -> None:
    reports = load_reports()
    report_for(reports, "fact-provider-latency")["evidence"][0][field] = value
    summary = evaluate_reports(load_cases(CASES_DIR), reports)
    assert summary.passed is False
    assert any(
        expected_error in error for failure in summary.failures for error in failure["errors"]
    )


def test_claim_invariants_and_unknown_abstention() -> None:
    reports = load_reports()
    report_for(reports, "conflict-retry-count")["claims"][0]["evidence_ids"] = ["ev-runbook"]
    report_for(reports, "inference-short-timeout")["claims"][0]["reasoning"] = " "
    report_for(reports, "unknown-payment-idempotency")["claims"] = []
    summary = evaluate_reports(load_cases(CASES_DIR), reports)
    errors = {failure["case_id"]: " | ".join(failure["errors"]) for failure in summary.failures}
    assert "conflict requires at least two distinct evidence IDs" in errors["conflict-retry-count"]
    assert "inference requires non-empty reasoning" in errors["inference-short-timeout"]
    assert "expected the report to abstain" in errors["unknown-payment-idempotency"]
    assert summary.metrics["unknown_abstained"] == 0


def test_cli_json_output_and_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture) -> None:
    assert main(["--cases", str(CASES_DIR), "--reports", str(SAMPLE_REPORTS), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is True
    assert payload["metrics"]["citation_validity_rate"] == 1.0

    bad_reports = load_reports()
    report_for(bad_reports, "fact-provider-latency")["evidence"] = []
    bad_path = tmp_path / "bad_reports.json"
    bad_path.write_text(json.dumps(bad_reports), encoding="utf-8")
    assert main(["--cases", str(CASES_DIR), "--reports", str(bad_path), "--json"]) == 1
    failed = json.loads(capsys.readouterr().out)
    assert failed["passed"] is False and failed["failures"]

    assert main(["--cases", str(CASES_DIR), "--reports", str(SAMPLE_REPORTS)]) == 0
    assert "citation validity: 5/5" in capsys.readouterr().out
