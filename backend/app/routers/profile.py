from io import BytesIO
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
