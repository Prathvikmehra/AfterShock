"""Deterministic citation validation for evidence ledger claims.

Validation checks existence, workspace ownership and source-version eligibility
for every cited evidence ID. It does not judge whether a passage supports a
claim; that quality question is measured by evaluation and human review.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from app.schemas import Claim

IssueReason = Literal["missing", "cross_workspace", "ineligible_version"]


@dataclass(frozen=True)
class EvidenceRecord:
    """The minimum evidence metadata required for citation validation."""

    evidence_id: str
    workspace_id: str
    source_version: str


@dataclass(frozen=True)
class CitationIssue:
    """One citation that failed deterministic validation."""

    claim_id: str
    evidence_id: str
    reason: IssueReason


@dataclass(frozen=True)
class CitationValidationResult:
    """Summary returned when every citation passes validation."""

    claims_checked: int
    evidence_ids_checked: tuple[str, ...]


class CitationValidationError(ValueError):
    """Raised when one or more citations are missing or ineligible."""

    def __init__(self, issues: Sequence[CitationIssue]) -> None:
        self.issues = tuple(issues)
        details = "; ".join(
            f"{issue.claim_id}:{issue.evidence_id} ({issue.reason})" for issue in self.issues
        )
        super().__init__(f"citation validation failed: {details}")


def validate_citations(
    claims: Sequence[Claim],
    *,
    workspace_id: str,
    eligible_source_versions: Collection[str],
    evidence: Mapping[str, EvidenceRecord],
) -> CitationValidationResult:
    """Validate every cited evidence ID, raising on any violation.

    An evidence ID must exist in ``evidence``, belong to ``workspace_id`` and
    come from a version in ``eligible_source_versions``. Issues are collected
    in claim/evidence order so the failure is deterministic.
    """
    eligible = set(eligible_source_versions)
    issues: list[CitationIssue] = []
    checked: list[str] = []

    for claim in claims:
        for evidence_id in claim.evidence_ids:
            checked.append(evidence_id)
            record = evidence.get(evidence_id)
            if record is None:
                issues.append(CitationIssue(claim.id, evidence_id, "missing"))
            elif record.workspace_id != workspace_id:
                issues.append(CitationIssue(claim.id, evidence_id, "cross_workspace"))
            elif record.source_version not in eligible:
                issues.append(CitationIssue(claim.id, evidence_id, "ineligible_version"))

    if issues:
        raise CitationValidationError(issues)
    return CitationValidationResult(
        claims_checked=len(claims),
        evidence_ids_checked=tuple(checked),
    )
