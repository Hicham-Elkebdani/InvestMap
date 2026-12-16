CREATE TABLE investmap.contact_messages (
    id varchar PRIMARY KEY,
    request_id varchar NOT NULL REFERENCES investmap.contact_requests(id) ON DELETE CASCADE,
    sender_id varchar NOT NULL REFERENCES investmap.users(id) ON DELETE CASCADE,
    body text NOT NULL CHECK (length(trim(body)) BETWEEN 1 AND 3000),
    created_at timestamp NOT NULL
);
CREATE INDEX contact_message_history ON investmap.contact_messages(request_id, created_at);
ALTER TABLE investmap.contact_messages ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON investmap.contact_messages FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT ON investmap.contact_messages TO investmap_api;
CREATE POLICY backend_only ON investmap.contact_messages FOR ALL TO investmap_api
    USING (true) WITH CHECK (true);
