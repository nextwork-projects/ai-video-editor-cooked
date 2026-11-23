CREATE TABLE cut_jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    source TEXT NOT NULL,
    style_pin TEXT NOT NULL,
    parent TEXT,
    correction TEXT,
    queued_until REAL NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'failed', 'completed')),
    attempt INTEGER NOT NULL DEFAULT 0,
    lease TEXT,
    expires REAL,
    error TEXT,
    CHECK ((parent IS NULL) = (correction IS NULL))
);
CREATE UNIQUE INDEX cut_jobs_active ON cut_jobs (project_id) WHERE state IN ('queued', 'running');
CREATE INDEX cut_jobs_project ON cut_jobs (project_id);

CREATE TABLE cut_revisions (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    parent TEXT,
    manifest TEXT NOT NULL
);
CREATE INDEX cut_revisions_project ON cut_revisions (project_id);
ALTER TABLE projects ADD COLUMN cut_revision TEXT;
