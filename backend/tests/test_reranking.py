from benchmark_rag import TEXTS, LABELS
from app.services import vector_search


def test_prioritize_evidence_and_preserve_candidates():
    rows = [dict(passage_id=k, content=v, score=1 / (61 + i))
            for i, (k, v) in enumerate(TEXTS.items())]
    for question, expected in LABELS:
        results = vector_search.rerank(question, rows)
        assert results[0]["passage_id"] == expected
        assert len(results) == len(rows)


def test_fallback_keeps_fused_order(monkeypatch):
    from types import SimpleNamespace
    rows = [(SimpleNamespace(id=str(i), content="budget", section_title="", page_number=i,
                             header_page=None, document_id="d"), "test.pdf") for i in (1, 2)]
    class Scope:
        def options(self, *_):
            return self

        def order_by(self, *_):
            return self

        def all(self):
            return rows

    def broken(*_):
        raise RuntimeError()

    monkeypatch.setattr(vector_search, "scope", lambda *_: Scope())
    monkeypatch.setattr(vector_search, "semantic_scores", lambda *_: {})
    monkeypatch.setattr(vector_search, "rerank", broken)
    search = vector_search.vector_search_service.search_passages
    assert search(None, "p", "v", "budget") == search(None, "p", "v", "budget", reranking=False)
