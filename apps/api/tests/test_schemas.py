import pytest
from pydantic import ValidationError

from app.schemas import Claim, ClaimReport, ClaimType


def make_claim(**overrides: object) -> Claim:
    payload: dict[str, object] = {
        "id": "claim-1",
        "type": "fact",
        "statement": "Provider requests can take up to 5 seconds.",
        "affected_services": ["payment-adapter"],
        "evidence_ids": ["chunk-1"],
    }
    payload.update(overrides)
    return Claim.model_validate(payload)


@pytest.mark.parametrize(
    "payload",
    [
        {"type": "fact", "evidence_ids": ["chunk-1"]},
        {"type": "inference", "evidence_ids": ["chunk-1"], "reasoning": "3s is below 5s."},
        {"type": "conflict", "evidence_ids": ["chunk-1", "chunk-2"]},
        {"type": "unknown", "evidence_ids": [], "missing": "No source mentions idempotency."},
    ],
)
def test_valid_claims_of_all_four_types(payload: dict[str, object]) -> None:
    claim = make_claim(**payload)
    assert claim.type is ClaimType(payload["type"])


@pytest.mark.parametrize(
    "overrides",
    [
        {"type": "opinion"},
        {"type": "high-confidence"},
        {"statement": "94% confident this breaks checkout."},
        {"statement": "High confidence that checkout fails."},
        {"confidence": 0.94},
        {"evidence_ids": []},
        {"evidence_ids": ["chunk-1", "chunk-1"]},
        {"evidence_ids": ["  "]},
        {"reasoning": "Should not appear on a fact."},
        {"id": " "},
        {"statement": " "},
    ],
)
def test_fact_rejects_invalid_or_confidence_output(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        make_claim(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        {"evidence_ids": []},
        {"reasoning": None},
        {"reasoning": "   "},
        {"reasoning": "Roughly 80% sure."},
        {"missing": "Not allowed on inference."},
    ],
)
def test_inference_requires_evidence_and_reasoning(overrides: dict[str, object]) -> None:
    base: dict[str, object] = {
        "type": "inference",
        "reasoning": "3s timeout is shorter than the documented 5s latency.",
    }
    base.update(overrides)
    with pytest.raises(ValidationError):
        make_claim(**base)


@pytest.mark.parametrize(
    "overrides",
    [
        {"evidence_ids": ["chunk-1"]},
        {"evidence_ids": []},
        {"evidence_ids": ["chunk-1", "chunk-1"]},
        {"reasoning": "Not allowed on conflict."},
        {"missing": "Not allowed on conflict."},
    ],
)
def test_conflict_requires_two_distinct_evidence_ids(overrides: dict[str, object]) -> None:
    base: dict[str, object] = {
        "type": "conflict",
        "evidence_ids": ["chunk-1", "chunk-2"],
    }
    base.update(overrides)
    with pytest.raises(ValidationError):
        make_claim(**base)


@pytest.mark.parametrize(
    "overrides",
    [
        {"missing": None},
        {"missing": "  "},
        {"reasoning": "Not allowed on unknown."},
        {"evidence_ids": ["chunk-1", "chunk-1"]},
    ],
)
def test_unknown_requires_missing_explanation(overrides: dict[str, object]) -> None:
    base: dict[str, object] = {
        "type": "unknown",
        "evidence_ids": [],
        "missing": "No source states whether payment is idempotent.",
    }
    base.update(overrides)
    with pytest.raises(ValidationError):
        make_claim(**base)


def test_unknown_accepts_optional_evidence() -> None:
    claim = make_claim(
        type="unknown",
        evidence_ids=["chunk-1"],
        missing="No source states the adapter's idempotency behavior.",
    )
    assert claim.evidence_ids == ["chunk-1"]


def test_claim_report_rejects_extra_and_invalid_claims() -> None:
    report = ClaimReport.model_validate(
        {
            "analysis_id": "analysis-1",
            "claims": [
                {
                    "id": "claim-1",
                    "type": "fact",
                    "statement": "Checkout timeout is 3000 ms.",
                    "evidence_ids": ["chunk-1"],
                }
            ],
        }
    )
    assert report.claims[0].type is ClaimType.FACT

    with pytest.raises(ValidationError):
        ClaimReport.model_validate({"analysis_id": "analysis-1", "claims": [], "score": 0.9})
