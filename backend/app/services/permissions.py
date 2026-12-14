"""Règles communes aux projets et aux ressources qui en dépendent."""


from fastapi import HTTPException

from app.models.authorization import InvestorAuthorization
from app.models.version import ProjectVersion


def investor_access(user, project, status):
    return bool(user and user.role == "investisseur" and user.investor_status == "validated"
                and project.status == "published" and status == "granted")


def published_dossier(db, user, project):
    """Réévaluer les droits pour chaque requête de fichier et chaque question."""
    if user.role == "investisseur" and user.investor_status != "validated":
        raise HTTPException(403, "Votre profil investisseur doit être validé par un administrateur.")
    grant = db.query(InvestorAuthorization.status).filter_by(
        investor_id=user.id, project_id=project.id
    ).scalar()
    if not investor_access(user, project, grant):
        raise HTTPException(403, "Accès au dossier confidentiel non accordé.")
    version = db.query(ProjectVersion).filter_by(project_id=project.id, status="published").order_by(
        ProjectVersion.version_number.desc()).first()
    if not version:
        raise HTTPException(403, "Aucune version accessible.")
    return version


def require_active(project):
    if project.status == "withdrawn":
        raise HTTPException(409, "Ce projet est archivé.")


def can_manage(user, resource):
    if not user or not resource:
        return False
    return user.role == "admin" or (user.role == "porteur" and resource.owner_id == user.id)
