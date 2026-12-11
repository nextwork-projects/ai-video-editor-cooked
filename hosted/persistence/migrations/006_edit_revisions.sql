-- Additive parent-linked, AI-interpreted edit revisions. Initial 4.1 rows keep NULL in every new
-- column so their stored manifests and bindings stay valid. A revision names the exact prior
-- preview, the single bounded action, the decision identity and the cumulative operations the
-- worker must replay. Raw request text is conversation identity only: it never reaches a worker,
-- a prompt or the engine. Turns are append-only and cascade with their project.
ALTER TABLE edit_jobs ADD COLUMN parent TEXT;
ALTER TABLE edit_jobs ADD COLUMN target TEXT;
ALTER TABLE edit_jobs ADD COLUMN request TEXT;
ALTER TABLE edit_jobs ADD COLUMN request_digest TEXT;
ALTER TABLE edit_jobs ADD COLUMN operation TEXT;
ALTER TABLE edit_jobs ADD COLUMN decision_digest TEXT;
ALTER TABLE edit_jobs ADD COLUMN model TEXT;
ALTER TABLE edit_jobs ADD COLUMN prompt_sha256 TEXT;
ALTER TABLE edit_jobs ADD COLUMN detail TEXT;
ALTER TABLE edit_jobs ADD COLUMN applied_operations TEXT;

ALTER TABLE edit_revisions ADD COLUMN parent TEXT;
ALTER TABLE edit_revisions ADD COLUMN target TEXT;
ALTER TABLE edit_revisions ADD COLUMN request TEXT;
ALTER TABLE edit_revisions ADD COLUMN request_digest TEXT;
ALTER TABLE edit_revisions ADD COLUMN operation TEXT;
ALTER TABLE edit_revisions ADD COLUMN decision_digest TEXT;
ALTER TABLE edit_revisions ADD COLUMN model TEXT;
ALTER TABLE edit_revisions ADD COLUMN prompt_sha256 TEXT;
ALTER TABLE edit_revisions ADD COLUMN detail TEXT;
ALTER TABLE edit_revisions ADD COLUMN applied_operations TEXT;

CREATE INDEX IF NOT EXISTS edit_revisions_parent ON edit_revisions (project_id, parent);

CREATE TABLE IF NOT EXISTS edit_revision_turns (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    account TEXT NOT NULL,
    parent TEXT NOT NULL,
    request TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('revision', 'clarification', 'decline', 'no_change')),
    message TEXT NOT NULL,
    model TEXT,
    decision_digest TEXT,
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS edit_revision_turns_project ON edit_revision_turns (project_id, id);
