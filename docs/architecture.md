# Architecture

AFTERSHOCK is a bounded RAG workflow. It is deliberately not an agent system.

```text
Repository / uploads
        |
        v
Ingestion worker
  parse -> normalize -> version -> chunk -> embed
        |
        v
PostgreSQL + pgvector
  source versions, chunks, relationships, analyses
        |
        v
FastAPI
  authorize -> retrieve -> expand evidence -> generate -> validate
        |
        v
Next.js
  report, evidence drawer, service map, evaluation dashboard
```

## Components

| Component | Path | Responsibility |
|---|---|---|
| Web app | `apps/web` | UI: report, evidence drawer, source versions, ingestion status, evaluation dashboard |
| API | `apps/api` | Auth, retrieval, evidence expansion, generation, validation, OpenAPI schema |
| Ingestion worker | `workers/ingestion` | Parse, normalize, version, chunk, embed; durable job queue |
| Shared types | `packages/shared-types` | TypeScript types generated from the API's OpenAPI schema |
| Database | `infra/` | PostgreSQL with pgvector; migrations |
| Evals | `evals/` | Reviewed cases and retrieval runners |
| Sample data | `data/sample-workspace` | Synthetic commerce workspace |

## Ingestion

| Input | Chunking |
|---|---|
| Markdown | By heading |
| OpenAPI | By endpoint and schema |
| Configuration | Structured key-value sections |
| Prose | Roughly 300-700 tokens as an initial experiment, not a fixed optimum |

Requirements:

- Every chunk keeps file path, source version and line range.
- Content is hashed; unchanged chunks are not re-embedded.
- Parsing is deterministic: identical input yields identical chunks and hashes.
- Jobs are idempotent and retry-safe. Progress and failure states are persisted.
- Malformed, empty, oversized and non-UTF-8 files fail gracefully with a recorded reason.
- Uploaded content is never executed.

Job states: `uploaded -> queued -> parsing -> chunking -> embedding -> ready`, with `failed` reachable from any processing state and `failed -> queued` on retry.

## Versioning

- A source has many **source versions**. A version is an immutable snapshot.
- Documents are never overwritten in place. A new upload creates a new version.
- An analysis stores the selected as-of version. Retrieval filters to eligible versions inside the query.
- MVP: snapshots with an explicit version selector. Validity intervals are a later extension.

## Retrieval

1. Extract service names, identifiers and changed parameters from the proposal.
2. Apply workspace permissions and selected source versions **inside the query, before ranking**.
3. Run PostgreSQL full-text search and pgvector similarity.
4. Merge rankings (rank fusion).
5. Expand a small, bounded number of documented relationships (start with one hop).
6. Optionally rerank. Only added if measurements show the quality gain justifies latency and cost.

All limits (candidate count, hop count, token budget) are named constants, never unbounded.

Start with exact vector search on a small corpus. Benchmark an approximate index only when scale justifies it.

## Generation and validation

1. One generation call returns structured claims (see [evidence-ledger.md](evidence-ledger.md)).
2. Output that does not match the schema is rejected. It is not silently repaired.
3. Deterministic validation checks every evidence ID: exists, same workspace, eligible version.
4. Retrieved text is data. It cannot alter the system's instructions.

## Relationships

A `relationships` table with bounded traversal is enough for the MVP. No graph database. Each row records its origin: `specification`, `configuration` or `inferred`.

## Caching

- Exact-match cache key: workspace, permissions, source versions, proposal, model, prompt version.
- **No semantic caching** at first. Small value changes (`3s` vs `8s`) can change the question.

## Performance budget (targets to test, not claims)

| Area | Target |
|---|---|
| Retrieval latency | p95 under 500 ms on a defined demo workload |
| End-to-end report | p95 under 10 s, excluding ingestion |
| Ingestion | Unchanged content never re-embedded |
| Context | Explicit token budget per analysis |
| Isolation | Zero cross-workspace results in the security suite |
| Frontend | Core report usable without loading 3D |

Record dataset size, concurrency, hardware, provider and cache state beside every benchmark. Record timing and token usage per stage.

## Failure handling

- Timeouts, bounded retries and request cancellation on every external call.
- Immediate "retrieving evidence" feedback in the UI.
- Provider outage: report the failure honestly, never return a partial report as complete.

## Security boundaries

- Workspace access is enforced before retrieval; the same rules cover graph edges, evidence drawers and caches.
- Provider keys are server-side only.
- Row-level security can help, but privileged roles can bypass it. Tests must run as the application role.
- Sources and all derived data can be deleted.