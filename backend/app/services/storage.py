import os
import uuid
from app.services import supabase
import time
import jwt
from pathlib import Path
from fastapi import HTTPException
from app.config import settings

DOCUMENTS_DIR = settings.STORAGE_PATH / "documents"
REELS_DIR = settings.STORAGE_PATH / "reels"

if not settings.INVESTMAP_SUPABASE:
    DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
    REELS_DIR.mkdir(parents=True, exist_ok=True)

class StorageService:
    @staticmethod
    def save_document(file_content: bytes, filename: str, project_id: str, version_id: str) -> tuple[str, int]:
        size = len(file_content)
        if size > settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"Le document dépasse la taille maximale autorisée de {settings.MAX_DOCUMENT_SIZE_MB} Mo"
            )
        
        safe_filename = f"{uuid.uuid4()}.pdf"
        if settings.INVESTMAP_SUPABASE:
            path = f"documents/{project_id}/{version_id}/{uuid.uuid4()}.pdf"
            supabase.upload(path, file_content, "application/pdf")
            return path, size
        file_path = DOCUMENTS_DIR / safe_filename
        with open(file_path, "wb") as f:
            f.write(file_content)
            
        return str(file_path), size

    @staticmethod
    def save_reel_video(file_content: bytes, filename: str, project_id: str) -> tuple[str, int]:
        size = len(file_content)
        if size > settings.MAX_VIDEO_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"La vidéo dépasse la taille maximale de {settings.MAX_VIDEO_SIZE_MB} Mo"
            )
        
        safe_filename = str(uuid.uuid4()) + (".mov" if filename.lower().endswith(".mov") else ".mp4")
        if settings.INVESTMAP_SUPABASE:
            mov = filename.lower().endswith(".mov")
            path = f"reels/{project_id}/{uuid.uuid4()}" + (".mov" if mov else ".mp4")
            supabase.upload(path, file_content, "video/quicktime" if mov else "video/mp4")
            return path, size
        file_path = REELS_DIR / safe_filename
        with open(file_path, "wb") as f:
            f.write(file_content)
            
        return str(file_path), size

    @staticmethod
    def generate_signed_token(resource_id: str, resource_type: str, user_id: str, expires_in_seconds: int = 3600) -> str:
        payload = {
            "res_id": resource_id,
            "res_type": resource_type,
            "uid": user_id,
            "exp": int(time.time()) + expires_in_seconds
        }
        return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

    @staticmethod
    def verify_signed_token(token: str, resource_id: str, resource_type: str) -> dict:
        try:
            payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
            if payload.get("res_id") != resource_id or payload.get("res_type") != resource_type:
                raise HTTPException(status_code=403, detail="Jeton d'accès invalide pour cette ressource")
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=403, detail="Le lien temporaire a expiré")
        except jwt.PyJWTError:
            raise HTTPException(status_code=403, detail="Signature du jeton invalide")

storage_service = StorageService()
