import json
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, field_validator
from fastapi import File, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from app.services.versions import (managed_project, working_copy, listing, current_version as get_version,
                                   record_transition, transitions)
from app.services.project_images import save_cover
from app.services.storage import storage_service
from app.services.agents.reader import diagnostics
from app.services.agents.synthesis import synthesize
from app.services.agents.control import completeness
from app.services.agents.orchestrator import progress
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
    target_amount_dh: Optional[float] = Field(None, ge=0, allow_inf_nan=False)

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

def project_to_dict(project: Project, current_user: Optional[User], db: Session, *, catalogue=False) -> dict:
    can_edit = not catalogue and can_manage(current_user, project)
    current_version = next((v for v in project.versions if v.id == project.current_version_id), None) if can_edit else None
    if not current_version:
        current_version = next((v for v in project.versions if can_edit or v.status == "published"), None)
    published_reel = next((r for r in project.reels if r.status == "published"), None)
    access = None
    if current_user and current_user.role == "investisseur":
        access = next((a.status for a in project.authorizations if a.investor_id == current_user.id), None)
    is_authorized = can_edit or investor_access(current_user, project, access)
    facts = json.loads(current_version.extracted_facts or "{}") if current_version and is_authorized else {}
    history = []
    if can_edit:
        for event in transitions(db, project):
            details = json.loads(event.details_json or "{}")
            history.append(dict(id=event.id, action=event.action, actor_id=event.actor_id,
                                created_at=event.created_at, version_number=details.get("version_number"),
                                notes=details.get("admin_notes")))

    def describe(doc):
        return dict(id=doc.id, file_name=doc.file_name, file_size_bytes=doc.file_size_bytes,
                    processing_status=doc.processing_status, page_count=doc.page_count,
                    version_id=doc.version_id, created_at=doc.created_at,
                    reading=diagnostics(json.loads(doc.extracted_text_by_page or "{}")) if can_edit else [])

    documents = sorted(project.documents, key=lambda d: d.created_at, reverse=True)
    active = [d for d in documents if current_version and d.version_id == current_version.id
              and d.processing_status == "completed"]
    fields = listing(project, current_version) if can_edit else listing(project, None)
    image = fields.pop("image_url")
    if image and image.startswith("project-images/covers/"):
        if project.status == "published" and image == project.image_url:
            image = f"/api/projects/{project.id}/cover?v={current_version.id}"
        elif can_edit and settings.INVESTMAP_SUPABASE:
            image = supabase.signed_url(image, "project-images", 900)
        elif can_edit:
            token = storage_service.generate_signed_token(image, "cover", current_user.id, 300)
            image = f"/api/projects/{project.id}/cover?token={token}"
        else:
            image = None
    elif settings.INVESTMAP_SUPABASE and image and image.startswith("project-images/"):
        image = supabase.signed_url(image, "project-images", 900) if is_authorized else None

    return {
        "id": project.id,
        **fields,
        "slug": project.slug or project.id,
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
            "extracted_facts": facts,
            "completeness": completeness(facts) if can_edit else None,
            "synthesis": synthesize(facts) if facts and can_edit else None,
            "missing_fields": json.loads(current_version.missing_fields or "[]") if can_edit else [],
            "clarification_questions": json.loads(current_version.clarification_questions or "[]") if can_edit else []
        } if current_version else None,
        "document": describe(active[0]) if active and is_authorized else None,
        "documents": [describe(d) for d in active] if is_authorized else [],
        "review_history": history,
        "processing": progress(db, project.id) if can_edit else None,
        "managed_reels": [dict(id=r.id, title=r.title, status=r.status, admin_notes=r.admin_notes,
                               duration_seconds=r.duration_seconds)
                          for r in project.reels if r.status != "withdrawn" or r.admin_notes] if can_edit else [],
        "document_history": [describe(d) for d in documents if d not in active] if can_edit else [],
        "has_document": bool(active),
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

    if mine:
        if not current_user or current_user.role != "porteur":
            raise HTTPException(403, "Espace porteur requis.")
        query = query.filter(Project.owner_id == current_user.id)
    else:
        query = query.filter(Project.status == "published")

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
    return [project_to_dict(p, current_user, db, catalogue=not mine) for p in projects]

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
        target_amount_dh=data.target_amount_dh,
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
        target_amount_dh=data.target_amount_dh,
        stage=data.stage or "Prototype / MVP",
        title=project.title, sector=project.sector, region=project.region, city=project.city,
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

    result = project_to_dict(project, current_user, db)
    if project.status == "published" and not can_manage(current_user, project):
        # Ne pas changer la date de modification éditoriale ni enregistrer de visiteur.
        db.query(Project).filter_by(id=project.id, status="published").update(
            {Project.public_views: Project.public_views + 1, Project.updated_at: Project.updated_at},
            synchronize_session=False)
        db.commit()
    return result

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
    project = managed_project(db, project_id, current_user)
    previous = get_version(db, project)
    changes = data.model_dump(exclude_none=True)
    if "target_amount_dh" in data.model_fields_set:
        changes["target_amount_dh"] = data.target_amount_dh
    fields = listing(project, previous)
    if previous.status == "changes_requested" and not any(
        value != fields.get(key, getattr(previous, key)) for key, value in changes.items()
    ):
        raise HTTPException(409, "Corrigez la fiche avant de la soumettre à nouveau.")
    version, _ = working_copy(db, project, current_user)
    manual = set(json.loads(version.manual_fields or "[]"))
    for key, value in changes.items():
        if key in ("stage", "region", "sector", "target_amount_dh") and getattr(version, key) != value:
            manual.add(key)
        setattr(version, key, value)
    version.manual_fields = json.dumps(sorted(manual))

    db.commit()
    db.refresh(project)
    return project_to_dict(project, current_user, db)

@router.post("/{project_id}/submit")
def submit_project_for_validation(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    project = managed_project(db, project_id, current_user)
    version = get_version(db, project)
    if version.status != "draft":
        raise HTTPException(409, "Seul un brouillon corrigé peut être soumis.")
    if project.status != "published":
        project.status = "submitted"
    version.status = "submitted"
    version.admin_notes = None
    record_transition(db, project, version, current_user, "project_submitted", "draft")

    db.commit()
    db.refresh(project)
    return project_to_dict(project, current_user, db)


@router.post("/{project_id}/archive")
def archive(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = managed_project(db, project_id, user)
    version = get_version(db, project)
    record_transition(db, project, version, user, "project_archived", version.status)
    project.status = "withdrawn"
    db.commit()
    return {"status": "withdrawn"}


@router.post("/{project_id}/cover")
def upload_cover(project_id: str, file: UploadFile = File(), db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    project = managed_project(db, project_id, user)
    version, _ = working_copy(db, project, user)
    version.image_url = save_cover(file.file.read(5 * 1024 * 1024 + 1))
    db.add(AuditLog(actor_id=user.id, action="cover_updated", entity_type="project", entity_id=project.id))
    db.commit()
    return {"ok": True}


@router.get("/{project_id}/cover")
def public_cover(project_id: str, token: str | None = None, db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if project and token and not settings.INVESTMAP_SUPABASE:
        version = db.get(ProjectVersion, project.current_version_id)
        if version and version.project_id == project.id and (version.image_url or "").startswith("project-images/covers/"):
            payload = storage_service.verify_signed_token(token, version.image_url, "cover")
            if can_manage(db.get(User, payload["uid"]), project):
                return FileResponse(settings.STORAGE_PATH / version.image_url, media_type="image/jpeg",
                                    headers={"Cache-Control": "private, no-store"})
    if not project or project.status != "published" or not (project.image_url or "").startswith("project-images/covers/"):
        raise HTTPException(404, "Image indisponible.")
    headers = {"Cache-Control": "no-store"}
    if settings.INVESTMAP_SUPABASE:
        return RedirectResponse(supabase.signed_url(project.image_url, "project-images"), headers=headers)
    return FileResponse(settings.STORAGE_PATH / project.image_url, media_type="image/jpeg", headers=headers)
