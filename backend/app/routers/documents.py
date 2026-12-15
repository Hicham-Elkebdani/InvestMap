import json
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse, RedirectResponse, Response
from app.services import supabase
from app.config import settings
from sqlalchemy.orm import Session
from app.services.permissions import can_manage
from app.database import get_db
from app.services.versions import managed_project, working_copy, current_version
from app.models.user import User
from app.models.project import Project
from app.models.document import Document
from app.services.permissions import published_dossier
from app.models.audit_log import AuditLog
from app.services.storage import storage_service
from app.services.pdf_processor import PDFProcessingPipeline
from app.services.agents.orchestrator import processing, progress
from app.routers.auth import get_current_user, get_optional_current_user

router = APIRouter(prefix="/documents", tags=["Documents"])

@router.post("/upload", status_code=status.HTTP_201_CREATED)
def upload_document(project_id: str = Form(...), file: UploadFile = File(...),
                    replace_id: str | None = Form(None), db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    project = managed_project(db, project_id, current_user)
    if not (file.filename or "").lower().endswith(".pdf"):
        raise HTTPException(400, "Seuls les fichiers PDF sont acceptés.")
    limit = settings.MAX_DOCUMENT_SIZE_MB * 1024 * 1024
    content = file.file.read(limit + 1)
    if len(content) > limit:
        raise HTTPException(413, "PDF limité à 25 Mo.")
    with processing(db, project_id, current_user.id) as run:
        pipeline = PDFProcessingPipeline(db, run)
        pages = pipeline.read(content)
        version, old = working_copy(db, project, current_user, replace_id)
        if old:
            old.processing_status = "replaced"
        document = Document(id=str(uuid.uuid4()), project_id=project.id, version_id=version.id,
                            file_name=file.filename, file_path="", file_size_bytes=len(content))
        db.add(document)
        db.flush()
        result = pipeline.process_document(document.id, version.id, pages=pages)
        # Écrire le fichier une fois, après les quatre étapes et hors des tentatives.
        document.file_path, document.file_size_bytes = storage_service.save_document(
            content, file.filename, project.id, version.id)
        db.add(AuditLog(actor_id=current_user.id, action="document_replaced" if old else "document_uploaded_and_processed",
                        entity_type="document", entity_id=document.id,
                        details_json=json.dumps({"version": version.id, "replaces": replace_id, "pages": len(pages)})))
    return {"document_id": document.id, "file_name": document.file_name, "processing_status": "completed",
            "page_count": len(pages), "pipeline_result": result}


@router.get("/progress/{project_id}")
def processing_progress(project_id: str, response: Response, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    if not can_manage(user, db.get(Project, project_id)):
        raise HTTPException(403, "Suivi réservé au porteur et à l’administration.")
    response.headers["Cache-Control"] = "private, no-store"
    return progress(db, project_id)


def managed_document(db, user, document_id):
    project_id = db.query(Document.project_id).filter_by(id=document_id).scalar()
    if not project_id:
        raise HTTPException(404, "Document introuvable.")
    return managed_project(db, project_id, user)


@router.delete("/{document_id}")
def remove_document(document_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = managed_document(db, user, document_id)
    with processing(db, project.id, user.id) as run:
        version, doc = working_copy(db, project, user, document_id)
        doc.processing_status = "removed"
        PDFProcessingPipeline(db, run).prepare_version(version)
        db.add(AuditLog(actor_id=user.id, action="document_removed", entity_type="document", entity_id=doc.id,
                        details_json=json.dumps({"version": version.id, "source": document_id})))
    return {"status": "removed"}


@router.post("/{document_id}/reprocess")
def reprocess_document(document_id: str, prepare_draft: bool = False, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)):
    project = managed_document(db, user, document_id)
    doc = db.get(Document, document_id)
    if doc.version_id != project.current_version_id or doc.processing_status in ("removed", "replaced"):
        raise HTTPException(409, "Document hors du dossier actif.")
    if current_version(db, project).status == "submitted":
        raise HTTPException(409, "La version est en cours d’examen.")
    with processing(db, project.id, user.id) as run:
        if prepare_draft and doc.processing_status == "completed":
            _, doc = working_copy(db, project, user, document_id)
        result = PDFProcessingPipeline(db, run).process_document(doc.id, doc.version_id)
    return {"status": "reprocessed", "result": result}


def accessible_document(db: Session, user: User, document_id: str):
    doc = db.get(Document, document_id)
    if not doc:
        raise HTTPException(404, "Document introuvable")
    project = db.get(Project, doc.project_id)
    if not project:
        raise HTTPException(404, "Projet introuvable")
    if can_manage(user, project):
        return doc
    if doc.processing_status == "completed" and published_dossier(db, user, project).id == doc.version_id:
        return doc
    raise HTTPException(403, "Accès refusé à cette version du dossier.")


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    token: str | None = None,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user)
):
    if token and not settings.INVESTMAP_SUPABASE:
        payload = storage_service.verify_signed_token(token, document_id, "document")
        current_user = db.get(User, payload["uid"])
    if not current_user:
        raise HTTPException(401, "Authentification requise.")
    doc = accessible_document(db, current_user, document_id)
    if settings.INVESTMAP_SUPABASE:
        return RedirectResponse(supabase.signed_url(doc.file_path, "documents"),
                                headers={"Cache-Control": "private, no-store"})
    file_path = Path(doc.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Fichier physique introuvable sur le serveur")

    return FileResponse(
        path=str(file_path),
        filename=doc.file_name,
        media_type="application/pdf", headers={"Cache-Control": "private, no-store"}
    )

@router.get("/{document_id}/signed-link")
def get_signed_download_link(
    document_id: str,
    response: Response,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    doc = accessible_document(db, current_user, document_id)
    response.headers["Cache-Control"] = "private, no-store"
    if settings.INVESTMAP_SUPABASE:
        return {"download_url": supabase.signed_url(doc.file_path, "documents"), "expires_in_seconds": 120}

    token = storage_service.generate_signed_token(document_id, "document", current_user.id, expires_in_seconds=120)
    return {
        "download_url": f"/api/documents/{document_id}/download?token={token}",
        "expires_in_seconds": 120
    }
