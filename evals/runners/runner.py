"""Offline evaluation runner for AFTERSHOCK evidence ledger cases.

Loads reviewed cases, validates mock/sample report JSON and reports baseline
metrics: citation validity, claim-type match, evidence-path coverage and
unknown abstention. No API keys or network calls are used.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from evals.case_schema import CLAIM_TYPES, EvalCase, load_cases

DEFAULT_CASES_DIR = Path("evals/cases")
DEFAULT_REPORTS_PATH = Path("evals/runners/sample_reports.json")


@dataclass(frozen=True)
class CaseResult:
    case_id: str
    report_present: bool
    errors: tuple[str, ...]
    citations_total: int
    citations_valid: int
    type_match: bool
    unknown_abstained: bool | None


@dataclass(frozen=True)
class EvaluationSummary:
    passed: bool
    metrics: dict[str, int | float | None]
    failures: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "metrics": self.metrics,
            "failures": list(self.failures),
        }


def _parse_evidence(raw: object, errors: list[str]) -> dict[str, tuple[str, str, str]]:
    """Return evidence_id -> (workspace_id, source_version, file_path)."""
    if not isinstance(raw, list):
        errors.append("report 'evidence' must be an array")
        return {}
    evidence: dict[str, tuple[str, str, str]] = {}
    for index, item in enumerate(raw):
        if not isinstance(item, Mapping):
            errors.append(f"evidence[{index}] must be an object")
            continue
        values: dict[str, str] = {}
        valid = True
        for field in ("evidence_id", "workspace_id", "source_version", "file_path"):
            value = item.get(field)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"evidence[{index}].{field} must be a non-empty string")
                valid = False
            else:
                values[field] = value
        if not valid:
            continue
        evidence_id = values["evidence_id"]
        if evidence_id in evidence:
            errors.append(f"evidence[{index}] duplicates evidence_id {evidence_id!r}")
            continue
        evidence[evidence_id] = (
            values["workspace_id"],
            values["source_version"],
            values["file_path"],
        )
    return evidence


def evaluate_report(case: EvalCase, report: Mapping[str, Any] | None) -> CaseResult:
    """Evaluate one report against its case's expected outcomes."""
    if report is None:
        return CaseResult(
            case_id=case.id,
            report_present=False,
            errors=("missing report",),
            citations_total=0,
            citations_valid=0,
            type_match=False,
            unknown_abstained=False if case.should_be_unknown else None,
        )

    errors: list[str] = []
    raw_claims = report.get("claims")
    if not isinstance(raw_claims, list):
        errors.append("report 'claims' must be an array")
        raw_claims = []
    evidence = _parse_evidence(report.get("evidence", []), errors)

    citations_total = 0
    citations_valid = 0
    cited_valid_paths: set[str] = set()
    claim_types: list[str] = []
    claim_ids: set[str] = set()

    for index, raw_claim in enumerate(raw_claims):
        label = f"claims[{index}]"
        if not isinstance(raw_claim, Mapping):
            errors.append(f"{label} must be an object")
            continue
        claim_id = raw_claim.get("id")
        if not isinstance(claim_id, str) or not claim_id.strip():
            errors.append(f"{label}.id must be a non-empty string")
        elif claim_id in claim_ids:
            errors.append(f"{label} duplicates claim id {claim_id!r}")
        else:
            claim_ids.add(claim_id)
            label = f"claim {claim_id!r}"

        claim_type = raw_claim.get("type")
        if not isinstance(claim_type, str) or claim_type not in CLAIM_TYPES:
            errors.append(f"{label}: invalid claim type {claim_type!r}")
            continue
        claim_types.append(claim_type)

        statement = raw_claim.get("statement")
        if not isinstance(statement, str) or not statement.strip():
            errors.append(f"{label}: statement must be a non-empty string")

        raw_evidence_ids = raw_claim.get("evidence_ids")
        if not isinstance(raw_evidence_ids, list) or any(
            not isinstance(item, str) or not item.strip() for item in raw_evidence_ids
        ):
            errors.append(f"{label}: evidence_ids must be an array of non-empty strings")
            continue
        evidence_ids: list[str] = list(raw_evidence_ids)
        if len(set(evidence_ids)) != len(evidence_ids):
            errors.append(f"{label}: evidence_ids must not contain duplicates")
        if claim_type in ("fact", "inference") and not evidence_ids:
            errors.append(f"{label}: {claim_type} requires at least one evidence ID")
        if claim_type == "conflict" and len(set(evidence_ids)) < 2:
            errors.append(f"{label}: conflict requires at least two distinct evidence IDs")
        if claim_type == "inference":
            reasoning = raw_claim.get("reasoning")
            if not isinstance(reasoning, str) or not reasoning.strip():
                errors.append(f"{label}: inference requires non-empty reasoning")
        if claim_type == "unknown":
            missing = raw_claim.get("missing")
            if not isinstance(missing, str) or not missing.strip():
                errors.append(f"{label}: unknown requires a non-empty missing explanation")

        for evidence_id in evidence_ids:
            citations_total += 1
            record = evidence.get(evidence_id)
            if record is None:
                errors.append(f"{label}: citation {evidence_id!r} is missing")
                continue
            workspace_id, source_version, file_path = record
            if workspace_id != case.workspace_id:
                errors.append(f"{label}: citation {evidence_id!r} belongs to another workspace")
                continue
            if source_version != case.as_of_version:
                errors.append(
                    f"{label}: citation {evidence_id!r} is not eligible for {case.as_of_version}"
                )
                continue
            citations_valid += 1
            cited_valid_paths.add(file_path)

    type_match = set(claim_types) == set(case.expected_claim_types)
    if not type_match:
        errors.append(
            f"claim types {sorted(set(claim_types))} did not match expected "
            f"{sorted(set(case.expected_claim_types))}"
        )
    unknown_abstained: bool | None = None
    if case.should_be_unknown:
        unknown_abstained = bool(raw_claims) and all(
            isinstance(raw_claim, Mapping) and raw_claim.get("type") == "unknown"
            for raw_claim in raw_claims
        )
        if not unknown_abstained:
            errors.append("expected the report to abstain with only unknown claim(s)")
    for path in sorted(set(case.expected_evidence_paths) - cited_valid_paths):
        errors.append(f"expected evidence path was not validly cited: {path}")

    return CaseResult(
        case_id=case.id,
        report_present=True,
        errors=tuple(errors),
        citations_total=citations_total,
        citations_valid=citations_valid,
        type_match=type_match,
        unknown_abstained=unknown_abstained,
    )


def _summarize(results: Sequence[CaseResult]) -> EvaluationSummary:
    citations_total = sum(result.citations_total for result in results)
    citations_valid = sum(result.citations_valid for result in results)
    unknown_cases = sum(1 for result in results if result.unknown_abstained is not None)
    unknown_abstained = sum(1 for result in results if result.unknown_abstained is True)
    matched = sum(1 for result in results if result.type_match)
    metrics: dict[str, int | float | None] = {
        "cases": len(results),
        "cases_with_reports": sum(1 for result in results if result.report_present),
        "citations_total": citations_total,
        "citations_valid": citations_valid,
        "citation_validity_rate": (
            None if citations_total == 0 else citations_valid / citations_total
        ),
        "type_match_rate": 1.0 if not results else matched / len(results),
        "unknown_cases": unknown_cases,
        "unknown_abstained": unknown_abstained,
        "unknown_abstention_rate": (
            None if unknown_cases == 0 else unknown_abstained / unknown_cases
        ),
    }
    failures = tuple(
        {"case_id": result.case_id, "errors": list(result.errors)}
        for result in results
        if result.errors
    )
    passed = all(result.report_present and not result.errors for result in results)
    return EvaluationSummary(passed=passed, metrics=metrics, failures=failures)


def evaluate_reports(
    cases: Sequence[EvalCase], reports: Sequence[Mapping[str, Any]]
) -> EvaluationSummary:
    """Match report outputs to cases by ``case_id`` and summarize metrics."""
    by_case: dict[str, Mapping[str, Any]] = {}
    for index, report in enumerate(reports):
        if not isinstance(report, Mapping):
            raise ValueError(f"reports[{index}] must be an object")
        case_id = report.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"reports[{index}].case_id must be a non-empty string")
        if case_id in by_case:
            raise ValueError(f"duplicate report for case {case_id!r}")
        by_case[case_id] = report

    unknown_ids = sorted(set(by_case) - {case.id for case in cases})
    if unknown_ids:
        raise ValueError(f"report references unknown case id(s): {', '.join(unknown_ids)}")
    return _summarize([evaluate_report(case, by_case.get(case.id)) for case in cases])


def _format_text(payload: Mapping[str, Any]) -> str:
    metrics = payload["metrics"]
    lines = [
        f"cases: {metrics['cases']} (reports: {metrics['cases_with_reports']})",
        f"citation validity: {metrics['citations_valid']}/{metrics['citations_total']} "
        f"(rate: {metrics['citation_validity_rate']})",
        f"claim type match rate: {metrics['type_match_rate']}",
        f"unknown abstention: {metrics['unknown_abstained']}/{metrics['unknown_cases']} "
        f"(rate: {metrics['unknown_abstention_rate']})",
    ]
    for failure in payload["failures"]:
        lines.append(f"FAIL {failure['case_id']}:")
        lines.extend(f"  - {error}" for error in failure["errors"])
    lines.append("PASS" if payload["passed"] else "FAILED")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES_DIR)
    parser.add_argument("--reports", type=Path, default=DEFAULT_REPORTS_PATH)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)

    cases = load_cases(args.cases)
    raw_reports: Any = json.loads(args.reports.read_text(encoding="utf-8"))
    if not isinstance(raw_reports, list):
        parser.error("reports file must contain a JSON array")
    summary = evaluate_reports(cases, raw_reports)
    payload = summary.to_dict()
    print(json.dumps(payload, indent=2, sort_keys=True) if args.as_json else _format_text(payload))
    return 0 if summary.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
