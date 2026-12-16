import json

from app.database import SessionLocal
from app.models.audit_log import AuditLog
from app.models.authorization import InvestorAuthorization
from app.models.project import Project
from app.models.user import User
from test_phase_2 import PROJECT, users

PATH = "/api/workspace/dashboard"


def test_owner_and_admin_metrics(users):
    c = users.client
    assert c.get(PATH).status_code in (401, 403)
    before = c.get(PATH, headers=users.owner).raise_for_status().json()
    for headers in ({}, users.owner, users.investor, users.admin):
        c.get("/api/projects/" + PROJECT, headers=headers).raise_for_status()
    owner = c.get(PATH, headers=users.owner).json()
    assert owner["metrics"]["Consultations publiques"] == before["metrics"]["Consultations publiques"] + 2
    assert owner["metrics"]["Demandes reçues"] == 1
    p = next(item for item in owner["projects"] if item["id"] == PROJECT)
    assert p["published"] and p["requests"] == 1
    assert len(p["missing"]) == p["coverage"]["total"] - p["coverage"]["sourced"]
    with SessionLocal() as db:
        count = db.query(User).count()
        assert {x["id"] for x in owner["projects"]} <= {
            p.id for p in db.query(Project).filter_by(owner_id=db.get(Project, PROJECT).owner_id)}
        for status in ("completed", "failed"):
            db.add(AuditLog(entity_type="processing", entity_id=PROJECT, action="pipeline_" + status,
                            details_json=json.dumps({"steps": [{"name": "Lecture", "status": status}]})))
        db.commit()
    admin = c.get(PATH, headers=users.admin).raise_for_status().json()
    assert admin["metrics"]["Comptes"] == count
    assert admin["metrics"]["Traitements terminés"] == 2 and admin["metrics"]["Dont échecs"] == 1
    assert admin["errors"][0]["stage"] == "Lecture"
    assert "errors" not in owner and "projects" not in admin


def test_investor_overview_obeys_revocation(users):
    c = users.client
    for kind in ("favorite", "comparison"):
        c.put("/api/workspace/selections/" + kind + "/" + PROJECT, headers=users.investor).raise_for_status()
    cid = c.post("/api/assistant/ask", headers=users.investor,
                 json={"project_id": PROJECT, "question": "Quel montant ?"}).json()["conversation_id"]
    data = c.get(PATH, headers=users.investor).raise_for_status().json()
    assert data["conversations"][0]["id"] == cid
    assert all(value == 1 for value in data["metrics"].values())
    assert "projects" not in data and "errors" not in data
    with SessionLocal() as db:
        db.query(InvestorAuthorization).filter_by(project_id=PROJECT).update({"status": "revoked"})
        db.commit()
    assert not c.get(PATH, headers=users.investor).json()["conversations"]
