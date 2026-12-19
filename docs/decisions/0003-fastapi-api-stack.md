# 0003: FastAPI and Pydantic v2 for the API service

- **Status:** Proposed
- **Date:** 2026-12-19
- **Author:** @kunal1902-cmd

## Problem

The API scaffold (issue #15) needs a typed HTTP framework and schema layer that
can expose `/health`, validate Evidence Ledger claims deterministically and
generate the OpenAPI schema used for `packages/shared-types`.

## Options considered

1. **FastAPI + Pydantic v2.** Typed request/response models, OpenAPI generation
   out of the box, strict validation with `extra="forbid"`, and a test client
   built on `httpx`. Matches the planned stack in `README.md`.
2. **Flask + dataclasses or marshmallow.** Smaller core, but schema validation
   and OpenAPI generation need additional glue, and response models are not
   validated by default.
3. **Django REST Framework.** Mature ecosystem, but heavier than needed for a
   small JSON API and not part of the documented stack.

## Decision

Use FastAPI with Pydantic v2 for the API service. Development-only tooling is
`pytest`, `ruff` and `httpx` (for the FastAPI test client).

## Cost

Adds FastAPI, Pydantic, and their transitive dependencies; dev environments
also install pytest, ruff and httpx. All are MIT/BSD-licensed and widely
maintained. The API remains a pure JSON service, so the dependency surface is
limited to the packages above.

## Consequences

Claim schemas and validation rules stay in one typed place and OpenAPI output
can feed `packages/shared-types` later. Invalid model output raises validation
errors instead of being silently repaired. Revisit only if the API needs a
capability FastAPI cannot provide.
