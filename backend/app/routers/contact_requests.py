import json
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session
from fastapi import Response
from app.database import get_db
from app.models.user import User
from app.models.project import Project
from app.models.contact_request import ContactRequest, Message
from app.models.audit_log import AuditLog
from app.routers.auth import get_current_user

router = APIRouter(prefix="/contact-requests", tags=["Mises en relation"])

class CreateContactRequest(BaseModel):
    project_id: str
    message: str

class RespondContactRequest(BaseModel):
    status: str  # accepted, rejected
    response_message: Optional[str] = None

def request_to_dict(req: ContactRequest) -> dict:
    return {
        "id": req.id,
        "project_id": req.project_id,
        "project_title": req.project.title if req.project else "",
        "project_region": req.project.region if req.project else "",
        "project_sector": req.project.sector if req.project else "",
        "investor_id": req.investor_id,
        "investor_name": req.investor.full_name if req.investor else "",
        "investor_email": req.investor.email if req.investor else "",
        "investor_organization": req.investor.organization if req.investor else "",
        "is_mre": req.investor.is_mre if req.investor else False,
        "message": req.message,
        "status": req.status,
        "response_message": req.response_message,
        "created_at": req.created_at.isoformat() if req.created_at else None,
        "updated_at": req.updated_at.isoformat() if req.updated_at else None
    }

@router.post("", status_code=status.HTTP_201_CREATED)
def create_contact_request(
    data: CreateContactRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "investisseur":
        raise HTTPException(
            status_code=403,
            detail="Seuls les investisseurs peuvent envoyer une demande de mise en relation."
        )

    project = db.query(Project).filter(Project.id == data.project_id).first()
    if not project or project.status != "published":
        raise HTTPException(status_code=404, detail="Projet non trouvé ou non disponible.")

    # Règle stricte anti-doublon : Empêcher les demandes de contact actives en double
    existing_active = db.query(ContactRequest).filter(
        ContactRequest.project_id == data.project_id,
        ContactRequest.investor_id == current_user.id,
        ContactRequest.status == "pending"
    ).first()
    if existing_active:
        raise HTTPException(
            status_code=400,
            detail="Une demande de contact est déjà en attente pour ce projet. Veuillez attendre la réponse du porteur."
        )

    req_id = str(uuid.uuid4())
    req = ContactRequest(
        id=req_id,
        project_id=data.project_id,
        investor_id=current_user.id,
        message=data.message.strip(),
        status="pending"
    )
    db.add(req)

    db.add(AuditLog(
        actor_id=current_user.id,
        action="contact_request_sent",
        entity_type="contact_request",
        entity_id=req_id,
        details_json=json.dumps({"project_id": data.project_id, "investor_id": current_user.id})
    ))

    db.commit()
    db.refresh(req)
    return request_to_dict(req)

@router.get("/my")
def get_my_contact_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.role == "porteur":
        # Récupère les demandes reçues sur tous les projets du porteur
        requests = (
            db.query(ContactRequest)
            .join(Project, Project.id == ContactRequest.project_id)
            .filter(Project.owner_id == current_user.id)
            .order_by(ContactRequest.created_at.desc())
            .all()
        )
    elif current_user.role == "investisseur":
        # Récupère les demandes envoyées par l'investisseur
        requests = (
            db.query(ContactRequest)
            .filter(ContactRequest.investor_id == current_user.id)
            .order_by(ContactRequest.created_at.desc())
            .all()
        )
    elif current_user.role == "admin":
        requests = db.query(ContactRequest).order_by(ContactRequest.created_at.desc()).all()

    else:
        raise HTTPException(403, "Rôle non autorisé.")
    return [request_to_dict(r) for r in requests]

@router.post("/{request_id}/respond")
def respond_contact_request(
    request_id: str,
    data: RespondContactRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    req = db.query(ContactRequest).filter(ContactRequest.id == request_id).with_for_update().first()
    if not req:
        raise HTTPException(status_code=404, detail="Demande introuvable")

    project = db.query(Project).filter(Project.id == req.project_id).first()
    if not project or current_user.role != "porteur" or project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Seul le porteur du projet peut répondre à cette demande.")

    if req.status != "pending":
        raise HTTPException(409, "Une décision est déjà enregistrée.")
    if data.status not in ("accepted", "rejected"):
        raise HTTPException(status_code=400, detail="Statut de réponse invalide ('accepted' ou 'rejected').")

    req.status = data.status
    req.response_message = data.response_message
    
    db.add(AuditLog(
        actor_id=current_user.id,
        action=f"contact_request_{data.status}",
        entity_type="contact_request",
        entity_id=req.id,
        details_json=json.dumps({"response_message": data.response_message})
    ))

    db.commit()
    return request_to_dict(req)


class NewMessage(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    body: str = Field(min_length=1, max_length=3000)


def participant(request_id: str, response: Response, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    response.headers["Cache-Control"] = "private, no-store"
    req = db.get(ContactRequest, request_id)
    if not req or not (user.id == req.investor_id or user.id == req.project.owner_id):
        raise HTTPException(403, "Discussion inaccessible.")
    if req.status != "accepted":
        raise HTTPException(409, "La demande doit être acceptée avant tout échange.")
    return req


def message_data(message, user):
    return {"id": message.id, "mine": message.sender_id == user.id,
            "body": message.body, "created_at": message.created_at}


@router.get("/{request_id}/messages")
def messages(req: ContactRequest = Depends(participant), user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    rows = db.query(Message).filter_by(request_id=req.id).order_by(Message.created_at, Message.id)
    return [message_data(row, user) for row in rows]


@router.post("/{request_id}/messages", status_code=201)
def send_message(data: NewMessage, req: ContactRequest = Depends(participant),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = Message(request_id=req.id, sender_id=user.id, body=data.body)
    db.add(row)
    db.flush()
    result = message_data(row, user)
    db.commit()
    return result
