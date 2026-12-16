CREATE TABLE investmap.notifications (
    id varchar PRIMARY KEY,
    user_id varchar NOT NULL REFERENCES investmap.users(id) ON DELETE CASCADE,
    event_key varchar NOT NULL,
    label varchar NOT NULL,
    destination varchar NOT NULL,
    is_read boolean NOT NULL DEFAULT false,
    created_at timestamp NOT NULL,
    UNIQUE(user_id, event_key)
);
CREATE INDEX notifications_timeline ON investmap.notifications(user_id, created_at DESC);
ALTER TABLE investmap.notifications ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON investmap.notifications FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON investmap.notifications TO investmap_api;
CREATE POLICY backend_only ON investmap.notifications FOR ALL TO investmap_api
    USING (true) WITH CHECK (true);
