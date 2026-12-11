ALTER TABLE edit_jobs ADD COLUMN visual_consent INTEGER NOT NULL DEFAULT 0 CHECK (visual_consent IN (0, 1));
ALTER TABLE edit_jobs ADD COLUMN visual_recipe TEXT;
