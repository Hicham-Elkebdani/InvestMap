-- Les versions existantes héritent de la fiche jusqu’à leur première modification.
ALTER TABLE investmap.project_versions
    ADD COLUMN IF NOT EXISTS title varchar,
    ADD COLUMN IF NOT EXISTS city varchar,
    ADD COLUMN IF NOT EXISTS sector varchar,
    ADD COLUMN IF NOT EXISTS region varchar,
    ADD COLUMN IF NOT EXISTS image_url varchar;
