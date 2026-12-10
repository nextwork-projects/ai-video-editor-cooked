CREATE TABLE master_renders (
    id TEXT PRIMARY KEY,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    revision TEXT NOT NULL,
    approval_id TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'failed', 'ready')),
    mode TEXT NOT NULL CHECK (mode IN ('plan', 'approved_video')),
    attempt INTEGER NOT NULL DEFAULT 0,
    lease TEXT,
    expires REAL,
    deadline REAL NOT NULL,
    error TEXT,
    artifact TEXT,
    UNIQUE (project_id, revision),
    FOREIGN KEY (project_id, revision) REFERENCES edit_revisions (project_id, id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX master_active_account ON master_renders(account) WHERE state IN ('queued', 'running');
CREATE INDEX master_queue ON master_renders(state, deadline);
