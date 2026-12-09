# 0002: Relationship table instead of a graph database

- **Status:** Accepted
- **Date:** 2026-12-09

## Problem

Impact analysis follows relationships between services. A graph database is a natural fit but adds infrastructure.

## Options considered

1. **A `relationships` table with bounded traversal.** Enough for one or two hops over a small service set.
2. **A graph database (for example Neo4j).** Powerful for deep traversal, but a second system to run, secure and keep in sync.

## Decision

Use a relationships table. Each row records its origin (`specification`, `configuration`, `inferred`). Traversal is capped at one hop initially.

## Cost

Deep or complex graph queries are slower and more awkward in SQL.

## Consequences

Evaluation will measure whether relationship expansion improves cross-document answers and what it costs in latency. Revisit only if the data shows a real need for deeper traversal.