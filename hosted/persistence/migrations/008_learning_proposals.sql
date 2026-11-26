-- Catalog history is account scoped. Learning never updates catalog rows or heads.
CREATE TABLE named_styles (
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    style_id TEXT NOT NULL,
    name TEXT,
    name_key TEXT,
    source_draft_id TEXT,
    current_version TEXT,
    PRIMARY KEY (account, program, style_id),
    UNIQUE (account, program, name_key)
);
CREATE TABLE named_style_versions (
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    style_id TEXT NOT NULL,
    version TEXT NOT NULL,
    guidance TEXT NOT NULL,
    guidance_digest TEXT NOT NULL,
    approved INTEGER NOT NULL CHECK (approved IN (0, 1)),
    PRIMARY KEY (account, program, style_id, version),
    FOREIGN KEY (account, program, style_id) REFERENCES named_styles ON DELETE CASCADE
);
CREATE TABLE learning_jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    revision TEXT NOT NULL,
    approval_id TEXT NOT NULL,
    cut_revision TEXT NOT NULL,
    style_id TEXT NOT NULL,
    base_version TEXT NOT NULL,
    style_pin TEXT NOT NULL,
    generation INTEGER NOT NULL,
    evidence TEXT NOT NULL,
    evidence_digest TEXT NOT NULL,
    config TEXT NOT NULL,
    config_digest TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('queued', 'running', 'ready', 'failed', 'stale', 'superseded')),
    error TEXT,
    attempt INTEGER NOT NULL DEFAULT 0,
    lease TEXT,
    expires REAL,
    queued_until REAL NOT NULL,
    UNIQUE (project_id, generation),
    FOREIGN KEY (project_id, revision) REFERENCES edit_revisions (project_id, id) ON DELETE CASCADE
);
CREATE INDEX learning_jobs_project ON learning_jobs (project_id, generation);
CREATE INDEX learning_jobs_queued ON learning_jobs (state, queued_until, project_id);
CREATE TABLE learning_proposals (
    id TEXT PRIMARY KEY,
    analysis_id TEXT NOT NULL UNIQUE REFERENCES learning_jobs(id) ON DELETE CASCADE,
    result TEXT NOT NULL
);
