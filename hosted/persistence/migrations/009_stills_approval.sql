-- Two-phase styled previews: a job first renders its stills sheet for the
-- creator's approval (phase 'stills' -> 'await_stills'), then renders the
-- preview from the stored plan (phase 'render'). State values are unchanged;
-- the phase column carries the gate, and stills_artifact holds the object
-- keys (plan archive + sheet) produced by the stills phase.
ALTER TABLE edit_jobs ADD COLUMN phase TEXT NOT NULL DEFAULT 'render';
ALTER TABLE edit_jobs ADD COLUMN stills_artifact TEXT;
