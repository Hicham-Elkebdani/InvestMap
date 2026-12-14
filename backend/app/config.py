import os
from dotenv import load_dotenv
from pydantic import BaseModel
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
if os.getenv("INVESTMAP_TESTING") != "1":
    load_dotenv(BASE_DIR / ".env", encoding="utf-8-sig")
STORAGE_DIR = Path(os.getenv("INVESTMAP_STORAGE_PATH", BASE_DIR / "storage"))
DATA_DIR = Path(os.getenv("INVESTMAP_DATA_PATH", BASE_DIR / "data"))

class Settings(BaseModel):
    PROJECT_NAME: str = "InvestMap API"
    VERSION: str = "1.0.0"
    APP_URL: str = os.getenv("INVESTMAP_APP_URL", "http://127.0.0.1:8000").rstrip("/")
    API_V1_PREFIX: str = "/api"
    
    # Environment & Demo Mode
    DEMO_MODE: bool = os.getenv("DEMO_MODE", "true").lower() in ("true", "1", "yes")
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'investmap.db'}")
    
    # Security & Auth
    JWT_SECRET: str = os.getenv("JWT_SECRET", "investmap-super-secret-jwt-key-2026-morocco")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    INVESTMAP_SUPABASE: bool = os.getenv("INVESTMAP_SUPABASE", "false").lower() == "true"
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_ANON_KEY: str = os.getenv("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    
    # Groq (optional in DEMO_MODE)
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
    GROQ_CHAT_MODEL: str = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")
    
    # Media & File rules
    MAX_DOCUMENT_SIZE_MB: int = 25
    MAX_VIDEO_SIZE_MB: int = 50
    MAX_VIDEO_DURATION_SECONDS: int = 60
    
    # Paths
    STORAGE_PATH: Path = STORAGE_DIR
    DATA_PATH: Path = DATA_DIR

settings = Settings()
if settings.INVESTMAP_SUPABASE:
    if not (settings.DATABASE_URL.startswith("postgresql+pg8000://") and
            settings.SUPABASE_URL.startswith("https://") and settings.SUPABASE_ANON_KEY and
            settings.SUPABASE_SERVICE_ROLE_KEY and os.getenv("JWT_SECRET")):
        raise RuntimeError("Configuration Supabase incomplète.")
    settings.DEMO_MODE = False
