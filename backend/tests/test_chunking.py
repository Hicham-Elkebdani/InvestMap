import json
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models.document import Document
from app.models.passage import Passage
from app.models.version import ProjectVersion
from app.services.chunking import chunks, index_document
from app.services.pdf_processor import PDFProcessingPipeline
from app.services import seed_data  # register model relationships


def test_table_across_pages_and_sections():
    pages = {"2": "Stock | 100 DH\n\nÉQUIPE\nDeux fondateurs.\nUne assistante.",
             "1": "BUDGET\nPoste | Montant\nTransport | 75 DH"}
    first, second, third, fourth = list(chunks(pages))
    assert first.page == 1 and second.page == 2
    assert first.header_page == second.header_page == 1
    assert second.text == "Poste | Montant\nStock | 100 DH"
    assert second.section == "BUDGET" and third.section == fourth.section == "ÉQUIPE"
    assert all(len(c.text) <= 600 for c in chunks({"1": "a" * 2000}))


def test_deterministic_reindex_preserves_manual_amount():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        version = ProjectVersion(id="v", project_id="p", version_number=1, target_amount_dh=775000,
                                 manual_fields='["target_amount_dh"]')
        doc = Document(id="d", project_id="p", version_id="v", file_path="", file_name="budget.pdf",
                       file_size_bytes=8, processing_status="completed")
        db.add_all([version, doc])
        db.flush()
        for text in ("Transport", "Financement demandé : 950 000 DH."):
            pages = {"1": text}
            doc.extracted_text_by_page = json.dumps(pages)
            expected = [p.id for p in index_document(db, doc, pages)]
            assert [p.id for p in index_document(db, doc, pages)] == expected
            assert db.query(Passage).count() == 1
            PDFProcessingPipeline(db).prepare_version(version)
            assert version.target_amount_dh == 775000
