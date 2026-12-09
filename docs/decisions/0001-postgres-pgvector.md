# 0001: PostgreSQL with pgvector as the single data store

- **Status:** Accepted
- **Date:** 2026-12-09

## Problem

We need relational data, full-text search, vector search and workspace isolation. Running several databases adds operational weight for a small project.

## Options considered

1. **PostgreSQL + pgvector.** One system for relational data, full-text search and vectors. Supports row-level security. Combining full-text and vector retrieval with rank fusion is a documented pattern.
2. **Postgres plus a dedicated vector database.** Potentially faster at large scale, but two systems to run, secure and keep consistent.
3. **Separate search engine plus vector store.** Most flexible, most operational overhead.

## Decision

Use PostgreSQL with pgvector. Start with exact vector search on a small corpus and benchmark an approximate index only when scale justifies it.

## Cost

One extension to run. Vector search at large scale may need tuning or a later migration.

## Consequences

Simple local setup (`docker compose`). Permissions and version filters can be applied inside one query. Revisit if benchmarks show retrieval latency cannot meet the target.