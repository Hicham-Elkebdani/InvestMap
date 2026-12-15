import json
from io import BytesIO

import httpx
import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas

from app.config import settings
from app.main import app
from app.services import groq
from app.services.agents.enrichment import MAX_EXCERPTS, context, enrich
from app.services.agents.extractor import extract
from app.services.agents.synthesis import synthesize
from app.services.seed_data import seed_database


def configure_groq(monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(settings, "GROQ_CHAT_MODEL", "configured-model")
    monkeypatch.setattr(settings, "DEMO_MODE", False)


@pytest.fixture
def live(monkeypatch):
    configure_groq(monkeypatch)


def test_upload_and_reopen_with_groq(monkeypatch):
    seed_database(force_reset=True)
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"email": "porteur@investmap.ma"}).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    project = client.post("/api/projects", headers=headers, json={
        "title": "Atlas", "region": "Oriental", "sector": "Logistique",
    }).raise_for_status().json()
    stream = BytesIO()
    pdf = Canvas(stream)
    pdf.drawString(40, 750, "Financement recherche : 900 000 DH")
    pdf.showPage()
    pdf.drawString(40, 750, "Nous livrons des colis.")
    pdf.save()

    requests = []

    def respond(request):
        requests.append(request)
        result = {
            "facts": {"activity": {"id": 2, "quote": "Nous livrons des colis.",
                                   "value": "livrons des colis", "uncertain": False}},
            "summary_keys": ["activity", "target_amount_dh", "activity", "forged"],
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(result)}}]})

    real_client = httpx.Client
    # Activer Groq après la connexion de démonstration.
    configure_groq(monkeypatch)
    monkeypatch.setattr(httpx, "Client", lambda **kw: real_client(transport=httpx.MockTransport(respond), **kw))
    upload = client.post("/api/documents/upload", headers=headers, data={"project_id": project["id"]},
                         files={"file": ("private.pdf", stream.getvalue(), "application/pdf")})
    upload.raise_for_status()
    progress = client.get("/api/documents/progress/" + project["id"], headers=headers).json()
    assert "Groq et règles locales" in progress["steps"][1]["result"]
    view = client.get("/api/projects/" + project["id"], headers=headers).raise_for_status().json()
    version = view["current_version"]
    fact = version["extracted_facts"]["activity"]
    assert fact["source_page"] == 2 and fact["document_id"] == upload.json()["document_id"]
    assert fact["quote"] == "Nous livrons des colis."
    assert version["synthesis"]["summary_keys"] == ["activity", "target_amount_dh"]
    assert "livrons des colis" in version["synthesis"]["summary"]
    assert view["target_amount_dh"] == 900000
    assert len(requests) == 1
    request = requests[0]
    assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["Authorization"] == "Bearer test-key"
    payload = json.loads(request.content)
    assert payload["model"] == "configured-model"
    data = json.loads(payload["messages"][1]["content"])
    assert data["excerpts"][1] == {"id": 2, "text": "Nous livrons des colis."}
    assert "private.pdf" not in str(data) and project["id"] not in str(data)


def test_evidence_and_local_values_are_protected(live, monkeypatch):
    sources = [("doc", "a.pdf", {"3": "Projet : Atlas\nBudget : 45 DH\nPhase pilote à confirmer"})]
    item = dict(id=1, quote="Projet : Atlas", value="Atlas", uncertain=False)
    proposals = {
        "name": dict(item, value="Projet"),
        "region": dict(item, id=True),
        "sector": dict(item, id=17),
        "market": dict(item, quote="Projet : Atlas Sud"),
        "activity": dict(item, value="livraison"),
        "revenue_dh": dict(item, quote="Budget : 45 DH", value="45"),
        "stage": dict(item, quote="Phase pilote à confirmer", value="pilote"),
        "unknown": item,
    }
    monkeypatch.setattr(groq, "chat_json", lambda *_: {
        "facts": proposals, "summary_keys": ["stage", {}, "unknown"]
    })
    facts, _ = enrich(extract(sources), sources)
    assert set(facts) == {"name", "stage"}
    assert facts["name"]["value"] == "Atlas"
    assert facts["stage"]["status"] == "uncertain"
    assert facts["stage"]["source_page"] == 3
    assert synthesize(facts)["summary_keys"] == ["name"]


@pytest.mark.parametrize("key,demo", [("", False), ("key", True)])
def test_offline_no_request(key, demo, monkeypatch):
    monkeypatch.setattr(settings, "GROQ_API_KEY", key)
    monkeypatch.setattr(settings, "DEMO_MODE", demo)
    monkeypatch.setattr(groq, "chat_json", lambda *_: pytest.fail("Unexpected call"))
    assert enrich({}, [("doc", "a.pdf", {"1": "content"})]) == ({}, "Règles locales")


@pytest.mark.parametrize("response", [httpx.ReadTimeout("secret"), ValueError("secret"), {"facts": []}])
def test_groq_failure_keeps_local_facts(live, monkeypatch, response):
    def fake(*args):
        if isinstance(response, Exception):
            raise response
        return response

    monkeypatch.setattr(groq, "chat_json", fake)
    sources = [("doc", "a.pdf", {"1": "Projet : Atlas"})]
    facts, mode = enrich(extract(sources), sources)
    assert facts["name"]["value"] == "Atlas"
    assert "règles locales" in mode and "secret" not in mode


def test_bounded_excerpts_include_multiple_documents():
    refs = context([("a", "a.pdf", {"1": "a" * 50000}), ("b", "b.pdf", {"5": {"text": "B"}})])
    assert len(refs) == MAX_EXCERPTS
    assert refs[2] == ("b", "b.pdf", 5, "B")
