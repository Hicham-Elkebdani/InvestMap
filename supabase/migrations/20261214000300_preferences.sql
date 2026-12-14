CREATE TABLE investmap.preferences (
  id varchar PRIMARY KEY REFERENCES investmap.users(id) ON DELETE CASCADE,
  phone varchar(32),
  contact_email varchar(254),
  landing varchar(16) CHECK (landing IN ('home', 'catalogue', 'reels')),
  avatar bytea
);
REVOKE ALL ON investmap.preferences FROM PUBLIC, anon, authenticated;
ALTER TABLE investmap.preferences ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON investmap.preferences TO investmap_api;
CREATE POLICY backend_only ON investmap.preferences FOR ALL TO investmap_api USING (true) WITH CHECK (true);
