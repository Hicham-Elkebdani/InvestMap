import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.models.authorization import InvestorAuthorization
from app.models.document import Document
from app.models.passage import Passage
from app.models.user import User
from app.models.version import ProjectVersion
from app.services import conversations
from app.services.seed_data import seed_database
from test_rag import dossier


def test_follow_up_retrieves_new_evidence_in_selected_conversation(dossier):
    db, user = dossier
    for year, value in [(2025, 450), (2026, 680)]:
        db.add(Passage(project_id="project", document_id="doc1", version_id="v1",
                       page_number=year - 2020, content=f"Chiffre d’affaires {year} : {value} DH."))
    db.commit()
    ask = conversations.ask
    cid = ask(db, user, "project", "Quel chiffre d’affaires en 2025 ?")["conversation_id"]
    other = ask(db, user, "project", "Quel montant recherche le projet ?")
    assert cid != other["conversation_id"]
    response = ask(db, user, "project", "Et en 2026 ?", cid)
    assert "680 DH" in response["answer"]
    history = conversations.history(db, user, "project", cid)
    assert len(history) == 2 and "450 DH" in history[0]["response"]["answer"]
    assert history[1]["response"]["citations"][0]["page_number"] == 6
    assert len(conversations.conversations(db, user, "project")) == 2


@pytest.mark.parametrize("change", ["revoked", "version", "document", "user", "project"])
def test_history_and_continuation_require_current_access(dossier, change):
    db, user = dossier
    project = "project"
    cid = conversations.ask(db, user, project, "Quel montant ?")["conversation_id"]
    if change == "revoked":
        db.get(InvestorAuthorization, "auth").status = "revoked"
    elif change == "version":
        db.get(ProjectVersion, "v2").status = "published"
    elif change == "document":
        db.get(Document, "doc1").processing_status = "removed"
    elif change == "user":
        user = User(id="another", email="another@example.test", full_name="Another", role="investisseur",
                    investor_status="validated")
        db.add_all([user, InvestorAuthorization(investor_id="another", project_id=project, status="granted")])
    else:
        project = "elsewhere"
    db.commit()
    for action in (lambda: conversations.history(db, user, project, cid),
                   lambda: conversations.ask(db, user, project, "Et ensuite ?", cid)):
        with pytest.raises(HTTPException) as error:
            action()
        assert error.value.status_code in (403, 404)


def test_authenticated_api_history():
    seed_database(force_reset=True)
    c = TestClient(app)
    project = "proj-smartdrop-fes-001"
    path = "/api/assistant/conversations/" + project
    token = c.post("/api/auth/switch-demo-user", json={"email": "investisseur@investmap.ma"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    res = c.post("/api/assistant/ask", headers=headers,
                 json={"project_id": project, "question": "Quel montant ?"}).raise_for_status()
    cid = res.json()["conversation_id"]
    assert c.get(path, headers=headers).json()[0]["id"] == cid
    history = c.get(path + "/" + cid, headers=headers)
    assert history.headers["Cache-Control"] == "no-store"
    assert history.json()[0]["response"]["citations"] == res.json()["citations"]
    assert c.get(path + "/" + cid).status_code in (401, 403)
