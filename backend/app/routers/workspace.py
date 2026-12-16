"""Sélections privées sur les seules fiches du catalogue publié."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.project import Project
from app.models.selection import Selection
from app.models.user import User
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
