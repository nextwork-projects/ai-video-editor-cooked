-- One historical approval per immutable revision. A newer revision needs its own.
CREATE UNIQUE INDEX IF NOT EXISTS cut_revisions_project_revision ON cut_revisions (project_id, id);

CREATE TABLE IF NOT EXISTS cut_approvals (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    approved_at TEXT NOT NULL,
    UNIQUE (project_id, revision),
    FOREIGN KEY (project_id, revision) REFERENCES cut_revisions (project_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS cut_approvals_project ON cut_approvals (project_id);
