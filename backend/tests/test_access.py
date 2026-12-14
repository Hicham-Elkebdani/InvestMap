import time
import jwt
from fastapi.testclient import TestClient
from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.user import User
from app.models.project import Project
from app.services.seed_data import seed_database


def test_request_grant_revoke_and_expire(monkeypatch):
    seed_database(force_reset=True)
    client = TestClient(app)
    project = "proj-smartdrop-fes-001"
    path = "/api/projects/" + project
    access = path + "/access"
    doc = "/api/documents/doc-smartdrop-bp-001"
    link = doc + "/signed-link"
    grants = "/api/admin/authorizations"
    signup = client.post("/api/auth/register", json={
        "full_name": "Test", "role": "investisseur", "email": "test@example.test", "password": "example"
    }).json()
    me = signup["user"]["id"]
    investor = {"Authorization": "Bearer " + signup["access_token"]}
    admin = {"Authorization": "Bearer " + client.post("/api/auth/login", json={
        "email": "admin@investmap.ma"
    }).json()["access_token"]}

    def decide(action):
        return client.post(grants, headers=admin, json={
            "project_id": project, "investor_id": me, "action": action
        })

    def ask():
        return client.post("/api/assistant/ask", headers=investor,
                           json={"project_id": project, "question": "Bonjour"})

    assert client.post(access, headers=investor).status_code == 403
    with SessionLocal() as db:
        db.get(User, me).investor_status = "validated"
        db.commit()
    assert client.get(link, headers=investor).status_code == 403
    assert ask().status_code == 403
    assert decide("grant").status_code == 404
    assert client.post(access, headers=investor).status_code == 201
    assert client.post(access, headers=investor).status_code == 409
    assert client.get(grants, headers=investor).status_code == 403
    assert any(r["investor_id"] == me for r in client.get(grants, headers=admin).json())
    assert client.get(link, headers=investor).status_code == 403
    assert decide("grant").json()["status"] == "granted"
    assert client.get(path, headers=investor).json()["is_authorized"]
    assert ask().status_code == 200
    response = client.get(link, headers=investor)
    assert "no-store" in response.headers["Cache-Control"]
    signed = response.json()
    assert signed["expires_in_seconds"] == 120
    url = signed["download_url"]
    assert client.get(url).status_code == 200
    payload = jwt.decode(url.split("token=")[1], settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    assert 110 <= payload["exp"] - time.time() <= 120
    with monkeypatch.context() as patch:
        from datetime import datetime, timezone
        class Clock:
            @classmethod
            def now(cls, tz):
                return datetime.fromtimestamp(payload["exp"], timezone.utc)
        patch.setattr(jwt.api_jwt, "datetime", Clock)
        assert client.get(url).status_code == 403
    with SessionLocal() as db:
        db.get(Project, project).status = "withdrawn"
        db.commit()
        assert ask().status_code == 403
        assert client.get(link, headers=investor).status_code == 403
        db.get(Project, project).status = "published"
        db.commit()
    assert decide("revoke").json()["status"] == "revoked"
    assert client.get(url).status_code == 403
    assert client.get(doc + "/download", headers=investor).status_code == 403
    assert client.get(link, headers=investor).status_code == 403
    assert ask().status_code == 403
    assert client.post(access, headers=investor).status_code == 201
    assert ask().status_code == 403
