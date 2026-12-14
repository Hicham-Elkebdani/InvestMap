from io import BytesIO
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.seed_data import seed_database
from app.routers import profile
from app.database import SessionLocal
from app.models.user import User
import httpx
import pytest


def test_account_scoped_to_self():
    seed_database(force_reset=True)
    client = TestClient(app)

    def login(name):
        return client.post("/api/auth/login", json={"email": name + "@investmap.ma"}).json()

    other = login("admin")["user"]
    headers = {"Authorization": "Bearer " + login("porteur")["access_token"]}
    data = dict(full_name="Profil test", phone="+212 000", contact_email="test@example.org",
                landing="reels", is_mre=True)
    for override in (dict(id=other["id"]), dict(role="admin"), dict(investor_status="validated")):
        assert client.put("/api/profile", json={**data, **override}, headers=headers).status_code == 422
    assert client.put("/api/profile", json=data, headers=headers).status_code == 200
    image = BytesIO()
    Image.new("RGB", (64, 64)).save(image, format="PNG")
    for file, status in [(b"invalid", 400), (image.getvalue(), 200)]:
        assert client.post("/api/profile/avatar", files={"file": ("a.png", file)}, headers=headers).status_code == status
    assert client.post("/api/auth/logout", headers=headers).status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    me = login("porteur")["user"]
    assert data.items() <= me.items()
    assert me["avatar"].startswith("data:image/jpeg;base64,")
    assert login("admin")["user"] == other


def test_change_password_checks_identity(monkeypatch):
    seed_database(force_reset=True)
    with SessionLocal() as db:
        user = db.query(User).filter_by(role="porteur").first()
        monkeypatch.setattr(profile.settings, "INVESTMAP_SUPABASE", True)
        monkeypatch.setattr(profile, "identity_profile", lambda db, uid: user)
        calls = []
        def request(method, path, **kw):
            calls.append(method)
            if kw.get("json", {}).get("password") == "wrong":
                return httpx.Response(400)
            return httpx.Response(200, json={"user": {"id": "confirmed"}, "access_token": "temporary"})
        monkeypatch.setattr(profile.supabase, "request", request)
        form = profile.Password(current="wrong", password="new-password")
        with pytest.raises(profile.HTTPException):
            profile.change_password(form, user, db)
        assert calls == ["POST"]
        form.current = "correct"
        assert profile.change_password(form, user, db)["ok"]
        assert calls[-3:] == ["POST", "PUT", "POST"]
