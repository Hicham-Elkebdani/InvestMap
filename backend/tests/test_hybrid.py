from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models.document import Document
from app.models.passage import Passage
from app.services import embeddings, seed_data, vector_search
from app.services.vector_search import vector_search_service


def test_fusion_and_scope(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        for pid, project, version, status, value in [
            ("a", "p", "v", "completed", "Financement : 500 000 DH"),
            ("b", "other", "other-v", "completed", "Financement : 9 millions"),
            ("c", "p", "draft", "completed", "Financement : 7 millions"),
            ("d", "p", "v", "removed", "Financement : 6 millions"),
            ("e", "p", "v", "completed", "La société souhaite réunir les fonds."),
        ]:
            db.add(Document(id=pid, project_id=project, version_id=version, processing_status=status,
                            file_path="", file_name="financement.pdf", file_size_bytes=1))
            row = Passage(id=pid, project_id=project, version_id=version, document_id=pid,
                          page_number=1, content=value)
            vector = ([0.8, 0.6] if pid == "a" else [1, 0]) + [0] * 382
            monkeypatch.setattr(embeddings, "encode", lambda _: [vector])
            embeddings.embed_rows([row])
            db.add(row)
        db.commit()
        monkeypatch.setattr("app.services.semantic.encode", lambda _: [[1] + [0] * 383])
        scores = vector_search.semantic_scores(db, "p", "v", "Financement ?", 5)
        assert set(scores) == {"a", "e"}
        search = vector_search_service.search_passages
        result = search(db, "p", "v", "Financement ?")
        assert [r["passage_id"] for r in result] == ["a", "e"]
        assert result[0]["lexical"] > 0 and result[0]["semantic"] == 0.8
        monkeypatch.setattr("app.services.semantic.encode", lambda _: [])
        assert [r["passage_id"] for r in search(db, "p", "v", "Financement ?")] == ["a"]
