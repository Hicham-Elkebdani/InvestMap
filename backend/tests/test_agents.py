from io import BytesIO
import shutil
import sys

import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table

from app.services.agents.reader import read_document
from app.services.pdf_processor import PDFProcessingPipeline


def mixed_pdf():
    stream = BytesIO()
    pdf = Canvas(stream)
    pdf.drawString(40, 780, "FINANCEMENT")
    table = Table([["Poste", "Montant"], ["Stock", "20 000 DH"]], colWidths=[150, 160])
    table.wrapOn(pdf, 400, 300)
    table.drawOn(pdf, 40, 650)
    pdf.showPage()
    image = Image.new("RGB", (1200, 200), "white")
    try:
        font = ImageFont.truetype("arial.ttf" if sys.platform == "win32" else "DejaVuSans.ttf", 75)
    except OSError:
        font = ImageFont.load_default(size=75)
    ImageDraw.Draw(image).text((40, 40), "TRANSPORT ATLAS", font=font, fill="black")
    pdf.drawInlineImage(image, 40, 450, width=480, height=80)
    pdf.showPage()
    pdf.showPage()
    pdf.save()
    return stream.getvalue()


@pytest.mark.skipif(sys.platform != "win32" and not shutil.which("tesseract"), reason="OCR local absent")
def test_mixed_pdf_real_ocr():
    pages = read_document(mixed_pdf())
    assert pages["1"]["sections"] == ["FINANCEMENT"]
    assert ["Stock", "20 000 DH"] in pages["1"]["tables"]
    assert pages["2"]["method"] == "ocr"
    assert "TRANSPORT ATLAS" in pages["2"]["text"].upper(), pages["2"]
    assert not pages["3"]["text"] and pages["3"]["warning"]


def test_unreadable_scan_keeps_page_number(monkeypatch):
    def fail(image):
        raise OSError("unavailable")
    monkeypatch.setattr("app.services.agents.reader.ocr", fail)
    pages = PDFProcessingPipeline.read_pages(mixed_pdf())
    assert list(pages) == ["1", "2", "3"]
    assert pages["2"]["warning"] and not pages["2"]["text"]


def test_page_numbers_survive_indexing(monkeypatch):
    from app.database import SessionLocal
    from app.models.document import Document
    from app.models.passage import Passage
    from app.services.seed_data import seed_database

    seed_database(force_reset=True)
    answers = iter(["TRANSPORT ATLAS", ""])
    monkeypatch.setattr("app.services.agents.reader.ocr", lambda image: next(answers))
    with SessionLocal() as db:
        doc = db.get(Document, "doc-smartdrop-bp-001")
        PDFProcessingPipeline(db).process_document(doc.id, doc.version_id, pages=read_document(mixed_pdf()))
        passages = db.query(Passage).filter_by(document_id=doc.id).order_by(Passage.page_number).all()
        assert [p.page_number for p in passages] == [1, 2]
        assert "Stock | 20 000 DH" in passages[0].content
        assert "TRANSPORT ATLAS" in passages[1].content


def logistics():
    return [("doc-a", "Transport.pdf", {"2": """Projet : Atlas Fret
Activité : Transport frigorifique
Secteur : Logistique
Région : Oriental
Équipe : Samira et Ali
Stade : Pilote
Modèle économique : Abonnement
Chiffre d’affaires : 200 000 DH. Financement demandé : 900 000 DH.
Prévisions : 450 000 DH en 2028"""})]


def test_logistics_proof_and_financial_context():
    from app.services.agents.extractor import extract
    sources = logistics()
    facts = extract(sources)
    assert len(facts) == 10
    assert facts["revenue_dh"]["value"] == 200000
    assert facts["target_amount_dh"]["value"] == 900000
    assert "450 000" in facts["forecast"]["value"]
    for fact in facts.values():
        assert fact["status"] == "sourced"
        assert fact["document_id"] == "doc-a" and fact["source_page"] == 2
        assert fact["quote"] in sources[0][2]["2"]


def test_amount_without_label_is_not_a_funding_request():
    from app.services.agents.extractor import extract
    assert not extract([("a", "a.pdf", {"1": "200 000 DH"})])
    facts = extract([("a", "a.pdf", {"1": "Financement recherché | environ 1,5 MDH"})])
    assert facts["target_amount_dh"]["value"] == 1500000
    assert facts["target_amount_dh"]["status"] == "uncertain"


def test_logistics_summary_only_uses_sourced_numbers():
    import re
    from app.services.agents.extractor import extract
    from app.services.agents.synthesis import synthesize
    facts = extract(logistics())
    result = synthesize(facts)
    text = result["summary"] + result["detailed_description"]
    assert "SmartDrop" not in text and "eau" not in text and "40%" not in text
    assert "900 000 DH" in result["summary"]
    assert result["sections"]["Concurrence"] == {"text": "À compléter", "keys": []}
    assert set(re.findall(r"\d+", text)) <= set(re.findall(r"\d+", logistics()[0][2]["2"]))
    assert "target_amount_dh" in result["summary_keys"]
    facts["target_amount_dh"]["status"] = "uncertain"
    assert "900 000" not in synthesize(facts)["summary"]


def test_suggestions_preserve_manual_corrections():
    from types import SimpleNamespace
    from app.services.agents.extractor import extract
    from app.services.agents.synthesis import synthesize, update_suggestions
    version = SimpleNamespace(summary="Texte du porteur", detailed_description="", team_description="")
    facts = extract(logistics())
    update_suggestions(version, {}, synthesize(facts))
    assert version.summary == "Texte du porteur" and "900 000" in version.detailed_description
    update_suggestions(version, facts, synthesize({}))
    assert "900 000" not in version.detailed_description


def test_conflict_cites_both_documents_and_explains_score():
    from app.services.agents.control import audit, completeness
    from app.services.agents.extractor import extract
    from app.services.agents.synthesis import synthesize
    docs = logistics() + [("b", "Annexe.pdf", {"4": "Financement demandé : 750 000 DH"})]
    facts = extract(docs)
    issues = audit(facts, docs)
    conflict = next(i for i in issues if i["issue"] == "conflict")
    assert conflict["field"] == "target_amount_dh"
    for ref in ("Transport.pdf, p. 2", "Annexe.pdf, p. 4", "900 000", "750 000"):
        assert ref in conflict["question"]
    assert completeness(facts) == {"sourced": 9, "total": 15, "percent": 60}
    assert "target_amount_dh" not in synthesize(facts)["summary_keys"]


def test_invalid_numbers_and_calculations():
    from app.services.agents.control import audit
    from app.services.agents.extractor import extract
    docs = logistics() + [("b", "Budget.pdf", {"1": """Stock | 20 000 DH
Matériel | 30 000 DH
Total | 80 000 DH
Utilisation des fonds : 40 % stock et 50 % production"""})]
    facts = extract(docs)
    facts["target_amount_dh"]["value"] = 123456
    issues = audit(facts, docs)
    assert any(i["issue"] == "unsupported" and i["field"] == "target_amount_dh" for i in issues)
    errors = [i["question"] for i in issues if i["issue"] == "calculation"]
    assert len(errors) == 2 and "50000" in errors[0] and "90 %" in errors[1]
    assert facts["funds"]["status"] == "uncertain"


def test_temporary_failure_retries_only_failed_step(monkeypatch):
    from app.services.agents.orchestrator import ProcessingRun
    run = ProcessingRun()
    calls = []

    def flaky():
        calls.append("attempt")
        if len(calls) == 1:
            raise TimeoutError()
        return "ok"

    run.step("Lecture", lambda: 1, str)
    assert run.step("Extraction", flaky, str) == "ok"
    assert [s["attempts"] for s in run.state["steps"]] == [1, 2]
    assert run.state["steps"][1]["errors"] == ["TimeoutError"]


def test_pipeline_rollback_resume_permissions_and_no_publication(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services import pdf_processor
    from app.services.seed_data import seed_database
    from app.database import SessionLocal
    from app.models.document import Document
    from app.models.passage import Passage

    seed_database(force_reset=True)
    client = TestClient(app)

    def login(role):
        token = client.post("/api/auth/login", json={"email": role + "@investmap.ma"}).json()["access_token"]
        return {"Authorization": "Bearer " + token}

    owner, investor = login("porteur"), login("investisseur")
    project_id = client.post("/api/projects", headers=owner, json={
        "title": "Transport", "region": "Oriental", "sector": "Logistique"
    }).json()["id"]
    endpoint = "/api/documents/progress/" + project_id
    assert client.get(endpoint, headers=investor).status_code == 403
    assert client.get(endpoint, headers=owner).json()["status"] == "idle"
    stream = BytesIO()
    pdf = Canvas(stream)
    pdf.drawString(40, 700, "Financement recherche : 900 000 DH")
    pdf.save()

    def send():
        return client.post("/api/documents/upload", headers=owner, data={"project_id": project_id},
                           files={"file": ("projet.pdf", stream.getvalue(), "application/pdf")})

    real = pdf_processor.extract
    calls = []

    def flaky(data):
        live = client.get(endpoint, headers=owner).raise_for_status().json()
        assert live["status"] == "running"
        assert live["steps"][-1]["name"] == "Extraction"
        calls.append(1)
        if len(calls) < 5:
            raise TimeoutError("données internes")
        return real(data)

    monkeypatch.setattr(pdf_processor, "extract", flaky)
    assert send().status_code == 503 and len(calls) == 3
    failed = client.get(endpoint, headers=owner).json()
    assert failed["status"] == "failed" and "internes" not in str(failed)
    assert failed["steps"][-1]["attempts"] == 3
    with SessionLocal() as db:
        assert db.query(Document).filter_by(project_id=project_id).count() == 0
        assert db.query(Passage).filter_by(project_id=project_id).count() == 0
    doc_id = send().raise_for_status().json()["document_id"]
    result = client.get(endpoint, headers=owner).json()
    assert result["status"] == "completed"
    assert [s["attempts"] for s in result["steps"]] == [1, 2, 1, 1]
    client.post(f"/api/documents/{doc_id}/reprocess", headers=owner).raise_for_status()
    with SessionLocal() as db:
        assert db.query(Document).filter_by(project_id=project_id).count() == 1
        assert db.query(Passage).filter_by(project_id=project_id).count() == 1
    path = "/api/projects/" + project_id
    assert client.get(path).status_code == 403
    view = client.get(path, headers=owner).json()
    assert view["status"] == "draft" and view["target_amount_dh"] == 900000
    assert view["current_version"]["synthesis"]["summary_keys"] == ["target_amount_dh"]


def test_reprocess_published_file_in_private_draft():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.seed_data import seed_database
    seed_database(force_reset=True)
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"email": "porteur@investmap.ma"}).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    path = "/api/projects/proj-smartdrop-fes-001"
    original = client.get(path).json()
    client.post("/api/documents/doc-smartdrop-bp-001/reprocess?prepare_draft=true",
                headers=headers).raise_for_status()
    updated = client.get(path, headers=headers).json()
    assert updated["current_version"]["status"] == "draft"
    assert updated["current_version"]["id"] != original["current_version"]["id"]
    assert updated["current_version"]["extracted_facts"]["target_amount_dh"]["value"] == 800000
    assert updated["processing"]["status"] == "completed"
    assert client.get(path).json() == original
