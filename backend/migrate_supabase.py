"""One-way copy. Never seed/reset the target or overwrite existing objects."""
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import inspect, create_engine, select

from app.config import BASE_DIR, settings
from app.database import Base, engine, init_db
from app.services import supabase


BUCKETS = {
    "documents": (False, ["application/pdf"]),
    "reels": (False, ["video/mp4", "video/quicktime"]),
    "project-images": (False, ["image/jpeg", "image/png", "image/webp"]),
}


def prepare_buckets():
    existing = {b["id"]: b for b in supabase.storage("GET", "bucket").json()}
    for name, (public, types) in BUCKETS.items():
        if name in existing:
            if existing[name]["public"] != public:
                raise RuntimeError(f"Visibilité incorrecte pour {name}")
        else:
            supabase.storage("POST", "bucket", json={
                "id": name, "name": name, "public": public, "allowed_mime_types": types,
            })


def copy_object(bucket, rel, source, mime):
    content = source.read_bytes()
    path = f"{bucket}/{rel}"
    check = supabase.request("GET", "/storage/v1/object/authenticated/" + path, admin=True)
    if check.status_code in (400, 404):
        supabase.upload(path, content, mime)
        stored = supabase.read(path, bucket)
    else:
        check.raise_for_status()
        stored = check.content
    if hashlib.sha256(stored).digest() != hashlib.sha256(content).digest():
        raise RuntimeError(f"Contenu différent pour {path}")
    print(bucket, len(content), "octets vérifiés", flush=True)
    return path


def migrate():
    if not settings.INVESTMAP_SUPABASE:
        raise RuntimeError("Activer Supabase avant la copie.")
    init_db()
    path = (BASE_DIR / "investmap.db").as_posix()
    source = create_engine(f"sqlite:///file:{path}?mode=ro&uri=true")
    available = set(inspect(source).get_table_names())
    tables = [t for t in Base.metadata.sorted_tables if t.name in available]
    with source.connect() as db:
        db.exec_driver_sql("BEGIN")
        if db.exec_driver_sql("PRAGMA foreign_key_check").first():
            raise RuntimeError("Références locales invalides")
        rows = {}
        for table in tables:
            columns = {c["name"] for c in inspect(db).get_columns(table.name)}
            selected = [c for c in table.c if c.name in columns]
            rows[table.name] = [{c.name: r.get(c.name) for c in table.c}
                                for r in db.execute(select(*selected)).mappings()]
    # The SQLAlchemy models store naive UTC timestamps. Some older SQLite rows
    # also carry an explicit +00:00 offset. Preserve the instant and microseconds.
    for records in rows.values():
        for row in records:
            for name, value in row.items():
                if isinstance(value, datetime) and value.tzinfo is not None:
                    row[name] = value.astimezone(timezone.utc).replace(tzinfo=None)
    with engine.connect() as dest:
        if any(dest.execute(select(t.c.id).limit(1)).first() for t in tables):
            raise RuntimeError("Destination non vide, copie annulée")
    prepare_buckets()
    for table, col, bucket in (("documents", "file_path", "documents"), ("reels", "video_path", "reels")):
        for row in rows[table]:
            directory = (BASE_DIR / "storage" / bucket).resolve()
            f = (directory / Path(row[col]).name).resolve()
            if f.parent != directory or not f.is_file() or f.stat().st_size != row["file_size_bytes"]:
                raise RuntimeError(f"Fichier absent ou taille invalide pour {row['id']}")
            suffix = f.suffix.lower()
            mime = {".pdf": "application/pdf", ".mp4": "video/mp4", ".mov": "video/quicktime"}[suffix]
            rel = "/".join([row["project_id"], *([row["version_id"]] if table == "documents" else []),
                            row["id"] + suffix])
            supabase.object_key(f"{bucket}/{rel}", bucket)
            row[col] = copy_object(bucket, rel, f, mime)
    images = {}
    for p in rows["projects"]:
        url = p["image_url"] or ""
        if url.startswith("/images/projects/"):
            if url not in images:
                f = BASE_DIR / "frontend/public/images/projects" / Path(url).name
                key = copy_object("project-images", f.name, f, "image/jpeg")
                images[url] = key
            p["image_url"] = images[url]
    with engine.begin() as dest:
        for table in tables:
            records = rows[table.name]
            if records:
                dest.execute(table.insert(), records)
            actual = {r["id"]: dict(r) for r in dest.execute(select(table)).mappings()}
            if actual != {r["id"]: r for r in records}:
                raise RuntimeError("Écart lors de la vérification de " + table.name)
            print(table.name, len(actual), "lignes vérifiées", flush=True)


if __name__ == "__main__":
    migrate()
