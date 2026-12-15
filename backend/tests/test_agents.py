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
