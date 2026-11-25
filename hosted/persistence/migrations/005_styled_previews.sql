-- Immutable, revision-bound styled previews. Styling starts only from an approved,
-- current cut; the pinned style guidance is snapshotted into each job so a worker
-- cannot drift to a different or later saved style.
ALTER TABLE projects ADD COLUMN edit_revision TEXT;

CREATE TABLE IF NOT EXISTS edit_jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    cut_revision TEXT NOT NULL,
    style_pin TEXT NOT NULL,
    guidance_digest TEXT NOT NULL,
    instructions_digest TEXT NOT NULL,
    guidance TEXT NOT NULL,
    cut_manifest TEXT NOT NULL,
    queued_until REAL NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'failed', 'completed')),
    attempt INTEGER NOT NULL DEFAULT 0,
    lease TEXT,
    expires REAL,
    error TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS edit_jobs_active ON edit_jobs (project_id)
    WHERE state IN ('queued', 'running');
CREATE INDEX IF NOT EXISTS edit_jobs_project ON edit_jobs (project_id);

CREATE TABLE IF NOT EXISTS edit_revisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    cut_revision TEXT NOT NULL,
    manifest TEXT NOT NULL,
    UNIQUE (project_id, id)
);
CREATE INDEX IF NOT EXISTS edit_revisions_project ON edit_revisions (project_id);
