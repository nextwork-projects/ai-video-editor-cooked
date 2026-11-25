-- Historical acceptance of one immutable published edit and its exact inputs.
CREATE TABLE IF NOT EXISTS edit_approvals (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    cut_revision TEXT NOT NULL,
    style_id TEXT NOT NULL,
    style_version TEXT NOT NULL,
    style_pin TEXT NOT NULL,
    approved_at TEXT NOT NULL,
    UNIQUE (project_id, revision),
    FOREIGN KEY (project_id, revision) REFERENCES edit_revisions (project_id, id) ON DELETE CASCADE,
    FOREIGN KEY (project_id, cut_revision) REFERENCES cut_revisions (project_id, id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS edit_approvals_project ON edit_approvals (project_id);
