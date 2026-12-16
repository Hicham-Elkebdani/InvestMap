CREATE TABLE investmap.assistant_turns (
    id varchar PRIMARY KEY,
    conversation_id varchar NOT NULL,
    user_id varchar NOT NULL REFERENCES investmap.users(id) ON DELETE CASCADE,
    project_id varchar NOT NULL REFERENCES investmap.projects(id) ON DELETE CASCADE,
    version_id varchar NOT NULL REFERENCES investmap.project_versions(id) ON DELETE CASCADE,
    fingerprint varchar NOT NULL,
    question text NOT NULL,
    resolved_question text NOT NULL,
    response_json text NOT NULL,
    created_at timestamp NOT NULL
);
CREATE INDEX assistant_history ON investmap.assistant_turns
    (user_id, project_id, version_id, fingerprint, conversation_id, created_at);
ALTER TABLE investmap.assistant_turns ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON investmap.assistant_turns FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, DELETE ON investmap.assistant_turns TO investmap_api;
CREATE POLICY backend_only ON investmap.assistant_turns FOR ALL TO investmap_api
    USING (true) WITH CHECK (true);
