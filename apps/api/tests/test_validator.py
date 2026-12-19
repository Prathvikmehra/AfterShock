import pytest

from app.schemas import Claim
from app.validator import (
    CitationIssue,
    CitationValidationError,
    EvidenceRecord,
    validate_citations,
)

WORKSPACE = "workspace-alpha"
ELIGIBLE_VERSIONS = {"v1.8"}

EVIDENCE = {
    "chunk-1": EvidenceRecord("chunk-1", WORKSPACE, "v1.8"),
    "chunk-2": EvidenceRecord("chunk-2", WORKSPACE, "v1.8"),
    "chunk-other-workspace": EvidenceRecord("chunk-other-workspace", "workspace-beta", "v1.8"),
    "chunk-old-version": EvidenceRecord("chunk-old-version", WORKSPACE, "v1.7"),
}


def make_claim(**overrides: object) -> Claim:
    payload: dict[str, object] = {
        "id": "claim-fact",
        "type": "fact",
        "statement": "Provider authorization requests can take up to 5 seconds.",
        "evidence_ids": ["chunk-1"],
    }
    payload.update(overrides)
    return Claim.model_validate(payload)


def validate(claims: list[Claim]):
    return validate_citations(
        claims,
        workspace_id=WORKSPACE,
        eligible_source_versions=ELIGIBLE_VERSIONS,
        evidence=EVIDENCE,
    )


def test_valid_claims_pass_and_are_counted() -> None:
    claims = [
        make_claim(),
        make_claim(
            id="claim-inference",
            type="inference",
            evidence_ids=["chunk-1"],
            reasoning="A 3s timeout is shorter than the documented 5s provider latency.",
        ),
        make_claim(
            id="claim-conflict",
            type="conflict",
            evidence_ids=["chunk-1", "chunk-2"],
        ),
        make_claim(
            id="claim-unknown",
            type="unknown",
            evidence_ids=[],
            missing="No source establishes whether the adapter is idempotent.",
        ),
    ]
    result = validate(claims)
    assert result.claims_checked == 4
    assert result.evidence_ids_checked == ("chunk-1", "chunk-1", "chunk-1", "chunk-2")


def test_missing_evidence_id_is_rejected() -> None:
    claim = make_claim(evidence_ids=["chunk-does-not-exist"])
    with pytest.raises(CitationValidationError) as exc_info:
        validate([claim])
    assert exc_info.value.issues == (
        CitationIssue("claim-fact", "chunk-does-not-exist", "missing"),
    )


def test_cross_workspace_citation_is_rejected() -> None:
    claim = make_claim(evidence_ids=["chunk-other-workspace"])
    with pytest.raises(CitationValidationError) as exc_info:
        validate([claim])
    assert exc_info.value.issues == (
        CitationIssue("claim-fact", "chunk-other-workspace", "cross_workspace"),
    )


def test_ineligible_source_version_is_rejected() -> None:
    claim = make_claim(evidence_ids=["chunk-old-version"])
    with pytest.raises(CitationValidationError) as exc_info:
        validate([claim])
    assert exc_info.value.issues == (
        CitationIssue("claim-fact", "chunk-old-version", "ineligible_version"),
    )


def test_all_issues_are_reported_deterministically_in_claim_order() -> None:
    claims = [
        make_claim(
            id="claim-a",
            type="conflict",
            evidence_ids=["chunk-1", "chunk-other-workspace"],
        ),
        make_claim(id="claim-b", evidence_ids=["chunk-missing", "chunk-old-version"]),
    ]
    with pytest.raises(CitationValidationError) as exc_info:
        validate(claims)
    assert exc_info.value.issues == (
        CitationIssue("claim-a", "chunk-other-workspace", "cross_workspace"),
        CitationIssue("claim-b", "chunk-missing", "missing"),
        CitationIssue("claim-b", "chunk-old-version", "ineligible_version"),
    )


def test_unknown_without_evidence_is_allowed() -> None:
    claim = make_claim(
        type="unknown",
        evidence_ids=[],
        missing="No source states whether the adapter is idempotent.",
    )
    result = validate([claim])
    assert result.claims_checked == 1
    assert result.evidence_ids_checked == ()
