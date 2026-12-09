# Roadmap

Scope is deliberately narrow so each phase can finish.

## Phase 1: MVP

- Markdown, OpenAPI and config ingestion with source versioning
- Hybrid retrieval (full-text + pgvector + rank fusion)
- Structured claims and the fact / inference / conflict / unknown ledger
- Citation validator
- Impact report and evidence drawer
- Evaluation runner and dashboard
- 2D service map with a list alternative
- Synthetic sample workspace and seeded evaluation cases

## Phase 2

- Authentication and workspaces
- Repository importer
- Scenario comparison (edit a proposal, diff the reports)
- Narrow conflict detection (same setting, same service)

## Phase 3

- 3D service map (lazy-loaded; the report never depends on it)
- Reranking, if measurements justify it
- Approximate vector index, if scale justifies it

## Out of scope (for now)

Autonomous code changes, Kubernetes, a separate graph database, multi-agent systems, full-repository semantic code analysis, real-time production monitoring, ten integrations.

## Issue tracks

| Track label | Area |
|---|---|
| `track: ingestion` | Parsers, chunking, hashing, job queue |
| `track: backend` | API, retrieval, claims, validation |
| `track: frontend` | Report, drawer, selectors, status UI |
| `track: evals` | Cases, runners, metrics, dashboard data |
| `track: docs` | Documentation, tutorials, diagrams |
| `track: infra` | Docker, migrations, CI |
| `track: data` | Synthetic sample workspace |

## Cut order if time is tight

Cut integrations and animation first. Never cut evidence quality, tests, security checks or deployment.