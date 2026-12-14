from datetime import datetime, timezone
from uuid import uuid4
from io import BytesIO
from fastapi import Response
from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy.orm import defer
from app.models.audit_log import AuditLog
from app.models.user import Verification
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.user import User, Preferences
from app.routers.auth import get_current_user, identity_profile, user_to_dict
from app.services import supabase

router = APIRouter(prefix="/profile", tags=["Profil"])


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str = Field(min_length=2, max_length=100)
    contact_email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str = Field(default="", max_length=32, pattern=r"^[+0-9 ().-]*$")
    organization: str = Field(default="", max_length=150)
    bio: str = Field(default="", max_length=1000)
    is_mre: bool
    landing: Literal["home", "catalogue", "reels"]


def preferences(user):
    if user.preferences is None:
        user.preferences = Preferences(contact_email=user.email)
    return user.preferences


@router.put("")
def update(form: Profile, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = preferences(user)
    user.full_name, user.organization = form.full_name, form.organization
    user.bio, user.is_mre = form.bio, form.is_mre
    prefs.contact_email, prefs.phone, prefs.landing = form.contact_email, form.phone, form.landing
    db.commit()
    return user_to_dict(user)


@router.post("/avatar")
def avatar(file: UploadFile = File(), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = file.file.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(413, "Photo de 2 Mo maximum.")
    output = BytesIO()
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as img:
            if img.width * img.height > 16000000:
                raise ValueError
            photo = ImageOps.fit(ImageOps.exif_transpose(img).convert("RGB"), (192, 192))
            photo.save(output, format="JPEG", quality=85, exif=b"")
    except (Image.DecompressionBombError, ValueError, OSError, SyntaxError):
        raise HTTPException(400, "Photo JPEG, PNG ou WebP invalide ou trop grande.") from None
    preferences(user).avatar = output.getvalue()
    db.commit()
    return user_to_dict(user)


def verification_info(user, proof):
    return {
        "status": user.investor_status,
        "revision": proof.revision if proof else None,
        "submitted_at": proof.submitted_at if proof else None,
        "reason": proof.reason if proof else None,
    }


@router.get("/verification")
def verification(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "investisseur":
        raise HTTPException(403, "Réservé aux investisseurs.")
    return verification_info(user, db.get(Verification, user.id, options=[defer(Verification.proof)]))


@router.post("/verification")
def submit_proof(file: UploadFile = File(), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.role != "investisseur":
        raise HTTPException(403, "Réservé aux investisseurs.")
    data = file.file.read(5242881)
    if len(data) > 5242880:
        raise HTTPException(413, "Dossier de 5 Mo maximum.")
    try:
        if not data.startswith(b"%PDF-"):
            raise ValueError
        pdf = PdfReader(BytesIO(data), strict=True)
        if pdf.is_encrypted or not len(pdf.pages):
            raise ValueError
    except (PdfReadError, ValueError, KeyError, TypeError, IndexError, RecursionError, OSError):
        raise HTTPException(400, "Joignez un PDF lisible non protégé.") from None
    user = db.query(User).filter_by(id=user.id).populate_existing().with_for_update().one()
    proof = db.get(Verification, user.id, options=[defer(Verification.proof)])
    if user.investor_status == "validated" or (proof and user.investor_status != "rejected"):
        raise HTTPException(409, "Le dossier est déjà en examen ou validé.")
    if not proof:
        proof = Verification(id=user.id)
        db.add(proof)
    proof.revision = str(uuid4())
    proof.submitted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    proof.proof, proof.reason = data, None
    user.investor_status = "pending"
    db.add(AuditLog(actor_id=user.id, action="verification_submitted", entity_type="verification",
                    entity_id=proof.revision))
    db.commit()
    return verification_info(user, proof)


@router.get("/verification/{investor_id}/{revision}")
def download_proof(investor_id: str, revision: str, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    if user.role != "admin" and not (user.role == "investisseur" and user.id == investor_id):
        raise HTTPException(403, "Dossier privé.")
    proof = db.query(Verification).filter_by(id=investor_id, revision=revision).first()
    if not proof:
        raise HTTPException(404, "Dossier indisponible.")
    return Response(proof.proof, media_type="application/pdf", headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Content-Disposition": 'attachment; filename="justificatifs.pdf"',
        "Content-Security-Policy": "sandbox",
    })


class Password(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=8, max_length=128)


@router.put("/password")
def change_password(form: Password, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not settings.INVESTMAP_SUPABASE:
        raise HTTPException(404, "Indisponible en démonstration.")
    check = supabase.request("POST", "/auth/v1/token?grant_type=password",
                             json={"email": user.email, "password": form.current})
    if not check.is_success:
        raise HTTPException(403, "Mot de passe actuel incorrect.")
    data = check.json()
    token = data["access_token"]
    try:
        if identity_profile(db, data["user"]["id"]) != user:
            raise HTTPException(403, "Identité incorrecte.")
        result = supabase.request("PUT", "/auth/v1/user", token=token, json={"password": form.password})
        if not result.is_success:
            raise HTTPException(400, "Nouveau mot de passe refusé.")
    finally:
        supabase.request("POST", "/auth/v1/logout?scope=local", token=token)
    return {"ok": True}
