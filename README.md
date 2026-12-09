# AFTERSHOCK

**Evidence-backed change-impact analysis for software teams.**

> "If we change this API, config, or service, what might break, and what evidence supports that?"

AFTERSHOCK ingests a team's API specs, architecture docs, configuration files, pull requests, incident reports and runbooks. Given a proposed change, it produces a **cited impact report**: what is documented, what is inferred, where sources disagree, and what nobody knows yet.

It does **not** predict production failures. It surfaces documented dependencies, plausible risks, contradictory evidence and unanswered questions, and it shows the exact source passage behind every claim.

> **Status: early stage.** The repository is a scaffold. Everything below describes the design contributors are building toward. Items marked *(planned)* do not exist yet.

---

## Table of contents

1. [Example](#example)
2. [What makes it different](#what-makes-it-different)
3. [How AI/ML is used](#how-aiml-is-used)
4. [How web development is used](#how-web-development-is-used)
5. [System architecture](#system-architecture)
6. [The evidence ledger](#the-evidence-ledger)
7. [Data model](#data-model)
8. [Security model](#security-model)
9. [Evaluation and performance](#evaluation-and-performance)
10. [Repository layout](#repository-layout)
11. [Roadmap](#roadmap)
12. [Contributing](#contributing)
13. [How this repo is automated](#how-this-repo-is-automated)
14. [Non-negotiable rules](#non-negotiable-rules)
15. [License](#license)

---

## Example

Input: *"Reduce the checkout timeout from 8 seconds to 3 seconds."*

```text
Change: Checkout timeout 8s -> 3s

Potentially affected:
  - Payment-provider adapter
  - Checkout retry behavior
  - Order confirmation workflow

Evidence (documented fact):
  - Architecture doc: provider requests can take up to 5s
  - Incident INC-214: retries caused duplicate payment attempts
  - Config: retries enabled

Inference:
  - A 3s timeout is shorter than the documented 5s provider latency,
    so some valid requests may be retried

Conflict:
  - Runbook says 2 retries; current configuration specifies 3

Unknown:
  - No source establishes whether the adapter is idempotent

Suggested checks:
  - Test delayed provider responses
  - Verify idempotency behavior
  - Review retry configuration with the service owner
```

Every line above links to a source passage, source version and file path.

## What makes it different

1. **Time-aware retrieval.** Analyze a change using only information available as of a chosen source version ("before release 1.8"). Source versions are snapshots and are never overwritten, so the same question can give different evidence before and after a documentation update.
2. **An evidence ledger, not confidence scores.** Every result is exactly one of `fact`, `inference`, `conflict` or `unknown`. There are no invented "94% confidence" badges.
3. **Scenario comparison** *(planned)*. Edit the proposal ("keep the timeout but disable retries") and see how the evidence-backed report changes. This compares analyses; it is not a production simulator.
4. **Inspectable relationships.** A service map shows documented dependencies. Selecting an edge opens the exact passage that supports it. A full 2D/list alternative always exists.

---

## How the website works

> These flows describe the target product. Items marked *(planned)* are not built yet.

### 1. First visit: try it without signing up

```mermaid
flowchart LR
    A[Landing page] --> B[Try sample workspace]
    B --> C[Service map and sources loaded]
    C --> D[Enter a proposed change]
    D --> E[Impact report]
    E --> F[Open evidence drawer]
    E --> G[Switch source version]
    E --> H[Ask an unsupported question]
    H --> I[Honest Unknown result]
```

The sample workspace is synthetic and needs no account. Visitors can see the whole product in about three minutes.

### 2. Analyzing a change

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web app
    participant A as API
    participant DB as PostgreSQL + pgvector
    participant M as LLM

    U->>W: Submit proposed change + source version
    W->>A: POST /analyses
    A->>A: Check workspace access
    A->>A: Extract services, identifiers, parameters
    A->>DB: Keyword + vector search (filtered by workspace and version)
    DB-->>A: Ranked passages
    A->>DB: Expand documented relationships (bounded)
    A->>M: Passages + request for structured claims
    M-->>A: Claims with evidence IDs
    A->>A: Validate IDs, versions, workspace
    A-->>W: Facts, inferences, conflicts, unknowns
    W-->>U: Report with evidence drawer
```

While this runs, the UI shows a live status ("Retrieving evidence", "Generating report") instead of a blank screen. Invalid model output is rejected, not shown.

### 3. Adding sources

```mermaid
stateDiagram-v2
    [*] --> Uploaded
    Uploaded --> Queued
    Queued --> Parsing
    Parsing --> Chunking
    Chunking --> Embedding
    Embedding --> Ready
    Parsing --> Failed
    Chunking --> Failed
    Embedding --> Failed
    Failed --> Queued: Retry
    Ready --> [*]
```

Users see each source's state, the failure reason and a retry button. Unchanged content is not embedded again.

### 4. Inspecting evidence

```mermaid
flowchart TD
    R[Impact report] --> C[Select a claim]
    C --> D[Evidence drawer opens]
    D --> P[Highlighted source passage]
    D --> V[Source version and file path]
    D --> O[Relationship origin: spec, config, or inferred]
    M[Service map] --> S[Select a service]
    S --> L[Related services highlight]
    L --> E[Select an edge]
    E --> D
```

The map and the report are two routes to the same evidence. A full 2D/list view works without the 3D map.

### 5. "What did we know at the time?"

```mermaid
flowchart LR
    Q[Same proposed change] --> V1[Source version 1.7]
    Q --> V2[Source version 1.8]
    V1 --> R1[Report A]
    V2 --> R2[Report B]
    R1 --> X[Differences highlighted]
    R2 --> X
```

Only sources that existed in the selected version are eligible for retrieval and citation.

### 6. Scenario comparison *(planned)*

```mermaid
flowchart LR
    A[Original proposal] --> RA[Report A]
    B[Edited proposal] --> RB[Report B]
    RA --> D[Side-by-side diff]
    RB --> D
    D --> N[New, removed and changed claims highlighted]
```

This compares evidence-backed reports. It is not a production simulator.

### Pages and screens

| Page | Purpose | Status |
|---|---|---|
| Landing | Pitch, interactive mini map, "Try sample workspace" | Phase 1 |
| Workspace | Services, sources, analyses, evaluations | Phase 1 |
| New analysis | Proposed-change form plus source-version selector | Phase 1 |
| Report | Cited facts, inferences, conflicts, unknowns, suggested checks | Phase 1 |
| Evidence drawer | Passage, version, origin | Phase 1 |
| Sources | Upload, ingestion progress, retry | Phase 1 |
| Service map | 2D first, 3D later | Phase 1 (2D), Phase 3 (3D) |
| Evaluation dashboard | Retrieval and claim-quality metrics | Phase 1 |
| Sign-in and workspaces | Accounts and memberships | Phase 2 |
| Scenario comparison | Side-by-side reports | Phase 2 |

## How AI/ML is used

AFTERSHOCK is a **retrieval-augmented generation (RAG)** system. We do not train models. The engineering work is in retrieval quality, validation and measurement, not in prompting alone.

### Where models are used

| Stage | Technique | Purpose |
|---|---|---|
| Ingestion | Embedding model | Turn each chunk of text into a vector for semantic search |
| Query | Entity extraction (rules first, model-assisted if it earns its cost) | Pull service names, identifiers and changed parameters out of the proposal |
| Retrieval | Hybrid search: PostgreSQL full-text + pgvector similarity, merged with rank fusion | Find relevant passages whether the match is by exact term or by meaning |
| Expansion | Bounded traversal of documented relationships | Pull in evidence from connected services (capped at a small number of hops) |
| Reranking | Optional cross-encoder or LLM reranker | Added only if measurements show the quality gain justifies latency and cost |
| Generation | One LLM call producing **structured claims**, each with evidence IDs | Draft the impact report |
| Validation | Deterministic code, not a model | Check that every cited ID exists, belongs to the workspace and belongs to an eligible source version |

### Principles

- **Retrieval before generation.** The model only sees passages the user is allowed to see and that match the selected source versions. Permission and version filters are applied *inside* the retrieval query, before ranking.
- **Structured output.** The model returns claims in a typed schema. Output that does not match the schema is rejected, not silently repaired.
- **"Unknown" is a valid answer.** If evidence is absent, the system says so. It is never encouraged to guess.
- **Citation validation is not truth validation.** We verify that a citation *exists and is eligible*. Whether it actually *supports* the claim is measured by evaluation (and human review for hard cases), not assumed.
- **Imported documents are untrusted data.** Text inside a retrieved chunk can never change the system's instructions. Prompt-injection cases are part of the evaluation set.
- **Start simple.** One embedding model, one generation model, a bounded workflow. No agent swarms, no separate graph database, no semantic cache (small config changes, like `3s` vs `8s`, change the question).

### Contradiction detection (narrow on purpose)

The first supported case is conflicting values for the same setting on the same service (for example, timeout or retry counts that differ between a runbook and a config file). Detecting every contradiction across a repository is explicitly out of scope for the MVP.

---

## How web development is used

| Layer | Technology | Notes |
|---|---|---|
| Frontend | Next.js + TypeScript | Report view, evidence drawer, source-version selector, ingestion status, evaluation dashboard |
| Styling | Tailwind CSS + accessible component primitives | Keyboard navigation, visible focus, text labels in addition to color |
| Motion | Motion | Subtle selection and highlighting transitions; respects `prefers-reduced-motion` |
| 3D | React Three Fiber + Drei | Lazy-loaded service map with demand rendering. Optional *(planned)* |
| API | FastAPI + typed schemas | Authorization, retrieval, evidence expansion, generation, validation |
| Types | OpenAPI-generated TypeScript in `packages/shared-types` | Frontend never hand-duplicates API types |
| Database | PostgreSQL + pgvector | Documents, versions, chunks, relationships, analyses and vectors in one place |
| Storage | S3-compatible object storage | Raw uploaded files and source snapshots |
| Background work | One ingestion worker with a durable job queue | Progress, failure and retry states are persisted and visible in the UI |
| Testing | Pytest, Vitest, Playwright | Unit, integration, end-to-end and security tests |
| Deployment | Docker | One web service, one API/worker deployment, managed database |

### UI design principles

- **The core report works without 3D.** The 3D map is a lazy-loaded enhancement, never a requirement. Mobile uses a report-first layout.
- **The visual is another way to inspect evidence,** not decoration. Selecting a service highlights related services, and selecting an edge opens its supporting passage.
- **Real states everywhere:** loading skeletons, empty states, ingestion failures, retry controls.
- **Works on a weak laptop.** Performance on ordinary hardware matters more than visual spectacle.

---

## System architecture

```text
Repository / uploads
        |
        v
Ingestion worker
  parse -> normalize -> version -> chunk -> embed
        |
        v
PostgreSQL (+ pgvector)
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

### Ingestion

- Markdown is split by headings; OpenAPI by endpoint and schema; configuration as structured key-value sections.
- Every chunk keeps its file path, source version and line range.
- Content is hashed so unchanged chunks are never re-embedded.
- Prose chunks start at roughly 300-700 tokens, as an experiment rather than a fixed optimum.

### Query workflow

```text
Proposed change
  -> extract service names, identifiers, changed parameters
  -> apply workspace permissions + selected source versions
  -> keyword search + vector search
  -> merge rankings (rank fusion)
  -> expand a small number of documented relationships
  -> optional rerank
  -> generate structured claims with evidence IDs
  -> validate IDs and source-version eligibility
  -> render facts, inferences, conflicts and unknowns
```

### Relationships

Relationships carry an **origin**: explicit specification, configuration reference, or model-inferred candidate. Inferred relationships are always labeled as such. A relationship table with bounded traversal is enough for the first version; no graph database is needed.

---

## The evidence ledger

| Type | Meaning |
|---|---|
| **Fact** | Explicitly stated in a cited source |
| **Inference** | Suggested by cited dependencies or behavior |
| **Conflict** | Retrieved sources disagree |
| **Unknown** | The available evidence does not establish an answer |

Full definitions and examples will live in `docs/evidence-ledger.md`.

---

## Data model

Core entities (all scoped by `workspace_id`):

```text
workspaces, memberships
sources, source_versions, chunks
services, relationships
analyses, analysis_claims
evaluation_cases, evaluation_runs
```

---

## Security model

- Workspace access is enforced **before** retrieval, and the same rules apply to graph edges, the evidence drawer and caches.
- Imported documents are untrusted data and are never executed.
- Provider keys stay server-side.
- File size, job count and query rate are limited.
- Sources and all derived data (chunks, embeddings, relationships) can be deleted.
- A dedicated test tries to retrieve another workspace's document and must fail. Tests run as the application database role, not a privileged one that could bypass row-level security.

Report vulnerabilities through [SECURITY.md](SECURITY.md), not public issues.

---

## Evaluation and performance

We measure instead of claiming. A synthetic commerce workspace (clearly labeled synthetic) with about six services, versioned documents, seeded inconsistencies and incident reports is used to build a human-reviewed evaluation set covering:

- Direct factual questions
- Cross-document impact questions
- Version-sensitive questions
- Conflicting configuration values
- Unanswerable questions
- Prompt-injection attempts
- Cross-workspace access attempts

Retrieval strategies are compared: keyword, vector, hybrid, hybrid plus relationship expansion, and reranking if added. Retrieval recall, claim support, citation correctness, unknown handling, latency and cost are reported **separately**.

### Initial engineering targets (to test, not claims)

| Area | Target |
|---|---|
| Retrieval latency | p95 under 500 ms on a defined demo workload |
| End-to-end report | p95 under 10 s, excluding ingestion |
| Ingestion | Unchanged content is not embedded again |
| Isolation | Zero cross-workspace results in the security suite |
| Frontend | Core report usable without loading 3D |

Every benchmark records dataset size, concurrency, hardware, provider and cache conditions.

---

## Repository layout

| Path | Purpose |
|---|---|
| `apps/web` | Next.js frontend |
| `apps/api` | FastAPI backend |
| `workers/ingestion` | Parse, version, chunk and embed |
| `packages/shared-types` | Generated API types |
| `data/sample-workspace` | Synthetic commerce workspace |
| `evals` | Reviewed eval cases and retrieval runners |
| `infra` | Docker Compose and migrations |
| `docs` | Architecture, evidence ledger, ADRs |
| `.github` | Workflows, issue and PR templates |

---

## Roadmap

**Phase 1: MVP**
- Markdown, OpenAPI and config ingestion with source versioning
- Hybrid retrieval
- Cited impact report with the fact / inference / conflict / unknown ledger
- Evidence drawer with highlighted passages
- Evaluation runner and dashboard
- 2D service map

**Phase 2**
- Authentication and workspaces
- Repository importer
- Scenario comparison
- Narrow conflict detection

**Phase 3**
- 3D service map
- Reranking (if measurements justify it)
- Approximate vector index when scale justifies it

**Out of scope for now:** autonomous code changes, Kubernetes, a separate graph database, agent swarms, full-repository semantic code analysis, real-time production monitoring.

---

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) first.

1. Browse [open issues](../../issues) and pick one labeled `good first issue` or `help wanted`.
2. Pick a track: `frontend`, `backend`, `ingestion`, `evals`, `docs`, `infra` or `data`.
3. Comment **`/claim`** on the issue. You are assigned automatically and have **30 hours** to open a PR before the issue is released.
4. Open a PR with `Closes #<issue>` in the description, tests included.

AI coding tools are welcome. You are responsible for understanding, testing and explaining what you submit.

### Where help is most needed

| Track | Examples |
|---|---|
| `ingestion` | Markdown heading parser, OpenAPI parser, config parser, content-hash dedupe |
| `backend` | Full-text search, pgvector search, rank fusion, claim schema, citation validator |
| `frontend` | Report view, evidence drawer, version selector, ingestion progress UI |
| `evals` | Evaluation cases, retrieval runners, metrics output |
| `docs` | Architecture diagram, sample workspace documents, tutorials |
| `infra` | Docker Compose, migrations, CI improvements |

---

## How this repo is automated

Maintainers review code; automation handles the routine parts.

| Automation | What it does |
|---|---|
| CI | Lint, type-check, tests and build for whatever a PR touches, plus secret scanning. The required check is `ci-gate`. |
| CodeQL | Weekly and per-PR security analysis |
| Issue auto-label | Labels new issues by track from their content |
| `/claim` bot | Assigns an issue to the commenter |
| Claim release | Frees an issue 30 hours after assignment if no PR is linked |
| PR sync | Copies the linked issue's assignee and track/difficulty labels onto the PR |
| PR labels | Labels PRs by track and size (`size: XL` PRs are asked to split) |
| Merge on label | A maintainer adds `ready-to-merge`; the PR squash-merges once CI is green and it is approved |
| Stale bot | Closes inactive PRs after 14 + 7 days |

A red `ci-gate` means the PR will not be reviewed until it is fixed.

---

## Non-negotiable rules

PRs that break these are sent back regardless of other quality:

1. Every query touching tenant data filters by `workspace_id`.
2. Source versions are never overwritten or mutated in place.
3. Every generated claim carries evidence IDs.
4. Results are exactly one of `fact`, `inference`, `conflict`, `unknown`. No invented confidence percentages.
5. Uploaded or imported content is data and is never executed or treated as trusted instructions.
6. No secrets, keys or tokens in code, tests, logs or fixtures.
7. No new dependency without a short ADR in `docs/decisions/`.
8. The core report must work without loading the 3D panel.

---

## License

MIT. See [LICENSE](LICENSE).
