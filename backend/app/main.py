import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.config import settings
from app.database import init_db, engine
from app.services.seed_data import seed_database
from app.services import groq

from app.routers.workspace import router as workspace_router
from app.routers.profile import router as profile_router
from app.routers.auth import router as auth_router
from app.routers.projects import router as projects_router
from app.routers.documents import router as documents_router
from app.routers.reels import router as reels_router
from app.routers.assistant import router as assistant_router
from app.routers.contact_requests import router as contact_requests_router
from app.routers.admin import router as admin_router
from app.routers.demo import router as demo_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Démarrage : Initialisation de la base de données et des données de démo
    init_db()
    if not settings.INVESTMAP_SUPABASE:
        seed_database(force_reset=False)
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="API InvestMap — Plateforme d'investissement pour les projets au Maroc et la diaspora MRE",
    lifespan=lifespan
)

# Configuration CORS pour le frontend React / Vite
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        settings.APP_URL
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des routeurs sous le préfixe /api
app.include_router(workspace_router, prefix=settings.API_V1_PREFIX)
app.include_router(profile_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(projects_router, prefix=settings.API_V1_PREFIX)
app.include_router(documents_router, prefix=settings.API_V1_PREFIX)
app.include_router(reels_router, prefix=settings.API_V1_PREFIX)
app.include_router(assistant_router, prefix=settings.API_V1_PREFIX)
app.include_router(contact_requests_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)
if not settings.INVESTMAP_SUPABASE:
    app.include_router(demo_router, prefix=settings.API_V1_PREFIX)

@app.get("/api/health")
def healthcheck():
    with engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {
        "status": "healthy",
        "service": "InvestMap Backend",
        "demo_mode": settings.DEMO_MODE,
        "groq_configured": groq.enabled(),
        "database": "connected",
        "supabase": settings.INVESTMAP_SUPABASE
    }

# Servir le build de production frontend s'il existe
FRONTEND_DIST = settings.STORAGE_PATH.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        file_path = (FRONTEND_DIST / full_path).resolve()
        if file_path.is_relative_to(FRONTEND_DIST.resolve()) and file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(FRONTEND_DIST / "index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
