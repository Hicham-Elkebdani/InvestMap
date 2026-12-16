GRANT USAGE ON SCHEMA extensions TO investmap_api;
ALTER TABLE investmap.passages ADD COLUMN embedding_model text;

-- Le même format JSON est conservé pour SQLite et la copie des versions.
CREATE FUNCTION investmap.sync_embedding() RETURNS trigger
LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE payload jsonb;
BEGIN
    NEW.embedding := NULL;
    NEW.embedding_model := NULL;
    IF NEW.embedding_json IS NOT NULL THEN
        payload := NEW.embedding_json::jsonb;
        IF payload->>'model' IS NOT NULL AND jsonb_array_length(payload->'vector') = 384 THEN
            NEW.embedding := (payload->>'vector')::extensions.vector(384);
            NEW.embedding_model := payload->>'model';
        END IF;
    END IF;
    RETURN NEW;
END
$$;
REVOKE EXECUTE ON FUNCTION investmap.sync_embedding() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER sync_embedding BEFORE INSERT OR UPDATE OF embedding_json ON investmap.passages
    FOR EACH ROW EXECUTE FUNCTION investmap.sync_embedding();
CREATE INDEX passages_embedding_hnsw ON investmap.passages USING hnsw
    ((embedding::extensions.vector(384)) extensions.vector_cosine_ops)
    WHERE embedding_model IS NOT NULL;
