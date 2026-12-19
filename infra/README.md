# Local infrastructure

PostgreSQL 16 with `pgvector` for local development. No graph database
([ADR 0002](../docs/decisions/0002-no-graph-database-in-mvp.md)); no committed
credentials (only `.env.example` is tracked).

## Start the database

```bash
cp infra/.env.example infra/.env
docker compose -f infra/docker-compose.yml up -d
docker compose -f infra/docker-compose.yml ps
```

The container is healthy when `pg_isready` succeeds (same check as CI). The
Compose file mounts `infra/migrations/` into `/docker-entrypoint-initdb.d`, so
both migrations run in filename order the first time the `pgdata` volume is
created.

## Migrations

- `migrations/0001_initial_schema.sql` enables `vector` and creates
  `workspaces`, `sources`, `source_versions`, `chunks`, `relationships`,
  `ingestion_jobs` and `analyses`. Tenant tables carry `workspace_id`.
  `source_versions` has an update-blocking trigger because a version is an
  immutable snapshot; deletes still cascade so tenants can remove data.
- `migrations/0002_app_role.sql` creates the non-superuser `aftershock_app`
  role and grants table/schema access. Application tests must connect as this
  role rather than a superuser.

To apply migrations manually to an existing database (or a fresh volume where
init scripts did not run):

```bash
docker compose -f infra/docker-compose.yml exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U postgres -d aftershock \
  < infra/migrations/0001_initial_schema.sql

docker compose -f infra/docker-compose.yml exec -T postgres \
  psql -v ON_ERROR_STOP=1 -U postgres -d aftershock \
  < infra/migrations/0002_app_role.sql
```

`ON_ERROR_STOP=1` makes `psql` exit non-zero on the first error.

## Smoke checks

```bash
# Extension and schema
docker compose -f infra/docker-compose.yml exec postgres \
  psql -U postgres -d aftershock -c "\dx vector" -c "\dt"

# Expected tables
docker compose -f infra/docker-compose.yml exec postgres \
  psql -U postgres -d aftershock -c "SELECT tablename FROM pg_tables
    WHERE schemaname = 'public' ORDER BY tablename;"

# Application role cannot bypass privileged checks
docker compose -f infra/docker-compose.yml exec postgres \
  psql -U postgres -d aftershock -c "SELECT rolname, rolsuper, rolbypassrls
    FROM pg_roles WHERE rolname = 'aftershock_app';"
```

## Reset

```bash
docker compose -f infra/docker-compose.yml down -v
```

The `vector(1536)` dimension in `chunks.embedding` is the initial embedding
model choice. Exact vector search is used first; add an approximate index only
when benchmarks justify it.
