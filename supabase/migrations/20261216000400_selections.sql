CREATE TABLE investmap.selections (
    user_id varchar REFERENCES investmap.users(id) ON DELETE CASCADE,
    kind varchar NOT NULL,
    project_id varchar REFERENCES investmap.projects(id) ON DELETE CASCADE,
    created_at timestamp NOT NULL,
    PRIMARY KEY (user_id, kind, project_id)
);
ALTER TABLE investmap.selections ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON investmap.selections FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, DELETE ON investmap.selections TO investmap_api;
CREATE POLICY backend_only ON investmap.selections FOR ALL TO investmap_api
    USING (true) WITH CHECK (true);
