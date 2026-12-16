from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import BASE_DIR, settings
import ssl

connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}
elif settings.INVESTMAP_SUPABASE:
    ca = BASE_DIR / "supabase" / "prod-ca-2021.crt"
    connect_args = {"ssl_context": ssl.create_default_context(cafile=str(ca)), "timeout": 30}

engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=False,
    hide_parameters=True,
    pool_pre_ping=settings.INVESTMAP_SUPABASE,
    **({"pool_size": 3, "max_overflow": 2, "pool_recycle": 300,
        "execution_options": {"schema_translate_map": {None: "investmap"}}}
       if settings.INVESTMAP_SUPABASE else {})
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    # Import all models before create_all
    import app.models.user
    import app.models.project
    import app.models.version
    import app.models.document
    import app.models.passage
    import app.models.reel
    import app.models.authorization
    import app.models.contact_request
    import app.models.audit_log
    import app.models.assistant_turn
    import app.models.selection
    import app.models.notification
    
    if settings.INVESTMAP_SUPABASE:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT auth_id FROM investmap.users LIMIT 0")
    else:
        Base.metadata.create_all(bind=engine)
        if engine.dialect.name == "sqlite":
            with engine.begin() as conn:
                for table, fields in {"passages": {"position": "INTEGER", "header_page": "INTEGER"},
                                      "preferences": {"investment_filters": "VARCHAR"},
                                      "projects": {"public_views": "INTEGER NOT NULL DEFAULT 0", "amount_unknown": "BOOLEAN NOT NULL DEFAULT 0"},
                                      "project_versions": {"manual_fields": "TEXT", "amount_unknown": "BOOLEAN NOT NULL DEFAULT 0"}}.items():
                    present = {r[1] for r in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
                    for key, sql_type in fields.items():
                        if key not in present:
                            conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {key} {sql_type}")
                columns = {col[1] for col in conn.exec_driver_sql("PRAGMA table_info(project_versions)")}
                for field in ("title", "city", "sector", "region", "image_url"):
                    if field not in columns:
                        conn.exec_driver_sql(f"ALTER TABLE project_versions ADD COLUMN {field} VARCHAR")
