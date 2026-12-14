-- Ne donner au serveur ni accès aux jetons ni accès direct au schéma auth.
CREATE FUNCTION investmap.session_active(uid uuid, sid uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = ''
AS $$
  SELECT EXISTS (
    SELECT 1 FROM auth.sessions
    WHERE id = sid AND user_id = uid AND (not_after IS NULL OR not_after > now())
  );
$$;
REVOKE ALL ON FUNCTION investmap.session_active(uuid, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION investmap.session_active(uuid, uuid) TO investmap_api;
