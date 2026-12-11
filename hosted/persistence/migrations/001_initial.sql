-- 001_initial: the durable form of the existing callable contracts.
-- Timestamps are UTC ISO-8601 text; ordering relies on insertion order (rowid), not text collation.
-- Additive migrations only: accepted work is never rewritten by a schema change.

CREATE TABLE IF NOT EXISTS policy_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version TEXT NOT NULL,
    scope TEXT NOT NULL CHECK (scope IN ('program', 'account')),
    subject TEXT NOT NULL,
    project_capacity INTEGER NOT NULL CHECK (project_capacity >= 0),
    master_allowance INTEGER NOT NULL CHECK (master_allowance >= 0),
    effective_from TEXT NOT NULL,
    UNIQUE (scope, subject, version)
);

CREATE TABLE IF NOT EXISTS master_consumptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account TEXT NOT NULL,
    at TEXT NOT NULL,
    reference TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS master_consumptions_account ON master_consumptions (account);

CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    address TEXT NOT NULL UNIQUE,
    verified_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS links (
    token_digest TEXT PRIMARY KEY,
    address TEXT NOT NULL,
    issued_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    consumed INTEGER NOT NULL DEFAULT 0 CHECK (consumed IN (0, 1)),
    consumed_at TEXT
);
CREATE INDEX IF NOT EXISTS links_address ON links (address);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    account TEXT NOT NULL,
    issued_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_account ON sessions (account);

CREATE TABLE IF NOT EXISTS grants (
    environment TEXT NOT NULL,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    source TEXT NOT NULL,
    granted_at TEXT NOT NULL,
    event_id TEXT NOT NULL,
    PRIMARY KEY (environment, account, program)
);

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    environment TEXT NOT NULL,
    account TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    outcome TEXT NOT NULL,
    reason TEXT,
    received_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    command TEXT NOT NULL,
    created_at TEXT NOT NULL,
    stage TEXT NOT NULL,
    instructions TEXT NOT NULL DEFAULT '[]',
    source TEXT,
    results TEXT NOT NULL DEFAULT '[]',
    UNIQUE (account, program, command)
);
CREATE INDEX IF NOT EXISTS projects_scope ON projects (account, program);

CREATE TABLE IF NOT EXISTS project_tombstones (
    id TEXT PRIMARY KEY,
    account TEXT NOT NULL,
    program TEXT NOT NULL,
    command TEXT NOT NULL,
    deleted_at TEXT NOT NULL,
    confirmation_token TEXT NOT NULL,
    UNIQUE (account, program, command)
);
CREATE INDEX IF NOT EXISTS project_tombstones_scope ON project_tombstones (account, program);
