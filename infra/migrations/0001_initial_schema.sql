-- AFTERSHOCK initial schema: PostgreSQL 16 + pgvector.
-- Every tenant-owned table carries workspace_id. Source versions are immutable.

BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE workspaces (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    kind text NOT NULL CHECK (kind IN ('markdown', 'openapi', 'config', 'prose')),
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX sources_workspace_id_idx ON sources (workspace_id);

CREATE TABLE source_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    source_id uuid NOT NULL REFERENCES sources (id) ON DELETE CASCADE,
    version text NOT NULL,
    file_path text NOT NULL,
    content_hash text NOT NULL,
    captured_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_id, version)
);

CREATE INDEX source_versions_workspace_version_idx
    ON source_versions (workspace_id, version);

-- A snapshot row is never updated in place. Deleting a workspace/source still
-- cascades so tenants can remove their data.
CREATE FUNCTION reject_source_version_update() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'source_versions are immutable snapshots';
END;
$$;

CREATE TRIGGER source_versions_no_update
    BEFORE UPDATE ON source_versions
    FOR EACH ROW EXECUTE FUNCTION reject_source_version_update();

-- Embedding dimension is 1536 for the initial model choice. Exact vector search
-- is used first; add an approximate index only when benchmarks justify it.
CREATE TABLE chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    source_version_id uuid NOT NULL REFERENCES source_versions (id) ON DELETE CASCADE,
    file_path text NOT NULL,
    start_line integer NOT NULL CHECK (start_line >= 1),
    end_line integer NOT NULL CHECK (end_line >= start_line),
    content text NOT NULL,
    content_hash text NOT NULL,
    embedding vector(1536),
    content_tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX chunks_workspace_version_idx ON chunks (workspace_id, source_version_id);
CREATE INDEX chunks_content_tsv_idx ON chunks USING gin (content_tsv);

CREATE TABLE relationships (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    from_service text NOT NULL,
    to_service text NOT NULL,
    origin text NOT NULL CHECK (origin IN ('specification', 'configuration', 'inferred')),
    evidence_chunk_id uuid REFERENCES chunks (id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (from_service <> to_service)
);

CREATE INDEX relationships_workspace_from_idx ON relationships (workspace_id, from_service);

CREATE TABLE ingestion_jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    source_id uuid NOT NULL REFERENCES sources (id) ON DELETE CASCADE,
    state text NOT NULL DEFAULT 'uploaded' CHECK (
        state IN ('uploaded', 'queued', 'parsing', 'chunking', 'embedding', 'ready', 'failed')
    ),
    failure_reason text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    CHECK (state = 'failed' OR failure_reason IS NULL)
);

CREATE INDEX ingestion_jobs_workspace_state_idx ON ingestion_jobs (workspace_id, state);

CREATE TABLE analyses (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL REFERENCES workspaces (id) ON DELETE CASCADE,
    proposal text NOT NULL,
    as_of_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX analyses_workspace_as_of_idx ON analyses (workspace_id, as_of_version);

COMMIT;
