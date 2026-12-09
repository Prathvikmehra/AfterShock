# The evidence ledger

AFTERSHOCK never reports a confidence percentage. Every item in an impact report is
exactly one of four types, and every item carries evidence IDs.

## The four types

| Type | Meaning | Must have |
|---|---|---|
| `fact` | Explicitly stated in a cited source | At least one evidence ID whose passage states it |
| `inference` | Suggested by cited dependencies or behavior, but not stated | Evidence IDs for each premise, plus a short reasoning note |
| `conflict` | Retrieved sources disagree | Two or more evidence IDs, each stating a different value or claim |
| `unknown` | The available evidence does not establish an answer | A statement of what is missing (evidence IDs optional) |

### Examples

- **fact**: "Provider requests can take up to 5s." (architecture doc, v1.8, section 3.2)
- **inference**: "A 3s timeout is shorter than the documented 5s provider latency, so some valid requests may be retried." (premises: the timeout config plus the architecture doc)
- **conflict**: "Runbook says 2 retries; config specifies 3." (two passages, two values)
- **unknown**: "No source establishes whether the payment adapter is idempotent."

## Rules

1. **No type, no claim.** A claim without a type is rejected.
2. **No evidence, no fact.** A `fact` or `conflict` with no valid evidence IDs is rejected.
3. **Unknown is a valid answer.** If retrieval finds nothing relevant, the system returns `unknown`. It must never fill the gap with a guess.
4. **Inferences are labeled as inferences.** Never present an inference in the `fact` type.
5. **No invented numbers.** No confidence scores, no probability of failure.
6. **Version eligibility.** Evidence must come from a source version that is eligible for the selected as-of version.
7. **Workspace isolation.** Evidence must belong to the requesting workspace.

## Claim schema (starting point)

```json
{
  "analysis_id": "uuid",
  "claims": [
    {
      "id": "uuid",
      "type": "fact | inference | conflict | unknown",
      "statement": "Provider requests can take up to 5 seconds.",
      "affected_services": ["payment-adapter"],
      "evidence_ids": ["chunk_uuid_1"],
      "reasoning": "Only for inference: how the premises lead to the statement.",
      "missing": "Only for unknown: what evidence would be needed."
    }
  ]
}
```

The exact schema is defined in code (`apps/api`) and exported as OpenAPI. This document describes intent.

## What validation can and cannot check

| Check | Automated? |
|---|---|
| Every evidence ID exists | Yes, deterministic |
| Evidence belongs to the workspace | Yes, deterministic |
| Evidence belongs to an eligible source version | Yes, deterministic |
| Claim type matches its required fields | Yes, deterministic |
| The cited passage actually **supports** the claim | Not fully. Measured through evaluation and human review |

Checking that a citation exists is not the same as checking that it supports a claim. Claim-support quality is reported as its own metric in the evaluation suite.

## Conflict detection scope

The first supported case: the same setting on the same service has different values in different sources (timeouts, retry counts, limits). Detecting arbitrary contradictions across a repository is out of scope for the MVP.

## Relationship origins

Service relationships are tagged with where they came from:

| Origin | Example |
|---|---|
| `specification` | An OpenAPI reference between services |
| `configuration` | A config file naming another service |
| `inferred` | A model-suggested candidate (always labeled, never shown as documented) |