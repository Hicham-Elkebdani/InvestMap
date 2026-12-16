"""Publication atomique dans la transaction de l'événement métier."""
import json

from sqlalchemy import event, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.database import SessionLocal
from app.models.audit_log import AuditLog
from app.models.contact_request import ContactRequest, Message
from app.models.notification import Notification
from app.models.project import Project
from app.models.reel import Reel
from app.models.user import User

ADMIN = {
    "project_submitted": "Dossier à examiner",
    "project_corrected": "Dossier en cours de correction",
    "authorization_requested": "Demande d’accès au dossier",
    "verification_submitted": "Justificatif investisseur à examiner",
    "reel_submitted": "Vidéo à modérer",
}
OWNER = {
    "project_approve": "Projet publié",
    "project_request_changes": "Corrections demandées sur la fiche",
    "reel_published": "Vidéo publiée",
    "reel_changes_requested": "Corrections demandées sur la vidéo",
    "reel_withdrawn": "Vidéo retirée",
}
INVESTOR = {
    "investor_validated": "Profil investisseur validé",
    "investor_rejected": "Justificatif à corriger",
    "authorization_grant": "Accès au dossier accordé",
    "authorization_revoke": "Accès au dossier révoqué ou refusé",
}
CONTACT = {
    "contact_request_sent": "Nouvelle demande de contact",
    "contact_request_accepted": "Mise en relation acceptée",
    "contact_request_rejected": "Mise en relation refusée",
    "message": "Nouveau message privé",
}


def notify(conn, key, recipients, label, destination):
    insert = pg_insert if conn.dialect.name == "postgresql" else sqlite_insert
    for uid in set(recipients):
        conn.execute(insert(Notification).values(user_id=uid, event_key=key, label=label,
                                                destination=destination)
                     .on_conflict_do_nothing(index_elements=["user_id", "event_key"]))


def publish(conn, row):
    message = isinstance(row, Message)
    action = "message" if message else row.action
    entity = row.request_id if message else row.entity_id
    key = ("message:" if message else "audit:") + row.id
    if action in CONTACT:
        contact = conn.execute(select(ContactRequest.investor_id, Project.owner_id, Project.title)
                               .join(Project, ContactRequest.project_id == Project.id)
                               .where(ContactRequest.id == entity)).first()
        if not contact:
            return
        investor, owner, title = contact
        to_owner = row.sender_id == investor if message else action == "contact_request_sent"
        notify(conn, key, [owner if to_owner else investor], f"{CONTACT[action]} · {title}",
               "porteur" if to_owner else "selection")
    elif action in ADMIN:
        admins = conn.scalars(select(User.id).where(User.role == "admin", User.id != row.actor_id))
        notify(conn, key, admins, ADMIN[action], "admin")
    elif action in OWNER:
        model = Reel if action.startswith("reel_") else Project
        item = conn.execute(select(model.owner_id, model.title).where(model.id == entity)).first()
        if item and item.owner_id != row.actor_id:
            notify(conn, key, [item.owner_id], f"{OWNER[action]} · {item.title}", "porteur")
    elif action in INVESTOR:
        if action.startswith("authorization_"):
            uid = json.loads(row.details_json)["investor_id"]
            title = conn.scalar(select(Project.title).where(Project.id == entity))
            notify(conn, key, [uid], f"{INVESTOR[action]} · {title}", "catalogue")
        else:
            notify(conn, key, [entity], INVESTOR[action], "profile")


@event.listens_for(SessionLocal, "after_flush")
def dispatch(session, _context):
    for row in session.new:
        if isinstance(row, (AuditLog, Message)):
            publish(session.connection(), row)
