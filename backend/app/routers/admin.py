import json
import uuid
from datetime import datetime, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session, selectinload, defer
from app.models.user import Verification
from app.routers.profile import verification_info
from app.database import get_db
from app.services.versions import publish_listing, managed_project, current_version, record_transition, transitions
from app.models.user import User
from app.models.project import Project
from app.models.version import ProjectVersion
from app.models.reel import Reel
from app.models.authorization import InvestorAuthorization
from app.models.audit_log import AuditLog
from app.models.document import Document
from app.routers.auth import get_current_admin
from app.routers.projects import project_to_dict
from app.routers.reels import reel_to_dict

router = APIRouter(prefix="/admin", tags=["Administration"])

class ProjectReviewRequest(BaseModel):
    submission_id: str | None = None
    decision: str  # approve, request_changes
    admin_notes: Optional[str] = None

class ReelReviewRequest(BaseModel):
    decision: str  # approve, request_changes
    admin_notes: Optional[str] = None

class InvestorValidationRequest(BaseModel):
    status: str
    revision: str
    notes: str

class AuthorizationGrantRequest(BaseModel):
    investor_id: str
    project_id: str
    action: str  # grant, revoke
    notes: Optional[str] = None

@router.get("/pending-projects")
def get_pending_projects(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    projects = (
        db.query(Project)
        .join(ProjectVersion, Project.current_version_id == ProjectVersion.id)
        .filter(Project.status != "withdrawn", ProjectVersion.project_id == Project.id,
                ProjectVersion.status == "submitted")
        .order_by(Project.updated_at.desc())
        .all()
    )
    return [project_to_dict(p, admin, db) for p in projects]

@router.post("/projects/{project_id}/review")
def review_project(
    project_id: str,
    data: ProjectReviewRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    project = managed_project(db, project_id, admin)
    version = current_version(db, project)
    if version.status != "submitted":
        raise HTTPException(409, "Cette version n’est pas en attente de validation.")
    submission = transitions(db, project).filter(AuditLog.action == "project_submitted").first()
    if data.submission_id and (not submission or submission.id != data.submission_id):
        raise HTTPException(409, "Une nouvelle soumission est disponible. Actualisez la liste.")
    notes = (data.admin_notes or "").strip()
    if data.decision == "approve":
        publish_listing(project, version)
        version.validated_at = datetime.now(timezone.utc)
        version.admin_notes = None
    elif data.decision == "request_changes":
        if not 3 <= len(notes) <= 1000:
            raise HTTPException(400, "Précisez les corrections en 3 à 1 000 caractères.")
        if project.status != "published":
            project.status = "changes_requested"
        version.status = "changes_requested"
        version.admin_notes = notes
    else:
        raise HTTPException(400, "Décision invalide.")
    record_transition(db, project, version, admin, f"project_{data.decision}", "submitted",
                      submission_id=submission.id if submission else None,
                      decision=data.decision, admin_notes=version.admin_notes)

    db.commit()
    db.refresh(project)
    return project_to_dict(project, admin, db)

@router.get("/pending-reels")
def get_pending_reels(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    reels = (
        db.query(Reel)
        .filter(Reel.status.in_(["submitted", "changes_requested"]))
        .order_by(Reel.updated_at.desc())
        .all()
    )
    return [reel_to_dict(r) for r in reels]

@router.post("/reels/{reel_id}/review")
def review_reel(
    reel_id: str,
    data: ReelReviewRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    reel = db.query(Reel).filter(Reel.id == reel_id).first()
    if not reel:
        raise HTTPException(status_code=404, detail="Reel introuvable")

    project = db.query(Project).filter(Project.id == reel.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Projet lié introuvable")

    if data.decision == "approve":
        # Règle stricte 4.1 : Publier le Reel UNIQUEMENT lorsque sa fiche projet est publiée
        if project.status != "published":
            raise HTTPException(
                status_code=400,
                detail="Impossible de publier le Reel : la fiche du projet parent doit d'abord être validée et publiée."
            )
        
        # S'assurer qu'un seul reel est publié à la fois pour ce projet
        db.query(Reel).filter(
            Reel.project_id == project.id,
            Reel.id != reel.id,
            Reel.status == "published"
        ).update({"status": "withdrawn"})

        reel.status = "published"
        reel.admin_notes = None
    elif data.decision == "request_changes":
        reel.status = "changes_requested"
        reel.admin_notes = data.admin_notes or "Corrections demandées sur le Reel."
    else:
        raise HTTPException(status_code=400, detail="Décision invalide.")

    db.add(AuditLog(
        actor_id=admin.id,
        action=f"reel_{data.decision}",
        entity_type="reel",
        entity_id=reel.id,
        details_json=json.dumps({"decision": data.decision, "admin_notes": data.admin_notes})
    ))

    db.commit()
    db.refresh(reel)
    return reel_to_dict(reel, project)

@router.get("/investors")
def list_investors(
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    investors = db.query(User).options(
        selectinload(User.verification).defer(Verification.proof)
    ).filter(User.role == "investisseur").all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "investor_status": u.investor_status,
            "verification": verification_info(u, u.verification),
            "organization": u.organization,
            "is_mre": u.is_mre,
            "created_at": u.created_at.isoformat() if u.created_at else None
        }
        for u in investors
    ]

@router.post("/investors/{investor_id}/validate")
def validate_investor(
    investor_id: str,
    data: InvestorValidationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    investor = db.query(User).filter(User.id == investor_id, User.role == "investisseur").with_for_update().first()
    if not investor:
        raise HTTPException(status_code=404, detail="Investisseur introuvable")

    if data.status not in ("validated", "rejected"):
        raise HTTPException(status_code=400, detail="Statut invalide")

    proof = db.get(Verification, investor.id, options=[defer(Verification.proof)])
    if not proof or proof.revision != data.revision or investor.investor_status != "pending":
        raise HTTPException(409, "Dossier absent, remplacé ou déjà traité.")
    if not 3 <= len(data.notes.strip()) <= 1000:
        raise HTTPException(400, "Indiquez un motif de 3 à 1 000 caractères.")
    proof.reason = data.notes.strip()
    investor.investor_status = data.status

    db.add(AuditLog(
        actor_id=admin.id,
        action=f"investor_{data.status}",
        entity_type="user",
        entity_id=investor.id,
        details_json=json.dumps({"revision": data.revision, "notes": proof.reason})
    ))

    db.commit()
    return {"id": investor.id, "email": investor.email, "investor_status": investor.investor_status}

@router.get("/authorizations")
def list_access(db: Session = Depends(get_db), admin: User = Depends(get_current_admin)):
    rows = db.query(InvestorAuthorization, User.full_name, Project.title).join(
        User, User.id == InvestorAuthorization.investor_id
    ).join(Project, Project.id == InvestorAuthorization.project_id).order_by(
        InvestorAuthorization.created_at.desc()
    ).all()
    return [dict(id=row.id, investor_id=row.investor_id, project_id=row.project_id,
                 investor=name, project=title, status=row.status) for row, name, title in rows]


@router.post("/authorizations")
def manage_authorization(
    data: AuthorizationGrantRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    investor = db.query(User).filter_by(id=data.investor_id, role="investisseur").first()
    project = db.get(Project, data.project_id)
    auth = db.query(InvestorAuthorization).filter_by(
        investor_id=data.investor_id, project_id=data.project_id
    ).with_for_update().first()
    if not investor or not project or not auth:
        raise HTTPException(404, "Demande introuvable.")
    if data.action == "grant":
        if investor.investor_status != "validated" or project.status != "published":
            raise HTTPException(403, "Profil validé et projet publié requis.")
        if auth.status != "pending":
            raise HTTPException(409, "Aucune demande en attente.")
        auth.status = "granted"
    elif data.action == "revoke":
        if auth.status not in ("granted", "pending"):
            raise HTTPException(409, "Accès déjà révoqué.")
        auth.status = "revoked"
    else:
        raise HTTPException(400, "Action inconnue.")
    auth.granted_by, auth.notes = admin.id, data.notes

    db.add(AuditLog(
        actor_id=admin.id,
        action=f"authorization_{data.action}",
        entity_type="authorization",
        entity_id=data.project_id,
        details_json=json.dumps({"investor_id": data.investor_id, "action": data.action})
    ))

    db.commit()
    return {"status": auth.status}

@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "actor_id": l.actor_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": json.loads(l.details_json or "{}"),
            "created_at": l.created_at.isoformat() if l.created_at else None
        }
        for l in logs
    ]
