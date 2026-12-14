import json
import uuid
from typing import Optional, List
from pathlib import Path
from tempfile import TemporaryDirectory
from app.services import supabase
import cv2
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from fastapi.responses import FileResponse, RedirectResponse, Response
from sqlalchemy.orm import Session
from app.services.permissions import can_manage
from app.database import get_db
from app.services.permissions import require_active
from app.models.user import User
from app.models.project import Project
from app.models.reel import Reel
from app.models.audit_log import AuditLog
from app.services.storage import storage_service
from app.routers.auth import get_current_user
from app.config import settings

router = APIRouter(prefix="/reels", tags=["Reels de Pitch"])

def reel_to_dict(reel: Reel, project: Optional[Project] = None) -> dict:
    return {
        "id": reel.id,
        "project_id": reel.project_id,
        "project_title": project.title if project else (reel.project.title if reel.project else ""),
        "region": project.region if project else (reel.project.region if reel.project else ""),
        "sector": project.sector if project else (reel.project.sector if reel.project else ""),
        "target_amount_dh": project.target_amount_dh if project else (reel.project.target_amount_dh if reel.project else 0.0),
        "owner_id": reel.owner_id,
        "title": reel.title,
        "duration_seconds": reel.duration_seconds,
        "width": reel.width,
        "height": reel.height,
        "is_vertical": reel.is_vertical,
        "status": reel.status,
        "admin_notes": reel.admin_notes if reel.status != "published" else None,
        "transcript": reel.transcript,
        "subtitles_vtt": reel.subtitles_vtt,
        "video_url": f"/api/reels/{reel.id}/stream",
        "created_at": reel.created_at.isoformat() if reel.created_at else None
    }

@router.get("/feed")
def get_reels_feed(
    region: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    Fil de découverte des Reels.
    Règle stricte : Un Reel n'est retourné que si le Reel EST 'published'
    ET le Projet parent EST 'published'.
    """
    query = (
        db.query(Reel, Project)
        .join(Project, Project.id == Reel.project_id)
        .filter(
            Reel.status == "published",
            Project.status == "published"
        )
    )

    if region:
        query = query.filter(Project.region == region)
    if sector:
        query = query.filter(Project.sector == sector)

    results = query.order_by(Reel.created_at.desc()).all()
    return [reel_to_dict(r, p) for r, p in results]

@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_reel(
    project_id: str = Form(...),
    title: str = Form(...),
    transcript: Optional[str] = Form(None),
    subtitles_vtt: Optional[str] = Form(None),
    duration_seconds: Optional[float] = Form(30.0),
    is_vertical: Optional[bool] = Form(True),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable")

    if not can_manage(current_user, project):
        raise HTTPException(status_code=403, detail="Seul le porteur du projet peut ajouter un Reel.")

    # Validation du type et extension
    require_active(project)
    filename = file.filename.lower()
    if not (filename.endswith(".mp4") or filename.endswith(".mov") or file.content_type in ("video/mp4", "video/quicktime")):
        raise HTTPException(status_code=400, detail="Seuls les fichiers vidéo MP4/MOV verticaux sont acceptés.")

    # Validation de la durée déclarée ou vérifiée
    if duration_seconds and duration_seconds > settings.MAX_VIDEO_DURATION_SECONDS:
        raise HTTPException(
            status_code=400,
            detail=f"La durée du Reel dépasse la limite de {settings.MAX_VIDEO_DURATION_SECONDS} secondes."
        )

    content = await file.read(settings.MAX_VIDEO_SIZE_MB * 1024 * 1024 + 1)
    if len(content) > settings.MAX_VIDEO_SIZE_MB * 1024 * 1024:
        raise HTTPException(400, "Vidéo trop volumineuse.")
    with TemporaryDirectory() as directory:
        local = Path(directory) / ("input.mov" if filename.endswith(".mov") else "input.mp4")
        local.write_bytes(content)
        capture = cv2.VideoCapture(str(local))
        try:
            width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = capture.get(cv2.CAP_PROP_FPS)
            frame_count = capture.get(cv2.CAP_PROP_FRAME_COUNT)
        finally:
            capture.release()

    if width <= 0 or height <= 0 or abs(width / height - 9 / 16) > 0.02:
        raise HTTPException(status_code=400, detail="La vidéo doit être lisible et au format vertical 9:16 (par exemple 720 × 1280 pixels).")

    actual_duration = frame_count / fps if fps > 0 and frame_count > 0 else duration_seconds
    if actual_duration and actual_duration > settings.MAX_VIDEO_DURATION_SECONDS:
        raise HTTPException(status_code=400, detail=f"La durée du Reel dépasse la limite de {settings.MAX_VIDEO_DURATION_SECONDS} secondes.")

    file_path, file_size = storage_service.save_reel_video(content, file.filename, project.id)
    reel = Reel(
        id=str(uuid.uuid4()),
        project_id=project.id,
        owner_id=current_user.id,
        title=title,
        video_path=file_path,
        file_size_bytes=file_size,
        duration_seconds=actual_duration or 30.0,
        width=width,
        height=height,
        is_vertical=True,
        transcript=transcript,
        subtitles_vtt=subtitles_vtt,
        status="draft"
    )
    db.add(reel)

    db.add(AuditLog(
        actor_id=current_user.id,
        action="reel_uploaded",
        entity_type="reel",
        entity_id=reel.id,
        details_json=json.dumps({"title": title, "size_bytes": file_size})
    ))
    db.commit()

    return reel_to_dict(reel, project)

def lock_reel(db, reel_id, user):
    # Le verrou du projet sérialise aussi les approbations de deux vidéos concurrentes.
    project = db.query(Project).join(Reel).filter(Reel.id == reel_id).with_for_update(of=Project).first()
    if not project:
        raise HTTPException(404, "Reel introuvable.")
    if not can_manage(user, project):
        raise HTTPException(403, "Action non autorisée.")
    return db.query(Reel).filter_by(id=reel_id).with_for_update().one(), project


def transition(db, reel, user, target, notes=None):
    previous = reel.status
    reel.status, reel.admin_notes = target, notes
    db.add(AuditLog(actor_id=user.id, action=f"reel_{target}", entity_type="reel", entity_id=reel.id,
                    details_json=json.dumps({"from": previous, "to": target, "admin_notes": notes},
                                            ensure_ascii=False)))


@router.post("/{reel_id}/submit")
def submit_reel(reel_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    reel, project = lock_reel(db, reel_id, current_user)
    require_active(project)
    if reel.status not in ("draft", "changes_requested"):
        raise HTTPException(409, "Cette vidéo ne peut plus être soumise.")
    transition(db, reel, current_user, "submitted")
    db.commit()
    return reel_to_dict(reel, project)


@router.post("/{reel_id}/withdraw")
def withdraw_reel(reel_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    reel, project = lock_reel(db, reel_id, current_user)
    if reel.status == "withdrawn":
        raise HTTPException(409, "Cette vidéo est déjà retirée.")
    transition(db, reel, current_user, "withdrawn")
    db.commit()
    return reel_to_dict(reel, project)


@router.get("/{reel_id}/preview")
def preview_reel(reel_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    reel = db.get(Reel, reel_id)
    if not reel:
        raise HTTPException(404, "Reel introuvable.")
    if not can_manage(user, reel.project):
        raise HTTPException(403, "Prévisualisation privée.")
    headers = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
    mime = "video/quicktime" if reel.video_path.lower().endswith(".mov") else "video/mp4"
    if settings.INVESTMAP_SUPABASE:
        return Response(supabase.read(reel.video_path, "reels"), headers=headers, media_type=mime)
    if not Path(reel.video_path).is_file():
        raise HTTPException(404, "Fichier vidéo introuvable.")
    return FileResponse(reel.video_path, headers=headers, media_type=mime)


@router.get("/{reel_id}/stream")
def stream_reel(
    reel_id: str,
    db: Session = Depends(get_db)
):
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail="Reel introuvable")

    # Si le Reel est publié, vérifier que son projet est aussi publié
    project = db.query(Project).filter(Project.id == reel.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable")

    if reel.status != "published" or project.status != "published":
        raise HTTPException(403, "Vidéo non publiée ou accès restreint.")

    if settings.INVESTMAP_SUPABASE:
        return RedirectResponse(supabase.signed_url(reel.video_path, "reels", 300),
                                headers={"Cache-Control": "private, no-store"})
    file_path = Path(reel.video_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Fichier vidéo introuvable")

    return FileResponse(
        path=str(file_path),
        media_type="video/mp4",
        headers={"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    )
