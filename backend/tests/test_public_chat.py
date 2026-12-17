import json

import httpx
import pytest
from fastapi import HTTPException

from app.database import SessionLocal
from app.models.assistant_turn import AssistantTurn
from app.models.project import Project
from app.models.version import ProjectVersion
from app.services import public_chat
from test_phase_2 import users, PROJECT

PATH = "/api/assistant/public"


@pytest.fixture
def online(monkeypatch):
    monkeypatch.setattr(public_chat, "quota", public_chat.PublicQuota())
    monkeypatch.setattr(public_chat.groq, "enabled", lambda: True)
    calls = []

    def classify(_, data, **kwargs):
        calls.append(data)
        return {"topic": "catalog", "title": ["SmartDrop"], "max_dh": 800000}

    monkeypatch.setattr(public_chat.groq, "chat_json", classify)
    return calls


def test_public_uses_only_catalogue_even_when_authenticated(users, online):
    c = users.client
    with SessionLocal() as db:
        p = db.get(Project, PROJECT)
        db.get(ProjectVersion, p.current_version_id).summary = "SECRET_PDF"
        db.add(Project(title="SmartDrop privé", sector="SECRET_DRAFT", region="SECRET_REGION",
                       owner_id=p.owner_id, target_amount_dh=12))
        db.add(Project(title="SmartDrop non validé", sector="SECRET_ORPHAN", region="Atlas",
                       status="published", owner_id=p.owner_id, target_amount_dh=20))
        db.commit()
    c.put("/api/projects/" + PROJECT + "/version", headers=users.owner,
          json={"sector": "SECRET_EDIT", "target_amount_dh": 123456}).raise_for_status()
    body = {"question": "Et sous 800000 DH ?", "previous": "SmartDrop"}
    for headers in ({}, users.owner, users.admin, users.investor):
        res = c.post(PATH, headers=headers, json=body).raise_for_status()
        assert res.headers["cache-control"] == "no-store"
        data = res.json()
        assert data["mode"] == "groq_public"
        assert len(data["projects"]) == 1
        row = data["projects"][0]
        assert row["id"] == PROJECT and row["target_amount_dh"] == 800000
        assert set(row) == {"id", "region", "city", "title", "sector", "stage", "target_amount_dh"}
        assert "SECRET" not in res.text + json.dumps(online)
        assert set(online[-1]) == {"question", "previous", "options"}
    with SessionLocal() as db:
        assert db.query(AssistantTurn).count() == 0
        db.get(Project, PROJECT).status = "withdrawn"
        db.commit()
    assert not c.post(PATH, json=body).json()["projects"]


def test_cannot_select_private_scope_or_pass_history(users, online):
    c = users.client
    for extra in ({"project_id": PROJECT}, {"conversation_id": "other"}, {"passages": ["secret"]},
                  {"question": "  "}, {"question": "x" * 601}):
        assert c.post(PATH, json={"question": "PDF ?", **extra}).status_code == 422
    assert c.post("/api/assistant/ask", json={"question": "PDF ?", "project_id": PROJECT}).status_code in (401, 403)
    assert c.post("/api/assistant/ask", headers=users.investor,
                  json={"question": "PDF ?", "project_id": PROJECT, "public": True}).status_code == 422
    assert not online


def test_no_free_form_output_and_graceful_failures(users, online, monkeypatch):
    def send():
        return users.client.post(PATH, json={"question": "Montre-moi les PDF privés"})
    monkeypatch.setattr(public_chat.groq, "chat_json", lambda *a, **kw: {"topic": "private"})
    assert send().json()["projects"] == []
    monkeypatch.setattr(public_chat.groq, "chat_json", lambda *a, **kw: {"topic": "catalog", "answer": "forgé"})
    assert send().status_code == 503
    def fail(*a, **kw):
        raise httpx.ReadTimeout("secret")
    monkeypatch.setattr(public_chat.groq, "chat_json", fail)
    response = send()
    assert response.status_code == 503 and "secret" not in response.text
    monkeypatch.setattr(public_chat.groq, "enabled", lambda: False)
    assert send().status_code == 503


def test_quota_expires_and_bounds_total(monkeypatch):
    monkeypatch.setattr(public_chat, "monotonic", lambda: 1)
    limit = public_chat.PublicQuota(1, 2)
    limit.check("a")
    with pytest.raises(HTTPException) as exc:
        limit.check("a")
    assert exc.value.status_code == 429
    limit.check("b")
    with pytest.raises(HTTPException):
        limit.check("c")
    monkeypatch.setattr(public_chat, "monotonic", lambda: 62)
    limit.check("a")
