# AFTERSHOCK

**Evidence-backed change-impact analysis for software teams.**

> "If we change this API, config, or service, what might break, and what evidence supports that?"

AFTERSHOCK ingests your API specs, architecture docs, configs, incidents and
runbooks, then produces a **cited impact report** for a proposed change. It does
not predict production failures. It surfaces documented dependencies, plausible
risks, conflicting evidence, and unanswered questions.

## What makes it different

1. **Time-aware** - analyze a change using only sources available as of a chosen version.
2. **Evidence ledger, not confidence scores** - every result is a `fact`, `inference`, `conflict`, or `unknown`, each with citations.
3. **Scenario comparison** - edit the proposal and see how the evidence-backed report changes.

## Example output

```text
Change: Checkout timeout 8s -> 3s

Potentially affected:  Payment adapter, checkout retries, order confirmation
Evidence:              Architecture doc: provider calls can take up to 5s
Conflict:              Runbook says 2 retries; config says 3
Unknown:               No evidence establishes whether the adapter is idempotent
Suggested checks:      Test delayed provider responses; verify idempotency
```

## Stack (proposed)

Next.js + TypeScript - FastAPI - PostgreSQL + pgvector - ingestion worker - Docker

## Repository layout

| Path | Purpose |
|---|---|
| `apps/web` | Next.js frontend |
| `apps/api` | FastAPI backend |
| `workers/ingestion` | parse, version, chunk, embed |
| `packages/shared-types` | generated API types |
| `data/sample-workspace` | synthetic commerce workspace (clearly labeled synthetic) |
| `evals` | reviewed eval cases and retrieval runners |
| `infra` | docker-compose and migrations |
| `docs` | architecture, evidence ledger, ADRs |

## Project status

Early stage: scaffold only. See [Issues](../../issues) and the roadmap in `docs/`.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). Look for issues labeled
`good first issue` or `help wanted`. Pick a `track:` label that matches your skills.

## Non-negotiable rules

- Every tenant-data query filters by `workspace_id`
- Source versions are never overwritten
- Every claim carries evidence IDs
- Results are typed fact / inference / conflict / unknown, with no invented confidence %
- Uploaded content is data, never executed
- No new dependency without an ADR in `docs/decisions/`

## License

MIT