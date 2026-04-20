-- Initial schema for the shared Postgres service.
-- Runs once at first container boot via /docker-entrypoint-initdb.d.
--
-- Creates two logical databases on the same instance:
--   * agentic   — workflow state, LangGraph checkpointer, run history
--   * langfuse  — Langfuse's own schema (managed by Langfuse migrations)

CREATE DATABASE langfuse;

\c agentic;

-- LangGraph's Postgres checkpointer and similar tooling create their own tables
-- lazily on first use. We just need the database to exist and be accessible.

-- Shared run-history table referenced by shared/schemas/run.py — frameworks
-- insert a row per research run so eval-results/ stays diffable against DB.
CREATE TABLE IF NOT EXISTS research_runs (
    run_id          UUID PRIMARY KEY,
    framework       TEXT NOT NULL,
    query           TEXT NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at     TIMESTAMPTZ,
    status          TEXT NOT NULL DEFAULT 'running',
    provider        TEXT,
    model           TEXT,
    langfuse_trace  TEXT,
    report_path     TEXT,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS research_runs_framework_idx
    ON research_runs (framework, started_at DESC);
