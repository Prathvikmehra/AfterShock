"""Evidence ledger claim schemas.

Every claim is exactly one of ``fact``, ``inference``, ``conflict`` or
``unknown`` and carries the fields required by ``docs/evidence-ledger.md``.
Invalid output raises a validation error; it is never silently repaired.
"""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator

# Confidence percentages are forbidden anywhere in generated claims. A bare
# percent sign is rejected as well so "94%" cannot slip through as prose.
_CONFIDENCE_PATTERN = re.compile(r"\bconfidence\b|%", re.IGNORECASE)


class ClaimType(StrEnum):
    FACT = "fact"
    INFERENCE = "inference"
    CONFLICT = "conflict"
    UNKNOWN = "unknown"


class Claim(BaseModel):
    """A single validated claim with type-specific evidence requirements."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    type: ClaimType
    statement: str = Field(min_length=1)
    affected_services: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    reasoning: str | None = None
    missing: str | None = None

    @model_validator(mode="after")
    def _check_invariants(self) -> Claim:
        if not self.id.strip():
            raise ValueError("id must not be blank")
        if not self.statement.strip():
            raise ValueError("statement must not be blank")
        if any(not service.strip() for service in self.affected_services):
            raise ValueError("affected_services must not contain blank values")
        if any(not evidence_id.strip() for evidence_id in self.evidence_ids):
            raise ValueError("evidence_ids must not contain blank values")
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("evidence_ids must not contain duplicates")

        self._check_no_confidence()
        self._check_type_fields()
        return self

    def _check_no_confidence(self) -> None:
        for name in ("statement", "reasoning", "missing"):
            value = getattr(self, name)
            if value is not None and _CONFIDENCE_PATTERN.search(value):
                raise ValueError(f"{name} must not contain confidence percentages")

    def _check_type_fields(self) -> None:
        evidence_count = len(self.evidence_ids)
        if self.type is ClaimType.FACT:
            if evidence_count < 1:
                raise ValueError("fact requires at least one evidence ID")
            if self.reasoning is not None:
                raise ValueError("reasoning is only allowed for inference claims")
            if self.missing is not None:
                raise ValueError("missing is only allowed for unknown claims")
        elif self.type is ClaimType.INFERENCE:
            if evidence_count < 1:
                raise ValueError("inference requires at least one evidence ID")
            if self.reasoning is None or not self.reasoning.strip():
                raise ValueError("inference requires non-empty reasoning")
            if self.missing is not None:
                raise ValueError("missing is only allowed for unknown claims")
        elif self.type is ClaimType.CONFLICT:
            if evidence_count < 2:
                raise ValueError("conflict requires at least two distinct evidence IDs")
            if self.reasoning is not None:
                raise ValueError("reasoning is only allowed for inference claims")
            if self.missing is not None:
                raise ValueError("missing is only allowed for unknown claims")
        elif self.type is ClaimType.UNKNOWN:
            if self.missing is None or not self.missing.strip():
                raise ValueError("unknown requires a non-empty missing explanation")
            if self.reasoning is not None:
                raise ValueError("reasoning is only allowed for inference claims")


class ClaimReport(BaseModel):
    """Structured claim output for one analysis."""

    model_config = ConfigDict(extra="forbid")

    analysis_id: str = Field(min_length=1)
    claims: list[Claim]
