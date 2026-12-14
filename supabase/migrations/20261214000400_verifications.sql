CREATE TABLE investmap.verifications (
  id varchar PRIMARY KEY REFERENCES investmap.users(id) ON DELETE CASCADE,
  revision varchar NOT NULL,
  submitted_at timestamp NOT NULL,
  reason varchar(1000),
  proof bytea NOT NULL CHECK (octet_length(proof) BETWEEN 1 AND 5242880)
);
REVOKE ALL ON investmap.verifications FROM PUBLIC, anon, authenticated;
ALTER TABLE investmap.verifications ENABLE ROW LEVEL SECURITY;
GRANT SELECT, INSERT, UPDATE, DELETE ON investmap.verifications TO investmap_api;
CREATE POLICY backend_only ON investmap.verifications FOR ALL TO investmap_api USING (true) WITH CHECK (true);
