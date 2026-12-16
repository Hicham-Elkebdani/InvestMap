"""Indicateurs calculés côté serveur sur le périmètre de l'identité authentifiée."""
import json

from fastapi import HTTPException
from sqlalchemy import func

from app.models.assistant_turn import AssistantTurn
from app.models.audit_log import AuditLog
from app.models.authorization import InvestorAuthorization
from app.models.contact_request import ContactRequest
from app.models.project import Project
from app.models.reel import Reel
from app.models.user import User, Verification
from app.models.version import ProjectVersion
from app.services.agents.control import completeness
from app.services.agents.extractor import LABELS
from app.services.conversations import conversations


def owner_summary(db, user):
    counts = (db.query(ContactRequest.project_id, func.count(ContactRequest.id).label("requests"))
              .join(Project, Project.id == ContactRequest.project_id).filter(Project.owner_id == user.id)
              .group_by(ContactRequest.project_id).subquery())
    rows = (db.query(Project, ProjectVersion, counts.c.requests)
            .join(ProjectVersion, (Project.current_version_id == ProjectVersion.id) &
                  (Project.id == ProjectVersion.project_id))
            .outerjoin(counts, counts.c.project_id == Project.id)
            .filter(Project.owner_id == user.id).order_by(Project.updated_at.desc()))
    projects = []
    for p, version, requests in rows:
        facts = json.loads(version.extracted_facts or "{}")
        projects.append(dict(id=p.id, title=version.title or p.title, views=p.public_views,
                             published=p.status == "published", requests=requests or 0,
                             status="withdrawn" if p.status == "withdrawn" else version.status,
                             coverage=completeness(facts), missing=[
                                 label for key, label in LABELS.items()
                                 if facts.get(key, {}).get("status") != "sourced"]))
    return dict(projects=projects, metrics={
        "Dossiers": len(projects),
        "Fiches publiées": sum(p["published"] for p in projects),
        "Consultations publiques": sum(p["views"] for p in projects),
        "Demandes reçues": sum(p["requests"] for p in projects),
    })


def investor_summary(db, user, selections):
    threads = []
    if user.investor_status == "validated":
        projects = (db.query(Project).join(AssistantTurn, Project.id == AssistantTurn.project_id)
                    .join(InvestorAuthorization, Project.id == InvestorAuthorization.project_id)
                    .filter(Project.status == "published", AssistantTurn.user_id == user.id,
                            InvestorAuthorization.investor_id == user.id,
                            InvestorAuthorization.status == "granted").distinct())
        for project in projects:
            try:
                items = conversations(db, user, project.id)
            except HTTPException as error:
                if error.status_code in (403, 404):
                    continue
                raise
            threads.extend(dict(**item, project_id=project.id, project=project.title) for item in items)
    threads.sort(key=lambda item: item["updated_at"], reverse=True)
    return dict(conversations=threads, metrics={
        "Favoris": sum(p["kind"] == "favorite" for p in selections),
        "Projets comparés": sum(p["kind"] == "comparison" for p in selections),
        "Demandes envoyées": db.query(ContactRequest).filter_by(investor_id=user.id).count(),
        "Discussions avec l’assistant": len(threads),
    })


def admin_summary(db):
    pending = (db.query(Project).join(ProjectVersion, Project.current_version_id == ProjectVersion.id)
               .filter(Project.status != "withdrawn", ProjectVersion.project_id == Project.id,
                       ProjectVersion.status == "submitted"))
    runs = db.query(AuditLog).filter_by(entity_type="processing").filter(
        AuditLog.action.in_(["pipeline_completed", "pipeline_failed"]))
    failures = runs.filter_by(action="pipeline_failed")
    errors = []
    for log, title in (failures.with_entities(AuditLog, Project.title)
                       .outerjoin(Project, Project.id == AuditLog.entity_id)
                       .order_by(AuditLog.created_at.desc()).limit(8)):
        try:
            steps = json.loads(log.details_json or "{}").get("steps", [])
            stage = next((s["name"] for s in steps if s.get("status") == "failed"), "Traitement")
        except (AttributeError, KeyError, ValueError, TypeError):
            stage = "Traitement"
        errors.append(dict(id=log.id, title=title or "Dossier indisponible", stage=stage,
                           created_at=log.created_at))
    return dict(errors=errors, metrics={
        "Comptes": db.query(User).count(),
        "Dossiers à examiner": pending.count(),
        "Justificatifs à vérifier": db.query(User).join(Verification, User.id == Verification.id)
            .filter(User.role == "investisseur", User.investor_status == "pending").count(),
        "Accès en attente": db.query(InvestorAuthorization).filter_by(status="pending").count(),
        "Vidéos à modérer": db.query(Reel).filter_by(status="submitted").count(),
        "Traitements terminés": runs.count(),
        "Dont échecs": failures.count(),
    })
