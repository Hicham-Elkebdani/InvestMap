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
