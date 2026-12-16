ALTER TABLE investmap.passages ADD COLUMN position integer, ADD COLUMN header_page integer;
ALTER TABLE investmap.project_versions ADD COLUMN manual_fields text;
CREATE UNIQUE INDEX passage_document_position ON investmap.passages (document_id, position)
  WHERE position IS NOT NULL;
