from types import SimpleNamespace

import pytest

from app.services import embeddings
from app.services.semantic import semantic_scores
from app.services.vector_search import tokens
from app.models.document import Document
from app.models.passage import Passage
from app.services import seed_data
from app.database import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from reindex_rag import backfill


def test_versioned_vectors_and_fallback(monkeypatch):
    row = SimpleNamespace(content="texte", section_title="", embedding_json="[1,2]")
    assert embeddings.read_vector(row) is None
    monkeypatch.setattr(embeddings, "encode", lambda texts: [[1] + [0] * 383])
    assert embeddings.embed_rows([row]) == 1
    assert embeddings.embed_rows([row]) == 0
    monkeypatch.setattr(embeddings, "MODEL_ID", "different")
    assert embeddings.read_vector(row) is None
    monkeypatch.setattr(embeddings, "encode", lambda texts: [])
    assert embeddings.embed_rows([row]) == 0


@pytest.mark.skipif(not embeddings.PYTHON.exists() or not embeddings.MODEL_DIR.exists(),
                    reason="MiniLM local facultatif")
def test_paraphrase_without_common_keywords():
    query = "Qui dirige l’entreprise ?"
    answer = "La société est administrée par Salma."
    assert not set(tokens(query)) & set(tokens(answer))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Document(id="d", project_id="p", version_id="v", file_name="test.pdf", file_path="",
                        file_size_bytes=1, processing_status="completed"))
        for i, content in enumerate([answer, "Le projet recherche 500 000 DH pour financer la fabrication."]):
            db.add(Passage(id=str(i), project_id="p", version_id="v", document_id="d",
                           page_number=1, content=content))
        db.commit()
        assert backfill(db) == 2
        assert backfill(db) == 0
        assert list(semantic_scores(db, "p", "v", query, 2)) == ["0"]
