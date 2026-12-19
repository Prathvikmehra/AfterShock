"""Evaluation case schema, validation and loading (standard library only)."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CLAIM_TYPES = ("fact", "inference", "conflict", "unknown")
REQUIRED_FIELDS = (
    "id",
    "workspace_id",
    "as_of_version",
    "proposal",
    "expected_claim_types",
    "expected_evidence_paths",
    "should_be_unknown",
)
_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_VERSION_PATTERN = re.compile(r"^v[0-9]+(?:\.[0-9]+)*$")


class CaseValidationError(ValueError):
    def __init__(self, errors: Sequence[str]) -> None:
        self.errors = tuple(errors)
        super().__init__("invalid evaluation case(s): " + "; ".join(self.errors))


@dataclass(frozen=True)
class EvalCase:
    id: str
    workspace_id: str
    as_of_version: str
    proposal: str
    expected_claim_types: tuple[str, ...]
    expected_evidence_paths: tuple[str, ...]
    should_be_unknown: bool


def _validate_string_array(
    value: object,
    *,
    field: str,
    source: str,
    errors: list[str],
    allow_empty: bool,
    allowed_values: Sequence[str] | None = None,
) -> list[str] | None:
    if not isinstance(value, list):
        errors.append(f"{source}: '{field}' must be an array")
        return None
    valid = True
    for index, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            errors.append(f"{source}: '{field}[{index}]' must be a non-empty string")
            valid = False
        elif allowed_values is not None and item not in allowed_values:
            errors.append(
                f"{source}: '{field}[{index}]' must be one of {list(allowed_values)}, got {item!r}"
            )
            valid = False
    if not allow_empty and not value:
        errors.append(f"{source}: '{field}' must contain at least one item")
    strings = [item for item in value if isinstance(item, str)]
    if len(set(strings)) != len(strings):
        errors.append(f"{source}: '{field}' must not contain duplicates")
    return [item for item in value if isinstance(item, str)] if valid else None


def validate_case_payload(payload: object, *, source: str = "case") -> list[str]:
    """Return every schema violation for one decoded case payload."""
    if not isinstance(payload, dict):
        return [f"{source}: expected a JSON object"]
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in payload:
            errors.append(f"{source}: missing required field '{field}'")
    for field in sorted(set(payload) - set(REQUIRED_FIELDS)):
        errors.append(f"{source}: unexpected field '{field}'")
    for field, pattern, message in (
        ("id", _ID_PATTERN, "must be lowercase kebab-case"),
        ("workspace_id", _ID_PATTERN, "must be lowercase kebab-case"),
        ("as_of_version", _VERSION_PATTERN, "must look like 'v1.8'"),
    ):
        if field in payload and (
            not isinstance(payload[field], str) or not pattern.fullmatch(payload[field])
        ):
            errors.append(f"{source}: '{field}' {message}")
    if "proposal" in payload and (
        not isinstance(payload["proposal"], str) or not payload["proposal"].strip()
    ):
        errors.append(f"{source}: 'proposal' must be a non-empty string")

    expected_types = None
    if "expected_claim_types" in payload:
        expected_types = _validate_string_array(
            payload["expected_claim_types"],
            field="expected_claim_types",
            source=source,
            errors=errors,
            allow_empty=False,
            allowed_values=CLAIM_TYPES,
        )
    expected_paths = None
    if "expected_evidence_paths" in payload:
        expected_paths = _validate_string_array(
            payload["expected_evidence_paths"],
            field="expected_evidence_paths",
            source=source,
            errors=errors,
            allow_empty=True,
        )
    should_be_unknown = payload.get("should_be_unknown")
    if "should_be_unknown" in payload and not isinstance(should_be_unknown, bool):
        errors.append(f"{source}: 'should_be_unknown' must be a boolean")
    elif should_be_unknown is True:
        if expected_types is not None and expected_types != ["unknown"]:
            errors.append(
                f"{source}: 'should_be_unknown: true' requires expected_claim_types == ['unknown']"
            )
        if expected_paths is not None and expected_paths:
            errors.append(
                f"{source}: 'should_be_unknown: true' requires expected_evidence_paths == []"
            )
    return errors


def load_cases(cases_dir: str | Path) -> list[EvalCase]:
    """Load and validate every case JSON in ``cases_dir`` (skipping schemas)."""
    root = Path(cases_dir)
    paths = sorted(p for p in root.glob("*.json") if not p.name.endswith(".schema.json"))
    if not paths:
        raise CaseValidationError([f"{root}: no evaluation case files found"])

    errors: list[str] = []
    cases: list[EvalCase] = []
    seen: dict[str, str] = {}
    for path in paths:
        try:
            payload: Any = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{path.name}: could not read JSON ({exc})")
            continue
        case_errors = validate_case_payload(payload, source=path.name)
        if case_errors:
            errors.extend(case_errors)
            continue
        case = EvalCase(
            id=payload["id"],
            workspace_id=payload["workspace_id"],
            as_of_version=payload["as_of_version"],
            proposal=payload["proposal"],
            expected_claim_types=tuple(payload["expected_claim_types"]),
            expected_evidence_paths=tuple(payload["expected_evidence_paths"]),
            should_be_unknown=payload["should_be_unknown"],
        )
        if case.id in seen:
            errors.append(
                f"{path.name}: duplicate case id {case.id!r} (also used by {seen[case.id]})"
            )
            continue
        seen[case.id] = path.name
        cases.append(case)
    if errors:
        raise CaseValidationError(errors)
    return cases
