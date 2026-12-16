"""Tests isolés du RAG, sans réseau ni modification de la base locale."""
import json

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base
from app.models.authorization import InvestorAuthorization
from app.models.document import Document
from app.models.passage import Passage
from app.models.project import Project
from app.models.user import User
from app.models.version import ProjectVersion
from app.services import seed_data  # noqa: F401 - enregistre tous les modèles
from app.services.ai_assistant import ai_assistant_service
from app.services.vector_search import vector_search_service


@pytest.fixture
def dossier(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "")
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = User(id="owner", email="owner@example.test", full_name="Owner", role="porteur")
        investor = User(id="investor", email="investor@example.test", full_name="Investor", role="investisseur", investor_status="validated")
        project = Project(id="project", title="Projet A", sector="AgriTech", region="Fès-Meknès", owner_id="owner", current_version_id="v2", status="published")
        published = ProjectVersion(id="v1", project_id="project", version_number=1, status="published")
        draft = ProjectVersion(id="v2", project_id="project", version_number=2, status="draft")
        source = Document(id="doc1", project_id="project", version_id="v1", file_name="dossier.pdf", file_path="unused", file_size_bytes=1, processing_status="completed")
        unpublished = Document(id="doc2", project_id="project", version_id="v2", file_name="secret.pdf", file_path="unused", file_size_bytes=1, processing_status="completed")
        db.add_all([owner, investor, project, published, draft, source, unpublished])
        db.flush()
        db.add_all([
            Passage(id="p1", project_id="project", version_id="v1", document_id="doc1", page_number=3, content="Le projet recherche 500 000 DH pour financer la fabrication."),
            Passage(id="p2", project_id="project", version_id="v2", document_id="doc2", page_number=1, content="Le projet recherche 9 000 000 DH."),
            InvestorAuthorization(id="auth", investor_id="investor", project_id="project", status="granted"),
        ])
        db.commit()
        yield db, investor
    engine.dispose()


def test_retrieval_uses_only_published_version(dossier):
    db, investor = dossier
    response = ai_assistant_service.answer_question(db, investor, "project", "Quel montant recherche le projet ?")
    assert "500 000" in response["answer"]
    assert "9 000 000" not in response["answer"]
    assert response["citations"][0]["page_number"] == 3


def test_absent_and_revoked_access(dossier):
    db, investor = dossier
    response = ai_assistant_service.answer_question(db, investor, "project", "Quels brevets au Japon ?")
    assert response["is_found_in_dossier"] is False
    assert response["mode"] == "no_evidence"
    assert response["citations"] == []
    db.query(InvestorAuthorization).filter_by(investor_id="investor").first().status = "revoked"
    db.commit()
    with pytest.raises(HTTPException) as error:
        ai_assistant_service.answer_question(db, investor, "project", "Quel montant ?")
    assert error.value.status_code == 403


def test_greeting_is_not_reported_as_missing_information(dossier):
    db, investor = dossier
    response = ai_assistant_service.answer_question(db, investor, "project", "hi!")
    assert response["mode"] == "conversation"
    assert response["is_found_in_dossier"] is None
    assert response["citations"] == []
    assert "Bonjour" in response["answer"]


def test_live_answer_rejects_forged_source(monkeypatch):
    passages = [{"passage_id": "valid", "document_id": "doc", "document_name": "dossier.pdf", "page_number": 3, "content": "Montant : 500 000 DH"}]
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    requests = []
    answer_payload = {"answer": "Montant : 9 millions", "found": True, "passage_ids": ["forged"]}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"choices": [{"message": {"content": json.dumps(answer_payload)}}]}

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, *args, **kwargs):
            requests.append((args, kwargs))
            return FakeResponse()

    monkeypatch.setattr("app.services.ai_assistant.httpx.Client", FakeClient)
    response = ai_assistant_service._call_groq("Quel montant ?", passages, "Projet A")
    assert response["is_found_in_dossier"] is False
    assert response["citations"] == []
    assert requests[0][0][0] == "https://api.groq.com/openai/v1/chat/completions"
    assert requests[0][1]["headers"]["Authorization"] == "Bearer test-key"
    assert requests[0][1]["json"]["model"] == settings.GROQ_CHAT_MODEL
    answer_payload.update(answer="Le montant est de 500 000 DH.", passage_ids=["valid"])
    accepted = ai_assistant_service._call_groq("Quel montant ?", passages, "Projet A")
    assert accepted["is_found_in_dossier"] is True
    assert accepted["citations"][0]["page_number"] == 3
    assert accepted["mode"] == "groq_live"


def test_local_retrieval_needs_no_embedding_key(dossier, monkeypatch):
    db, _ = dossier
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    first = vector_search_service.search_passages(db, "project", "v1", "Quel capital est prévu ?")
    second = vector_search_service.search_passages(db, "project", "v1", "Quel capital est prévu ?")
    assert first[0]["passage_id"] == second[0]["passage_id"] == "p1"
    assert db.get(Passage, "p1").embedding_json is None
    assert db.get(Passage, "p2").embedding_json is None


def test_no_source_never_claims_live_groq(dossier, monkeypatch):
    db, investor = dossier
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr("app.services.groq.chat_json", lambda *_: pytest.fail("Unexpected call"))
    response = ai_assistant_service.answer_question(db, investor, "project", "Quels brevets au Japon ?")
    assert response["mode"] == "no_evidence"
