import json
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from fastapi import File, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from app.services.project_images import save_cover
from app.services.permissions import require_active
from sqlalchemy.orm import Session, selectinload, joinedload
from app.config import settings
from app.services import supabase
from app.services.permissions import can_manage, investor_access
from sqlalchemy.exc import IntegrityError
from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.version import ProjectVersion
from app.models.document import Document
from app.models.reel import Reel
from app.models.authorization import InvestorAuthorization
from app.models.audit_log import AuditLog
from app.routers.auth import get_current_user, get_optional_current_user

router = APIRouter(prefix="/projects", tags=["Projets"])

class ProjectFields(BaseModel):
    @field_validator("title", "sector", "region", "stage", "city", check_fields=False)
    @classmethod
    def clean_text(cls, value, info):
        if value is None:
            return None
        value = value.strip()
        if (not value and info.field_name != "city") or len(value) > 180:
            raise ValueError("Champ vide ou trop long.")
        return value


class CreateProjectRequest(ProjectFields):
    title: str
    sector: str
    region: str
    city: Optional[str] = None
    stage: Optional[str] = "Prototype / MVP"
    target_amount_dh: float = Field(0, ge=0, allow_inf_nan=False)

class UpdateVersionRequest(ProjectFields):
    title: Optional[str] = None
    city: Optional[str] = None
    summary: Optional[str] = None
    detailed_description: Optional[str] = None
    team_description: Optional[str] = None
    target_amount_dh: Optional[float] = Field(None, ge=0, allow_inf_nan=False)
    stage: Optional[str] = None
    sector: Optional[str] = None
    region: Optional[str] = None

def project_to_dict(project: Project, current_user: Optional[User], db: Session) -> dict:
    can_edit = can_manage(current_user, project)
    current_version = next((v for v in project.versions if v.id == project.current_version_id), None) if can_edit else None
    if not current_version:
        current_version = next((v for v in project.versions if can_edit or v.status == "published"), None)
    published_reel = next((r for r in project.reels if r.status == "published"), None)
    access = None
    if current_user and current_user.role == "investisseur":
        access = next((a.status for a in project.authorizations if a.investor_id == current_user.id), None)
    is_authorized = can_edit or investor_access(current_user, project, access)
    doc = max((d for d in project.documents if current_version and d.version_id == current_version.id),
              key=lambda d: d.created_at, default=None)
    image = project.image_url
    if image and image.startswith("project-images/covers/"):
        if project.status == "published":
            image = f"/api/projects/{project.id}/cover"
        elif settings.INVESTMAP_SUPABASE and can_edit:
            image = supabase.signed_url(image, "project-images", 900)
        else:
            image = None
    elif settings.INVESTMAP_SUPABASE and image and image.startswith("project-images/"):
        image = supabase.signed_url(image, "project-images", 900) if is_authorized else None

    return {
        "id": project.id,
        "title": project.title,
        "slug": project.slug or project.id,
        "sector": project.sector,
        "region": project.region,
        "city": project.city,
        "stage": project.stage,
        "target_amount_dh": project.target_amount_dh,
        "image_url": image,
        "reliability_score": project.reliability_score or "98/100",
        "cri_label": project.cri_label or "Fiche Publiée & Validée CRI",
        "status": project.status,
        "owner_id": project.owner_id,
        "owner_name": project.owner.full_name if project.owner else "Porteur",
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "is_authorized": is_authorized,
        "access_status": access,
        "current_version": {
            "id": current_version.id,
            "version_number": current_version.version_number,
            "summary": current_version.summary,
            "detailed_description": current_version.detailed_description,
            "team_description": current_version.team_description,
            "target_amount_dh": current_version.target_amount_dh,
            "stage": current_version.stage,
            "status": current_version.status,
            "admin_notes": current_version.admin_notes if can_edit else None,
            "extracted_facts": json.loads(current_version.extracted_facts or "{}") if is_authorized else {},
            "missing_fields": json.loads(current_version.missing_fields or "[]") if can_edit else [],
            "clarification_questions": json.loads(current_version.clarification_questions or "[]") if can_edit else []
        } if current_version else None,
        "document": {
            "id": doc.id,
            "file_name": doc.file_name,
            "file_size_bytes": doc.file_size_bytes,
            "processing_status": doc.processing_status,
            "page_count": doc.page_count
        } if doc and is_authorized else None,
        "has_document": bool(doc),
        "reel": {
            "id": published_reel.id,
            "title": published_reel.title,
            "duration_seconds": published_reel.duration_seconds,
            "status": published_reel.status,
            "transcript": published_reel.transcript
        } if published_reel else None
    }

@router.get("")
def list_projects(
    mine: bool = False,
    region: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    stage: Optional[str] = Query(None),
    min_amount: Optional[float] = Query(None),
    max_amount: Optional[float] = Query(None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    query = db.query(Project).options(
        joinedload(Project.owner), selectinload(Project.versions), selectinload(Project.reels),
        selectinload(Project.documents).load_only(Document.id, Document.version_id, Document.created_at,
            Document.file_name, Document.file_size_bytes, Document.processing_status, Document.page_count),
    )
    if current_user and current_user.role == "investisseur":
        query = query.options(selectinload(Project.authorizations))

    # Filtrage par rôle :
    # Les investisseurs et visiteurs publics ne voient QUE les projets publiés.
    # Les porteurs voient les projets publiés + leurs propres projets.
    # Les admins voient tout.
    if mine:
        if not current_user or current_user.role != "porteur":
            raise HTTPException(403, "Espace porteur requis.")
        query = query.filter(Project.owner_id == current_user.id)
    else:
        query = query.filter(Project.status != "withdrawn")
    if not current_user or current_user.role not in ("porteur", "admin"):
        query = query.filter(Project.status == "published")
    elif current_user.role == "porteur":
        query = query.filter((Project.status == "published") | (Project.owner_id == current_user.id))

    if region:
        query = query.filter(Project.region == region)
    if sector:
        query = query.filter(Project.sector == sector)
    if stage:
        query = query.filter(Project.stage == stage)
    if min_amount is not None:
        query = query.filter(Project.target_amount_dh >= min_amount)
    if max_amount is not None:
        query = query.filter(Project.target_amount_dh <= max_amount)

    projects = query.order_by(Project.created_at.desc()).all()
    return [project_to_dict(p, current_user, db) for p in projects]

@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(
    data: CreateProjectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role not in ("porteur", "admin"):
        raise HTTPException(status_code=403, detail="Seul un porteur de projet peut déposer un projet.")

    project_id = str(uuid.uuid4())
    version_id = str(uuid.uuid4())

    project = Project(
        id=project_id,
        title=data.title,
        slug=f"{data.title.lower().replace(' ', '-')}-{str(uuid.uuid4())[:8]}",
        sector=data.sector,
        region=data.region,
        city=data.city,
        stage=data.stage or "Prototype / MVP",
        target_amount_dh=data.target_amount_dh or 0.0,
        status="draft",
        owner_id=current_user.id,
        current_version_id=version_id
    )
    db.add(project)

    version = ProjectVersion(
        id=version_id,
        project_id=project_id,
        version_number=1,
        summary=f"Projet {data.title} en cours de préparation.",
        detailed_description="",
        team_description="",
        target_amount_dh=data.target_amount_dh or 0.0,
        stage=data.stage or "Prototype / MVP",
        status="draft"
    )
    db.add(version)

    # Log
    db.add(AuditLog(
        actor_id=current_user.id,
        action="project_created",
        entity_type="project",
        entity_id=project_id,
        details_json=json.dumps({"title": data.title, "region": data.region})
    ))

    db.commit()
    db.refresh(project)
    return project_to_dict(project, current_user, db)

@router.get("/{project_id}")
def get_project_detail(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable")

    # Vérification d'accès
    if project.status != "published":
        if not can_manage(current_user, project):
            raise HTTPException(status_code=403, detail="Ce projet n'est pas encore accessible au public.")

    return project_to_dict(project, current_user, db)

@router.post("/{project_id}/access", status_code=201)
def request_access(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role != "investisseur" or user.investor_status != "validated":
        raise HTTPException(403, "Profil investisseur validé requis.")
    project = db.query(Project).filter_by(id=project_id, status="published").first()
    if not project:
        raise HTTPException(404, "Projet indisponible.")
    access = db.query(InvestorAuthorization).filter_by(
        investor_id=user.id, project_id=project_id
    ).with_for_update().first()
    if access and access.status != "revoked":
        raise HTTPException(409, "Une demande ou une autorisation existe déjà.")
    if not access:
        access = InvestorAuthorization(investor_id=user.id, project_id=project_id)
        db.add(access)
    access.status, access.granted_by, access.notes = "pending", None, None
    db.add(AuditLog(actor_id=user.id, action="authorization_requested", entity_type="project",
                    entity_id=project_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Demande déjà enregistrée.") from None
    return {"status": "pending"}


@router.put("/{project_id}/version")
def update_project_version(
    project_id: str,
    data: UpdateVersionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable")

    if not can_manage(current_user, project):
        raise HTTPException(status_code=403, detail="Action non autorisée sur ce projet")

    version = db.query(ProjectVersion).filter(ProjectVersion.id == project.current_version_id,
                                             ProjectVersion.project_id == project.id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Version introuvable")

    require_active(project)
    for key in ("title", "city", "sector", "region"):
        if getattr(data, key) is not None:
            setattr(project, key, getattr(data, key))
    if version.status == "published":
        # Créer un nouveau brouillon si modification après publication (Critère 6)
        new_version_num = version.version_number + 1
        new_version = ProjectVersion(
            id=str(uuid.uuid4()),
            project_id=project.id,
            version_number=new_version_num,
            summary=data.summary or version.summary,
            detailed_description=data.detailed_description or version.detailed_description,
            team_description=data.team_description or version.team_description,
            target_amount_dh=data.target_amount_dh if data.target_amount_dh is not None else version.target_amount_dh,
            stage=data.stage or version.stage,
            extracted_facts=version.extracted_facts,
            missing_fields=version.missing_fields,
            clarification_questions=version.clarification_questions,
            status="draft"
        )
        db.add(new_version)
        project.current_version_id = new_version.id
        version = new_version
    else:
        if data.summary is not None:
            version.summary = data.summary
        if data.detailed_description is not None:
            version.detailed_description = data.detailed_description
        if data.team_description is not None:
            version.team_description = data.team_description
        if data.target_amount_dh is not None:
            version.target_amount_dh = data.target_amount_dh
            project.target_amount_dh = data.target_amount_dh
        if data.stage is not None:
            version.stage = data.stage
            project.stage = data.stage
        if data.sector is not None:
            project.sector = data.sector
        if data.region is not None:
            project.region = data.region

    db.commit()
    db.refresh(project)
    return project_to_dict(project, current_user, db)

@router.post("/{project_id}/submit")
def submit_project_for_validation(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet introuvable")

    if not can_manage(current_user, project):
        raise HTTPException(status_code=403, detail="Seul le porteur peut soumettre le projet.")

    version = db.query(ProjectVersion).filter(ProjectVersion.id == project.current_version_id,
                                             ProjectVersion.project_id == project.id).first()
    if not version:
        raise HTTPException(status_code=404, detail="Version introuvable")

    require_active(project)
    project.status = "submitted"
    version.status = "submitted"

    db.add(AuditLog(
        actor_id=current_user.id,
        action="project_submitted",
        entity_type="project",
        entity_id=project.id,
        details_json=json.dumps({"version_number": version.version_number})
    ))

    db.commit()
    db.refresh(project)
    return project_to_dict(project, current_user, db)


def managed_project(db, project_id, user):
    project = db.query(Project).filter_by(id=project_id).with_for_update().first()
    if not project:
        raise HTTPException(404, "Projet introuvable.")
    if not can_manage(user, project):
        raise HTTPException(403, "Action non autorisée.")
    require_active(project)
    return project


@router.post("/{project_id}/archive")
def archive(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = managed_project(db, project_id, user)
    project.status = "withdrawn"
    db.add(AuditLog(actor_id=user.id, action="project_archived", entity_type="project", entity_id=project.id))
    db.commit()
    return {"status": "withdrawn"}


@router.post("/{project_id}/cover")
def upload_cover(project_id: str, file: UploadFile = File(), db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    project = managed_project(db, project_id, user)
    project.image_url = save_cover(file.file.read(5 * 1024 * 1024 + 1))
    db.add(AuditLog(actor_id=user.id, action="cover_updated", entity_type="project", entity_id=project.id))
    db.commit()
    return {"ok": True}


@router.get("/{project_id}/cover")
def public_cover(project_id: str, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.status != "published" or not (project.image_url or "").startswith("project-images/covers/"):
        raise HTTPException(404, "Image indisponible.")
    headers = {"Cache-Control": "no-store"}
    if settings.INVESTMAP_SUPABASE:
        return RedirectResponse(supabase.signed_url(project.image_url, "project-images"), headers=headers)
    return FileResponse(settings.STORAGE_PATH / project.image_url, media_type="image/jpeg", headers=headers)
