ALTER TABLE investmap.projects ADD COLUMN amount_unknown boolean NOT NULL DEFAULT false;
ALTER TABLE investmap.project_versions ADD COLUMN amount_unknown boolean NOT NULL DEFAULT false;
