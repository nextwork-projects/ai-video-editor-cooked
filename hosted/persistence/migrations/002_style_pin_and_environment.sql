-- 002_style_pin_and_environment: the setup project's selected style version, and the one
-- environment this durable database was first composed in.
-- Additive only: accepted work is never rewritten. An existing project keeps a NULL pin until its
-- owner selects a saved style, and nothing here changes capacity, instructions or deletion state.

ALTER TABLE projects ADD COLUMN style_pin TEXT;

-- The projects table carries no environment column, so the binding lives here instead: every
-- service sharing this database is bound to one environment, and a restart under another one must
-- refuse rather than mix scopes in one file.
CREATE TABLE IF NOT EXISTS environment_binding (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    environment TEXT NOT NULL
);
