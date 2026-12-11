CREATE TABLE taste_preferences (
    id TEXT PRIMARY KEY,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    scope TEXT NOT NULL CHECK (scope IN ('account', 'style', 'project')),
    context TEXT NOT NULL,
    project_id TEXT REFERENCES projects(id) ON DELETE CASCADE,
    setting TEXT NOT NULL,
    value TEXT NOT NULL,
    proposal_id TEXT NOT NULL,
    applied INTEGER NOT NULL DEFAULT 0,
    CHECK ((scope = 'project' AND project_id IS NOT NULL AND project_id = context) OR
           (scope != 'project' AND project_id IS NULL)),
    UNIQUE (account, program, scope, context, setting)
);
ALTER TABLE edit_jobs ADD COLUMN taste_snapshot TEXT;
