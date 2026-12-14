import httpx
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.routers import auth
from app.services.seed_data import seed_database
from app.models.user import User


@pytest.fixture
def provider(monkeypatch):
    seed_database(force_reset=True)
    monkeypatch.setattr(auth.settings, "INVESTMAP_SUPABASE", True)
    profile = lambda db, uid: db.query(User).filter_by(email="porteur@investmap.ma").one()
    monkeypatch.setattr(auth, "identity_profile", profile)
    return TestClient(app)


def test_refresh_and_revocation(provider, monkeypatch):
    identity = {"id": "a", "email_confirmed_at": "today"}
    active = True

    def request(method, path, **kw):
        nonlocal active
        if path.endswith("user"):
            return httpx.Response(401 if kw["token"] == "expired" else 200, json=identity)
        if "logout" in path:
            active = False
            return httpx.Response(204)
        if "grant_type=refresh_token" in path:
            assert kw["json"] == {"refresh_token": "private"}
        return httpx.Response(200, json=dict(user=identity, access_token="valid", refresh_token="private"))

    monkeypatch.setattr(auth.supabase, "request", request)
    monkeypatch.setattr(auth, "active_session", lambda *args: active)
    data = {"email": "test@example.org", "password": "test-password"}
    login = provider.post("/api/auth/login", json=data)
    assert "private" not in login.text and "HttpOnly" in login.headers["set-cookie"]
    headers = {"Authorization": "Bearer valid"}
    assert provider.get("/api/auth/me", headers=headers).json() == login.json()["user"]
    assert provider.get("/api/auth/me", headers={"Authorization": "Bearer expired"}).status_code == 401
    assert provider.post("/api/auth/refresh").status_code == 200
    assert provider.post("/api/auth/logout", headers=headers).status_code == 200
    assert provider.get("/api/auth/me", headers=headers).status_code == 401
    assert provider.post("/api/auth/refresh").status_code == 401
    identity.clear()
    assert provider.post("/api/auth/login", json=data).status_code == 403


def test_recovery_code_single_use(provider, monkeypatch):
    used = False

    def request(method, path, **kw):
        nonlocal used
        if path.endswith("recover"):
            assert kw["json"]["code_challenge_method"] == "s256"
        if "pkce" in path:
            if used or kw["json"]["auth_code"] != "good":
                return httpx.Response(400)
            used = True
            return httpx.Response(200, json={"access_token": "recovery"})
        return httpx.Response(200)

    monkeypatch.setattr(auth.supabase, "request", request)
    provider.post("/api/auth/recover", json={"email": "name@example.test"})
    def reset(code):
        return provider.post("/api/auth/reset-password", json={"password": "abcdefgh", "code": code})
    assert reset("expired").status_code == 400
    assert reset("good").status_code == 200
    assert reset("good").status_code == 400
