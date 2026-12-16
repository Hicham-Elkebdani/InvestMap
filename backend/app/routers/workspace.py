"""Sélections privées sur les seules fiches du catalogue publié."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.project import Project
from app.models.selection import Selection
from app.models.notification import Notification
from app.services import dashboard, notifications  # enregistre les événements de SessionLocal
from app.models.user import Preferences, User
from app.models.version import ProjectVersion
from app.routers.auth import get_current_user


def no_store(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


router = APIRouter(prefix="/workspace", tags=["Espace personnel"], dependencies=[Depends(no_store)])
Kind = Literal["favorite", "comparison"]


def published(db):
    return db.query(Project).filter(Project.status == "published",
                                    Project.versions.any(ProjectVersion.status == "published"))


def card(project):
    return {key: getattr(project, key) for key in
            ("id", "title", "region", "sector", "stage", "target_amount_dh")}


@router.get("/selections")
def selections(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (published(db).join(Selection, Project.id == Selection.project_id)
            .add_columns(Selection.kind).filter(Selection.user_id == user.id)
            .order_by(Selection.created_at.desc(), Project.id))
    return [dict(kind=kind, **card(project)) for project, kind in rows]


@router.put("/selections/{kind}/{project_id}")
def save(kind: Kind, project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = published(db).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(404, "Fiche non publiée.")
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    db.execute(insert(Selection).values(user_id=user.id, project_id=project_id, kind=kind)
               .on_conflict_do_nothing())
    result = dict(kind=kind, **card(project))
    db.commit()
    return result


@router.delete("/selections/{kind}/{project_id}")
def remove(kind: Kind, project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.query(Selection).filter_by(user_id=user.id, kind=kind, project_id=project_id).delete()
    db.commit()
    return {"removed": True}


class Criteria(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    sector: str = Field("", max_length=180)
    region: str = Field("", max_length=180)
    stage: str = Field("", max_length=180)
    ceiling: float | None = Field(None, ge=0, allow_inf_nan=False)


def investor(user: User = Depends(get_current_user)):
    if user.role != "investisseur":
        raise HTTPException(403, "Espace réservé aux investisseurs.")
    return user


def suggestions(db, user):
    raw = db.query(Preferences.investment_filters).filter_by(id=user.id).scalar()
    criteria = Criteria.model_validate_json(raw) if raw else Criteria()
    fields = {"sector": "Secteur", "region": "Région", "stage": "Stade"}
    projects = published(db).order_by(Project.created_at.desc(), Project.id).all()
    options = {k: sorted({getattr(p, k) for p in projects if getattr(p, k)}) for k in fields}
    ranked = []
    for project in projects:
        reasons = [f"{label} · {value}" for k, label in fields.items()
                   if (value := getattr(criteria, k)) and value == getattr(project, k)]
        if (criteria.ceiling is not None and project.target_amount_dh is not None
                and project.target_amount_dh <= criteria.ceiling):
            reasons.append("Financement dans le budget")
        ranked.append(dict(**card(project), reasons=reasons))
    ranked.sort(key=lambda item: -len(item["reasons"]))
    matches = [row for row in ranked if row["reasons"]]
    return {"criteria": criteria, "options": options, "personalized": bool(matches),
            "projects": (matches or ranked)[:6]}


@router.get("/recommendations")
def recommendations(db: Session = Depends(get_db), user: User = Depends(investor)):
    return suggestions(db, user)


@router.put("/recommendations")
def preferences(data: Criteria, db: Session = Depends(get_db), user: User = Depends(investor)):
    if user.preferences is None:
        user.preferences = Preferences(contact_email=user.email)
    user.preferences.investment_filters = data.model_dump_json()
    db.commit()
    return suggestions(db, user)


@router.get("/notifications")
def inbox(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Notification).filter_by(user_id=user.id).order_by(Notification.created_at.desc())
    return [dict(id=n.id, label=n.label, is_read=n.is_read, destination=n.destination,
                 created_at=n.created_at) for n in rows]


class ReadState(BaseModel):
    is_read: bool


@router.put("/notifications/{notification_id}")
def mark(notification_id: str, data: ReadState, db: Session = Depends(get_db),
         user: User = Depends(get_current_user)):
    row = db.query(Notification).filter_by(id=notification_id, user_id=user.id).first()
    if not row:
        raise HTTPException(404, "Notification introuvable.")
    row.is_read = data.is_read
    db.commit()
    return data


@router.get("/dashboard")
def summary(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "porteur":
        return dashboard.owner_summary(db, user)
    if user.role == "investisseur":
        return dashboard.investor_summary(db, user, selections(db, user))
    if user.role == "admin":
        return dashboard.admin_summary(db)
    raise HTTPException(403, "Rôle non autorisé.")
