from datetime import datetime, timezone, timedelta
from typing import Optional
import jwt
import base64
import hashlib
import secrets
from uuid import UUID
from fastapi import Request, Response
from pydantic import Field
from fastapi import APIRouter, Depends, HTTPException, Header, status
from pydantic import BaseModel, ValidationError
from sqlalchemy import text
from app.services import supabase
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.config import settings

router = APIRouter(prefix="/auth", tags=["Authentification"])

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class LoginRequest(BaseModel):
    email: str
    password: Optional[str] = None

class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    role: str  # "investisseur" ou "porteur"
    organization: Optional[str] = None
    bio: Optional[str] = None
    is_mre: Optional[bool] = False
    country_residence: Optional[str] = None
    investment_capacity: Optional[str] = None
    project_title: Optional[str] = None
    project_region: Optional[str] = None
    project_sector: Optional[str] = None

class SwitchUserRequest(BaseModel):
    email: str

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "jti": secrets.token_hex(16)})
    return jwt.encode(to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)

def identity_profile(db, auth_id):
    profile_id = db.scalar(text("SELECT id FROM investmap.users WHERE auth_id = CAST(:uid AS uuid)"),
                           {"uid": auth_id})
    return db.get(User, profile_id) if profile_id else None


# Le mode démo local utilise un seul processus, sans serveur Auth.
_demo_revoked = {}


def active_session(db, token, identity):
    # Appelé uniquement après authentification du même jeton par /auth/v1/user.
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
        sid = str(UUID(claims["session_id"]))
    except (jwt.PyJWTError, ValueError, TypeError, KeyError, AttributeError):
        return False
    return identity.get("email_confirmed_at") and db.scalar(
        text("SELECT investmap.session_active(CAST(:uid AS uuid), CAST(:sid AS uuid))"),
        {"uid": identity["id"], "sid": sid},
    )


def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session non authentifiée. Veuillez vous connecter."
        )
    token = authorization[7:].strip()
    if settings.INVESTMAP_SUPABASE:
        result = supabase.request("GET", "/auth/v1/user", token=token)
        if not result.is_success:
            raise HTTPException(401, "Session Supabase expirée ou invalide.")
        if not active_session(db, token, result.json()):
            raise HTTPException(401, "Session révoquée ou adresse non confirmée.")
        profile = identity_profile(db, result.json()["id"])
        if not profile:
            raise HTTPException(401, "Profil InvestMap non associé.")
        return profile
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        user_id = payload.get("sub")
        if not user_id or payload.get("jti") in _demo_revoked:
            raise HTTPException(status_code=401, detail="Token invalide")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Session expirée ou invalide")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="Utilisateur introuvable")
    return user

def get_optional_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> Optional[User]:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return get_current_user(authorization, db)


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Privilèges administrateur requis pour cette action."
        )
    return current_user

def user_to_dict(user: User) -> dict:
    prefs = user.preferences
    return {
        "phone": prefs.phone if prefs else "",
        "contact_email": prefs.contact_email if prefs else user.email,
        "landing": prefs.landing if prefs else None,
        "avatar": ("data:image/jpeg;base64," + base64.b64encode(prefs.avatar).decode()
                   if prefs and prefs.avatar else None),
        "password_enabled": settings.INVESTMAP_SUPABASE,
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "investor_status": user.investor_status,
        "organization": user.organization,
        "bio": user.bio,
        "is_mre": user.is_mre
    }

def create_profile(request: RegisterRequest, db: Session, auth_id=None):
    import uuid
    from app.models.project import Project
    from app.models.version import ProjectVersion
    from app.models.authorization import InvestorAuthorization

    existing = db.query(User).filter(User.email == request.email.strip().lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Une adresse compte existe déjà avec cette adresse email."
        )

    user_role = "investisseur" if request.role == "investisseur" else "porteur"
    new_user_id = f"usr-{user_role[:3]}-{str(uuid.uuid4())[:8]}"

    # La validation automatique est réservée aux profils de démonstration.
    user = User(
        id=new_user_id,
        email=request.email.strip().lower(),
        full_name=request.full_name.strip(),
        role=user_role,
        investor_status=("pending" if auth_id else "validated") if user_role == "investisseur" else "none",
        organization=request.organization or (f"Diaspora MRE ({request.country_residence})" if request.is_mre else "Investisseur Indépendant"),
        bio=request.bio or f"Profil {user_role} inscrit sur InvestMap.",
        is_mre=bool(request.is_mre)
    )
    db.add(user)
    db.flush()

    if auth_id:
        db.execute(text("UPDATE investmap.users SET auth_id = CAST(:uid AS uuid) WHERE id = :id"),
                   {"uid": auth_id, "id": user.id})
    elif user_role == "investisseur":
        db.add(InvestorAuthorization(
            id=str(uuid.uuid4()),
            investor_id=user.id,
            project_id="proj-smartdrop-fes-001",
            status="granted",
            notes="Accréditation automatique à l'inscription"
        ))

    # Si porteur et qu'un titre de projet est fourni, créer le premier brouillon
    if user_role == "porteur" and request.project_title:
        p_id = str(uuid.uuid4())
        v_id = str(uuid.uuid4())
        new_project = Project(
            id=p_id,
            title=request.project_title.strip(),
            slug=f"{request.project_title.lower().replace(' ', '-')}-{p_id[:6]}",
            sector=request.project_sector or "AgriTech",
            region=request.project_region or "Fès-Meknès",
            city="Maroc",
            stage="Prototype / MVP",
            target_amount_dh=500000.0,
            status="draft",
            owner_id=user.id,
            current_version_id=v_id,
            image_url=None if auth_id else "/images/projects/smartdrop.jpg"
        )
        db.add(new_project)
        db.add(ProjectVersion(
            id=v_id,
            project_id=p_id,
            version_number=1,
            summary=f"Projet {request.project_title} en cours de constitution.",
            status="draft"
        ))

    db.commit()
    db.refresh(user)

    return user


class ConfirmationRequired(BaseModel):
    confirmation_required: bool = True


COOKIE_PATH = settings.API_V1_PREFIX + "/auth"


def secret_cookie(response, name, value, seconds):
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(name, value, max_age=seconds, path=COOKIE_PATH, httponly=True,
                        secure=settings.APP_URL.startswith("https://"), samesite="strict")


def cloud_session(db, data, response):
    identity = data["user"]
    if not identity.get("email_confirmed_at"):
        raise HTTPException(403, "Confirmez votre adresse e-mail avant de vous connecter.")
    profile = identity_profile(db, identity["id"])
    if not profile:
        # Metadata is user controlled. Only ordinary roles can be provisioned here.
        meta = identity.get("user_metadata") or {}
        fields = {k: meta[k] for k in RegisterRequest.model_fields
                  if k in meta and k not in ("email", "password")}
        fields.setdefault("full_name", identity["email"].split("@")[0])
        fields.setdefault("role", "investisseur")
        try:
            form = RegisterRequest(email=identity["email"], password="", **fields)
        except ValidationError:
            raise HTTPException(400, "Profil invalide.") from None
        profile = create_profile(form, db, identity["id"])
    secret_cookie(response, "im_refresh", data["refresh_token"], 30 * 86400)
    return TokenResponse(access_token=data["access_token"], user=user_to_dict(profile))


@router.post("/register", response_model=TokenResponse | ConfirmationRequired)
def register(request: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    if settings.INVESTMAP_SUPABASE:
        if request.role not in ("investisseur", "porteur") or len(request.password) < 6:
            raise HTTPException(400, "Profil ou mot de passe invalide.")
        result = supabase.request("POST", "/auth/v1/signup", params={"redirect_to": settings.APP_URL + "/"}, json={
            "email": request.email.strip().lower(), "password": request.password,
            "data": request.model_dump(exclude={"email", "password"}, exclude_none=True),
        })
        if not result.is_success:
            raise HTTPException(400, "Inscription impossible. Vérifiez vos informations ou réessayez plus tard.")
        data = result.json()
        if not data.get("access_token"):
            return ConfirmationRequired()
        return cloud_session(db, data, response)
    user = create_profile(request, db)
    token = create_access_token(data={"sub": user.id, "role": user.role, "email": user.email})
    return TokenResponse(access_token=token, user=user_to_dict(user))

@router.post("/login", response_model=TokenResponse)
def login(request: LoginRequest, response: Response, db: Session = Depends(get_db)):
    if settings.INVESTMAP_SUPABASE:
        if not request.password:
            raise HTTPException(401, "Mot de passe requis.")
        result = supabase.request("POST", "/auth/v1/token?grant_type=password", json={
            "email": request.email.strip().lower(), "password": request.password,
        })
        if not result.is_success:
            raise HTTPException(401, "Identifiants incorrects ou adresse e-mail non confirmée.")
        return cloud_session(db, result.json(), response)
    user = db.query(User).filter(User.email == request.email.strip().lower()).first()
    if not user:
        raise HTTPException(
            status_code=404, 
            detail="Identifiants incorrects. Aucun compte n'est associé à cette adresse email."
        )
    
    token = create_access_token(data={"sub": user.id, "role": user.role, "email": user.email})
    return TokenResponse(access_token=token, user=user_to_dict(user))

@router.post("/switch-demo-user", response_model=TokenResponse)
def switch_demo_user(request: SwitchUserRequest, db: Session = Depends(get_db)):
    if settings.INVESTMAP_SUPABASE:
        raise HTTPException(404, "Mode démonstration désactivé.")
    user = db.query(User).filter(User.email == request.email).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"Compte de démonstration '{request.email}' introuvable.")
    
    token = create_access_token(data={"sub": user.id, "role": user.role, "email": user.email})
    return TokenResponse(access_token=token, user=user_to_dict(user))

@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    cookie = request.cookies.get("im_refresh")
    if not settings.INVESTMAP_SUPABASE or not cookie:
        raise HTTPException(401, "Reconnectez-vous.")
    result = supabase.request("POST", "/auth/v1/token?grant_type=refresh_token",
                              json={"refresh_token": cookie})
    if not result.is_success:
        raise HTTPException(401 if result.status_code < 500 else 503, "Renouvellement impossible.")
    return cloud_session(db, result.json(), response)


@router.post("/logout")
def logout(response: Response, authorization: str = Header(), user: User = Depends(get_current_user)):
    token = authorization[7:].strip()
    if settings.INVESTMAP_SUPABASE:
        result = supabase.request("POST", "/auth/v1/logout?scope=local", token=token)
        if not result.is_success:
            raise HTTPException(503, "Déconnexion impossible. Réessayez.")
    else:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        now = datetime.now(timezone.utc).timestamp()
        for key, expiry in list(_demo_revoked.items()):
            if expiry <= now:
                _demo_revoked.pop(key, None)
        _demo_revoked[payload["jti"]] = payload["exp"]
    response.delete_cookie("im_refresh", path=COOKIE_PATH)
    return {"ok": True}


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ResetRequest(BaseModel):
    code: str = Field(min_length=1, max_length=512)
    password: str = Field(min_length=8, max_length=128)


@router.post("/recover")
def recover(form: RecoveryRequest, response: Response):
    if not settings.INVESTMAP_SUPABASE:
        raise HTTPException(404, "Indisponible en démonstration.")
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    result = supabase.request("POST", "/auth/v1/recover", params={"redirect_to": settings.APP_URL + "/"},
                              json={"email": form.email.strip().lower(), "code_challenge": challenge,
                                    "code_challenge_method": "s256"})
    if result.status_code >= 500 or result.status_code == 429:
        raise HTTPException(503, "Service temporairement indisponible. Réessayez plus tard.")
    secret_cookie(response, "im_verifier", verifier, 3600)
    return {"ok": True}


@router.post("/reset-password")
def reset_password(form: ResetRequest, request: Request, response: Response):
    verifier = request.cookies.get("im_verifier")
    invalid = HTTPException(400, "Lien expiré, déjà utilisé ou ouvert dans un autre navigateur.")
    if not settings.INVESTMAP_SUPABASE or not verifier:
        raise invalid
    result = supabase.request("POST", "/auth/v1/token?grant_type=pkce",
                              json={"auth_code": form.code, "code_verifier": verifier})
    if not result.is_success:
        raise invalid
    token = result.json()["access_token"]
    try:
        changed = supabase.request("PUT", "/auth/v1/user", token=token, json={"password": form.password})
        if not changed.is_success:
            raise HTTPException(400, "Mot de passe refusé. Demandez un nouveau lien.")
    finally:
        supabase.request("POST", "/auth/v1/logout?scope=local", token=token)
    response.delete_cookie("im_verifier", path=COOKIE_PATH)
    return {"ok": True}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return user_to_dict(current_user)

@router.get("/demo-profiles")
def get_demo_profiles(db: Session = Depends(get_db)):
    if settings.INVESTMAP_SUPABASE:
        return []
    users = db.query(User).all()
    return [user_to_dict(u) for u in users]
